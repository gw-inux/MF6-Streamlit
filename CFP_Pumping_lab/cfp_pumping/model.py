"""Single horizontal conduit in one MODFLOW-2005 layer. SI units in all inputs.

Based on the local Karst Spring Response v18 geometry, solver and diagnostics.
Use one process per model workspace. No changes to the process working directory.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from cfp_pumping.solver import Solver

VERSION = "0.6.1"
ROOT = Path(__file__).resolve().parents[1]
NAME = "pump"
DX = 20
HALF = 32
CORE = 12
NCOL = 2 * HALF + 1
XC = tuple(i * DX for i in range(-HALF, HALF + 1))
OUTER = [5] * 10 + [15] * 4 + [25] * 4 + [45] * 4 + [65] * 2
DY = tuple(OUTER[::-1] + [5] + OUTER)
NROW = len(DY)
MID = NROW // 2
YC = tuple(int(sum(DY) / 2 - sum(DY[:i]) - d / 2) for i, d in enumerate(DY))
CORE_X = XC[HALF - CORE : HALF + CORE + 1]
# Surface dimensions in metres. Zero names the exact v0.3 rectangular grid.
EXTENTS = (0, *range(1200, 3201, 200))
DEFAULT_EXTENT = 1200


@dataclass(frozen=True)
class Grid:
    dx: tuple
    dy: tuple
    xc: tuple
    yc: tuple
    xe: tuple
    ye: tuple

    @property
    def mid(self):
        return len(self.dy) // 2

    @property
    def half(self):
        return len(self.dx) // 2

    @property
    def shape(self):
        return len(self.dy), len(self.dx)


@lru_cache(maxsize=len(EXTENTS))
def grid_for(extent):
    """Grow outwards. Do not rescale the hydraulic neighbourhood of the pump."""
    if type(extent) is not int or extent not in EXTENTS:
        raise ValueError("Invalid domain size.")
    if extent:
        # Keep a pumping node at x=0, 20 m centre spacing everywhere in
        # the active interior, and exactly the requested edge-to-edge size.
        dx = (DX // 2,) + (DX,) * (extent // DX - 1) + (DX // 2,)
        outer = OUTER + [77.5] + [100] * ((extent - 1200) // 200)
        dy = tuple(outer[::-1] + [5] + outer)
    else:
        dx = (DX,) * NCOL
        dy = DY
    from itertools import accumulate

    xe = tuple(accumulate(dx, initial=-sum(dx) // 2))
    ye = tuple(accumulate((-v for v in dy), initial=sum(dy) / 2))
    xc = tuple((a + b) // 2 for a, b in zip(xe, xe[1:]))
    yc = tuple((a + b) / 2 for a, b in zip(ye, ye[1:]))
    yc = tuple(int(y) if y.is_integer() else y for y in yc)
    return Grid(dx, dy, xc, yc, xe, ye)


# A small, nonzero model datum limits cancellation in single-precision
# storage and avoids CFPv2's B_MAT_O == 0 special case for CADS.
HEAD = 0.001
PIPE_Z = HEAD - 15.0
TOP = HEAD + 10.0
BOTTOM = HEAD - 20.0


@dataclass(frozen=True)
class Case:
    # Distances relative to domain centre, time intervals in whole minutes.
    pump_x: int = 0
    q_ls: float = 0.5
    pump_min: int = 1440
    recovery_min: int = 7200
    connection: str = "None"
    hk: float = 1e-5
    sy: float = 0.005
    ss: float = 1e-6
    confined: bool = False
    diameter: float = 0.05
    k_wall: float = 1e-5
    tortuosity: float = 1.0
    roughness: float = 0.005
    reynolds_low: int = 2000
    reynolds_high: int = 4000
    temperature: float = 10.0
    cads: float = 0.0
    laminar_only: bool = False
    refinement: int = 1

    # Lengths are stand-off reaches from x=0 when disconnected. A connection
    # extends only that side to the centre of its specified-head column.
    left_m: int = CORE * DX
    right_m: int = CORE * DX
    left_indirect: bool = False
    right_indirect: bool = False
    left_factor: float = 1.0
    right_factor: float = 1.0

    # Omitted in v0.3 JSON settings. Retain the old grid for these callers.
    extent: int = 0
    early_steps: bool = False
    solver: Solver = Solver()

    def __post_init__(self):
        # Allow round trips via the settings JSON, including pre-solver releases.
        if isinstance(self.solver, dict):
            object.__setattr__(self, "solver", Solver(**self.solver))
        if not isinstance(self.solver, Solver):
            raise ValueError("Check solver settings.")

    @property
    def grid(self):
        return grid_for(self.extent)

    @property
    def midpoints(self):
        return tuple((a + b) / 2 for a, b in zip(self.nodes_x, self.nodes_x[1:]))

    @property
    def q_m3s(self):
        # q_ls is retained for reading archived settings from v0.1 and v0.2.
        return self.q_ls / 1000

    def mode(self, side):
        if self.connection not in (side.title(), "Both"):
            return "None"
        return "Indirect" if getattr(self, side.lower() + "_indirect") else "Direct"

    @property
    def cols(self):
        start = 0 if self.mode("left") != "None" else self.grid.half - self.left_m // DX
        end = (
            len(self.grid.xc) - 1
            if self.mode("right") != "None"
            else self.grid.half + self.right_m // DX
        )
        return tuple(range(start, end + 1))

    @property
    def fixed_nodes(self):
        return tuple(
            j
            for side, j in [("left", 1), ("right", len(self.cols))]
            if self.mode(side) == "Direct"
        )

    @property
    def wall_values(self):
        values = [self.k_wall] * len(self.cols)
        values[0] *= self.left_factor
        values[-1] *= self.right_factor
        return values

    @property
    def thresholds(self):
        # Use fixed, high limits in the teaching experiment. Hidden values
        # of the ordinary hysteresis thresholds must have no effect here.
        return (
            (20_000_000, 40_000_000)
            if self.laminar_only
            else (self.reynolds_low, self.reynolds_high)
        )

    @property
    def nodes_x(self):
        return tuple(self.grid.xc[i] for i in self.cols)

    @property
    def well(self):
        return self.nodes_x.index(self.pump_x) + 1

    @property
    def fixed(self):
        """Single-ended compatibility accessor. Use fixed_nodes for analysis."""
        return self.fixed_nodes[0] if len(self.fixed_nodes) == 1 else None

    @property
    def volume(self):
        return self.q_m3s * self.pump_min * 60

    def check(self):
        self.solver.check()
        for side in ("left", "right"):
            length = getattr(self, side + "_m")
            if (
                type(length) is not int
                or length not in self.grid.xc[self.grid.half + 1 : -1]
            ):
                raise ValueError(
                    f"{side} length must coincide with an interior cell centre."
                )
            indirect = getattr(self, side + "_indirect")
            factor = getattr(self, side + "_factor")
            if (
                indirect != (self.mode(side) == "Indirect")
                or not 1 <= factor <= 1000
                or (not indirect and factor != 1)
            ):
                raise ValueError(
                    "A wall factor of 1–1000 is available only at an indirect connection."
                )

        if (
            self.connection not in ("Left", "Right", "Both", "None")
            or self.pump_x not in self.nodes_x
            or self.well in self.fixed_nodes
        ):
            raise ValueError(
                "Choose a pumping node on the active reach and a defined connection."
            )
        if not (
            isinstance(self.pump_min, int)
            and 1 <= self.pump_min <= 20160
            and isinstance(self.recovery_min, int)
            and 1 <= self.recovery_min <= 120960
        ):
            raise ValueError("Use 1 min–14 d pumping and 1 min–84 d recovery.")
        if type(self.early_steps) is not bool:
            raise ValueError("The early time-step option must be on or off.")
        if type(self.refinement) is not int or self.refinement not in range(1, 6):
            raise ValueError("The time-step divisor must be an integer from 1 to 5.")
        for name, lo, hi in [
            ("q_ls", 0, 1000),
            ("hk", 1e-8, 1e-3),
            ("ss", 1e-9, 1e-3),
            ("sy", 1e-5, 0.3),
            ("diameter", 0.01, 3.0),
            ("cads", 0, 1),
            ("roughness", self.diameter * 1e-7, self.diameter * 1.25),
            ("tortuosity", 1, 5),
            ("k_wall", 1e-8, 1e-3),
            ("temperature", 1, 35),
            ("reynolds_low", 1, 100000),
            ("reynolds_high", 1, 100000),
        ]:
            if not lo <= getattr(self, name) <= hi:
                raise ValueError(f"{name} must be between {lo:g} and {hi:g}.")
        if not self.laminar_only and self.reynolds_low >= self.reynolds_high:
            raise ValueError(
                "The lower Reynolds threshold must be smaller than the upper one."
            )


@dataclass(frozen=True)
class Observation:
    dx_pipe: int = 60
    dx_matrix: int = 60
    dy_matrix: float = 25

    def locate(self, case):
        xp = case.pump_x + self.dx_pipe
        xm = case.pump_x + self.dx_matrix
        if xp not in case.nodes_x or not self.dx_pipe:
            raise ValueError(
                "Place the conduit piezometer on a different node from the pump."
            )
        if (
            xm not in case.nodes_x
            or xm not in case.grid.xc[1:-1]
            or self.dy_matrix not in case.grid.yc
            or self.dy_matrix == 0
        ):
            raise ValueError(
                "Place the matrix piezometer off the conduit at an active cell centre."
            )
        return (
            case.nodes_x.index(xp),
            case.grid.yc.index(self.dy_matrix),
            case.grid.xc.index(xm),
        )


@dataclass(frozen=True)
class Period:
    phase: str
    seconds: int
    steps: int
    well_rate: float


def _refine_first_step(period):
    """Split only the first interval after applying the regular divisor.

    Retain every existing output time, including in very short tests. Use
    three one-second steps, then widen the intervals up to the first sample.
    """
    dt = period.seconds // period.steps
    phase, rate = period.phase, period.well_rate
    elapsed = min(3, dt)
    yield Period(phase, elapsed, elapsed, rate)
    for end in (7, 15, 30, dt):
        if elapsed < end <= dt:
            yield Period(phase, end - elapsed, 1, rate)
            elapsed = end
    if period.steps > 1:
        yield Period(phase, period.seconds - dt, period.steps - 1, rate)


def periods(case):
    """Integer seconds without TSMULT drift. Refine both switching events."""
    case.check()
    out = [Period("Steady", 1, 1, 0.0)]
    for phase, minutes, rate in [
        ("Pumping", case.pump_min, -case.q_m3s),
        ("Recovery", case.recovery_min, 0.0),
    ]:
        first = len(out)
        t = 0
        for limit_min, nominal in [
            (10, 60),
            (120, 300),
            (1440, 900),
            (10080, 3600),
            (40320, 10800),
            (120960, 21600),
        ]:
            length = min(minutes, limit_min) * 60 - t
            if length <= 0:
                break
            # Split the last partial step too. Keep all event times in whole
            # seconds, including the 15 s interval of a one-minute test.
            dt = min(nominal, minutes * 15) if t == 0 else nominal
            count, rest = divmod(length, dt)
            for interval, repeats in ((dt, count), (rest, int(bool(rest)))):
                if not repeats:
                    continue
                small, extra = divmod(interval, case.refinement)
                if extra == 0:
                    out.append(
                        Period(
                            phase, interval * repeats, repeats * case.refinement, rate
                        )
                    )
                else:
                    for _ in range(repeats):
                        for seconds, steps in (
                            (small + 1, extra),
                            (small, case.refinement - extra),
                        ):
                            out.append(Period(phase, seconds * steps, steps, rate))
            t += length
        if case.early_steps:
            out[first : first + 1] = _refine_first_step(out[first])
    return out


def executable():
    """Preserve v18's environment override, app/bin and PATH discovery."""
    override = os.environ.get("CFP_EXECUTABLE", "").strip().strip('"')
    if override:
        p = Path(override).expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Check CFP_EXECUTABLE. No file at {p}")
        return p
    names = ("CFPv2.exe", "cfpv2.exe") if os.name == "nt" else ("CFPv2", "cfpv2")
    places = [
        ROOT / "bin",
        ROOT,
        ROOT.parent / "bin",
        ROOT.parent,
        Path.cwd(),
        Path.cwd() / "bin",
    ]
    for folder in places:
        for name in names:
            p = folder / name
            if p.is_file():
                if p == ROOT / "bin" / "CFPv2" and sys.platform != "linux":
                    continue
                # ZIP extractors sometimes drop the Unix executable bit.
                # Verify and restore it before FloPy checks the program path.
                if p == ROOT / "bin" / "CFPv2" and not os.access(p, os.X_OK):
                    prepare_executable(p.resolve())
                return p.resolve()
    for name in names:
        p = shutil.which(name)
        if p:
            return Path(p).resolve()
    raise FileNotFoundError(
        "Place your native CFPv2 executable in bin/ or set CFP_EXECUTABLE."
    )


def prepare_executable(exe):
    """Check integrity before giving the bundled Linux program execute permission."""
    if exe.parent == ROOT / "bin":
        check = exe.with_name(exe.name + ".sha256")
        if (
            check.exists()
            and hashlib.sha256(exe.read_bytes()).hexdigest()
            != check.read_text().split()[0]
        ):
            raise RuntimeError(
                f"{exe.name} differs from the packaged binary. For a custom build set CFP_EXECUTABLE to its path outside bin/."
            )
        if os.name != "nt" and not os.access(exe, os.X_OK):
            exe.chmod(exe.stat().st_mode | 0o100)


def launch(work, exe, timeout=360):
    """Execute without shell, isolate all scratch files, require normal termination."""
    exe = Path(exe).resolve()
    prepare_executable(exe)
    start = time.monotonic()
    try:
        with (work / "console.txt").open("wb") as log:
            proc = subprocess.run(
                [str(exe), NAME + ".nam"],
                cwd=work,
                stdin=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
                stdout=log,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(
            f"CFPv2 exceeded {timeout} seconds. Check exchange, rate and convergence settings."
        ) from e
    with (work / "console.txt").open("rb") as log:
        log.seek(max(0, log.seek(0, 2) - 8192))
        msg = log.read().decode(errors="replace")
    if proc.returncode or not any(
        line.strip().upper().startswith("NORMAL TERMINATION")
        for line in msg.splitlines()
    ):
        raise RuntimeError(
            f"CFPv2 / exit code {proc.returncode} / no confirmed normal termination."
        )
    return time.monotonic() - start


def write_inputs(work, case, exe):
    """Build the matrix with FloPy and the pipe packages with the local CFPy writers."""
    import warnings

    import flopy
    import numpy as np

    from cfp_pumping import cfpy_writers as cfpy

    ps = periods(case)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    grid = case.grid
    nrow, ncol = grid.shape
    mf = flopy.modflow.Modflow(NAME, exe_name=str(exe), model_ws=str(work))
    flopy.modflow.ModflowDis(
        mf,
        nlay=1,
        nrow=nrow,
        ncol=ncol,
        nper=len(ps),
        delr=list(grid.dx),
        delc=list(grid.dy),
        top=(HEAD - 2.0 if case.confined else TOP),
        botm=BOTTOM,
        perlen=[p.seconds for p in ps],
        nstp=[p.steps for p in ps],
        steady=[p.phase == "Steady" for p in ps],
        tsmult=1.0,
        itmuni=1,
        lenuni=2,
    )
    ib = np.ones((1, nrow, ncol), dtype=np.int32)
    ib[:, :, [0, -1]] = -1
    flopy.modflow.ModflowBas(mf, ibound=ib, strt=HEAD)
    flopy.modflow.ModflowLpf(
        mf,
        ipakcb=55,
        laytyp=0 if case.confined else 1,
        hk=case.hk,
        vka=case.hk,
        sy=case.sy,
        ss=case.ss,
    )
    # Zero RCH initializes the CFPv2 recharge machinery. The only imposed
    # transient flux is the WELL value, in m³/s, on a single conduit node.
    flopy.modflow.ModflowRch(mf, nrchop=1, rech=0.0)
    oc = {
        (k, i): ["save head", "save budget"]
        + (["print budget"] if i == p.steps - 1 else [])
        for k, p in enumerate(ps)
        for i in range(p.steps)
    }
    flopy.modflow.ModflowOc(mf, stress_period_data=oc, compact=False)
    opt = case.solver
    flopy.modflow.ModflowPcg(
        mf,
        mxiter=opt.mxiter,
        iter1=opt.iter1,
        npcond=1,
        hclose=opt.hclose,
        rclose=opt.rclose,
        relax=opt.pcg_relax,
        iprpcg=opt.iprpcg,
        mutpcg=opt.mutpcg,
        damp=opt.damp,
    )
    mf.write_input()

    # Build exactly the four NBR records used by CFPy.cfp for a linear chain.
    # This avoids nearest-neighbour searches and a process-wide chdir.
    n = len(case.cols)
    nodes = list(range(1, n + 1))
    tubes = list(range(1, n))
    coords = [[col + 1, case.grid.mid + 1, 1] for col in case.cols]
    neighbours, pipes = [], []
    for j in nodes:
        adj = [a for a in (j - 1, j + 1) if 1 <= a <= n]
        neighbours.append(adj + [0] * (6 - len(adj)))
        pipes.append([min(j, a) for a in adj] + [0] * (6 - len(adj)))
    nbr = [nodes, None, coords, None, neighbours, tubes, None, pipes]
    z = np.full((1, nrow, ncol), -999.0)
    z[0, grid.mid, list(case.cols)] = PIPE_Z
    heads = [HEAD if i in case.fixed_nodes else -1.0 for i in nodes]
    prop = [tubes] + [
        [a] * (n - 1)
        for a in (
            case.diameter,
            case.tortuosity,
            case.roughness,
            *case.thresholds,
        )
    ]
    # A zero width must suppress CADS entirely, as in the corrected Cloud file.
    cads = [case.cads] * n if case.cads > 0 else None
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore", message="When using a WELL FBC.*", category=UserWarning
        )
        cfp = cfpy.cfp(
            mode=1,
            nnodes=n,
            npipes=n - 1,
            nlay=1,
            nbr_data=nbr,
            geoheight=z,
            sa_exchange=1,
            epsilon=opt.epsilon,
            niter=opt.niter,
            relax=opt.cfp_relax,
            p_nr=opt.p_nr,
            cond_data=prop,
            n_head=[nodes, heads],
            k_exchange=[nodes, case.wall_values],
            ltemp=case.temperature,
            cads=cads,
            fbc=[(case.well, "WELL", None)],
        ).cfp()
    coc = cfpy.coc(
        nnodes=n, node_numbers=nodes, n_nts=1, npipes=n - 1, pipe_numbers=tubes, t_nts=1
    ).coc()
    crch = cfpy.crch(
        iflag_crch=1,
        nper=len(ps),
        node_numbers=nodes,
        p_crch=[0.0] * n,
        fbc_well=[(case.well, [p.well_rate for p in ps])],
    ).crch()
    with (work / "pump.nam").open("a", encoding="ascii") as nam:
        for ext, unit, rows in [("coc", 54, coc), ("cfp", 52, cfp), ("crch", 53, crch)]:
            (work / f"pump.{ext}").write_text("\n".join(rows) + "\n", encoding="ascii")
            nam.write(f"{ext.upper():<12} {unit:4d}  pump.{ext}\n")
    audit_inputs(work, case)
    return ps


def audit_inputs(work, case):
    """Check the final serialized files rather than trusting in-memory arguments."""
    n = len(case.cols)

    def records(ext):
        return [
            s.split()
            for s in (work / f"pump.{ext}").read_text().splitlines()
            if s.strip() and not s.lstrip().startswith("#")
        ]

    rows = records("cfp")
    if (
        "FBC" not in rows[1]
        or ("CADS" in rows[1]) != (case.cads > 0)
        or rows[2] != [str(n), str(n - 1), "1"]
    ):
        raise ValueError("Unexpected CFP mode, CADS or network definition.")
    # Four solver records immediately precede the tube properties.
    start = len(rows) - (3 * n - 1)
    actual = Solver.from_blocks(
        (work / "pump.pcg").read_text(encoding="ascii"),
        "\n".join(" ".join(row) for row in rows[start - 4 : start]),
    )
    if actual != case.solver:
        raise ValueError(
            "Saved PCG or CFP solver records differ from the requested values."
        )
    props = rows[-(3 * n - 1) : -2 * n]
    if len(props) != n - 1:
        raise ValueError("Incomplete CFP tube data.")
    for j, row in enumerate(props, 1):
        if list(map(float, row)) != [
            j,
            case.diameter,
            case.tortuosity,
            case.roughness,
            *case.thresholds,
        ]:
            raise ValueError(f"Incorrect properties at tube {j}.")
    for j, col in enumerate(case.cols, 1):
        site = rows[3 + j]
        if list(map(int, site[:4])) != [j, col + 1, case.grid.mid + 1, 1]:
            raise ValueError(f"Node {j} has incorrect model coordinates.")
        h = rows[-2 * n + j - 1]
        if (
            int(h[0]) != j
            or float(h[1]) != (HEAD if j in case.fixed_nodes else -1)
            or h[2] != ("WELL" if j == case.well else "x")
        ):
            raise ValueError(f"Incorrect CFP boundary at node {j}.")
        k = rows[-n + j - 1]
        if int(k[0]) != j or float(k[1]) != case.wall_values[j - 1]:
            raise ValueError(f"Incorrect wall permeability at node {j}.")
        if len(k) != 2 + int(case.cads > 0) or (case.cads and float(k[2]) != case.cads):
            raise ValueError("CADS node input inconsistent with requested width.")
    rows = records("crch")
    ps = periods(case)
    if len(rows) != len(ps) * (n + 1):
        raise ValueError("Incomplete CRCH input.")
    for k, p in enumerate(ps):
        if rows[k * (n + 1)] != ["1"]:
            raise ValueError("CRCH must explicitly set each period.")
        for j in range(1, n + 1):
            values = rows[k * (n + 1) + j]
            expected = [j, 0.0] + ([p.well_rate] if j == case.well else [])
            if list(map(float, values)) != expected:
                raise ValueError(f"CRCH mismatch at node {j}, period {k + 1}.")
