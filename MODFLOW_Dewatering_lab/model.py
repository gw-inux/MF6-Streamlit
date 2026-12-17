"""Steady unconfined pit dewatering. Lengths m, K m/s, MF6 time days, UI flow L/s."""

from __future__ import annotations

import gzip
import hashlib
import io
import math
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path

import flopy
import numpy as np
import shapely as shp

LPS = 86.4  # m3/d per L/s
HERE = Path(__file__).resolve().parent
VERSION = "0.3.1"


class Problem(ValueError):
    """Short codes translated by the UI."""


EXERCISE = ((-35.5, 16.75), (35.5, 16.75), (35.5, -16.75), (-35.5, -16.75))
PIT_INSET, WELL_INSET = 100.0, 50.0


def polygon(vertices):
    """Validate a single simple ring. Unclosed coordinates are stored in the case."""
    try:
        v = np.asarray(vertices, dtype=float)
    except (TypeError, ValueError):
        raise Problem("polygon")
    if v.ndim != 2 or v.shape[1] != 2 or not (3 <= len(v) <= 32) or not np.isfinite(v).all():
        raise Problem("polygon")
    if len(set(map(tuple, v))) != len(v):
        raise Problem("polygon")
    poly = shp.Polygon(v)
    if not poly.is_valid or poly.area <= 0:
        raise Problem("polygon")
    return poly


@dataclass(frozen=True)
class Case:
    vertices: tuple = EXERCISE
    lx: float = 2000.0
    ly: float = 1500.0
    depth: float = 5.5
    clearance: float = 0.5
    h0: float = 12.5
    water_depth: float = 1.0
    k: float = 0.0005
    dx: float = 1.0
    offset: float = 2.0
    diameter: float = 0.6
    nlay: int = 1
    lower: float = 1.0
    kv: float = 1.0
    screen: str = "all"
    tilt: float = 0.0
    gradient: float = 0.0001
    channel: float = 1.0
    block: float = 1.0
    restricted: bool = False
    observe: bool = False
    obs_x: float = 160.0
    obs_y: float = 0.0
    solver: str = "picard"
    base_z: float = 0.0  # Bottom at the domain centre, in the chosen elevation datum.

    @property
    def pit_base(self):
        return self.base_z + self.tilt * polygon(self.vertices).centroid.x / self.lx

    def regional_head(self, x):
        """Straight reference plane through the footprint centroid before pumping."""
        return self.h0 - self.gradient * (x - polygon(self.vertices).centroid.x)

    @property
    def length(self):
        return float(np.ptp(np.asarray(self.vertices)[:, 0]))

    @property
    def width(self):
        return float(np.ptp(np.asarray(self.vertices)[:, 1]))

    @property
    def ground(self):
        return self.h0 + self.water_depth

    @property
    def floor(self):
        return self.ground - self.depth

    @property
    def target(self):
        return self.floor - self.clearance

    @property
    def drawdown(self):
        return self.h0 - self.target

    def validate(self):
        outline = polygon(self.vertices)
        if self.dx not in (0.5, 1.0, 2.0, 5.0, 10.0) or self.lx < 500 or self.ly < 400:
            raise Problem("domain")
        x0, y0, x1, y1 = outline.bounds
        if max(-x0, x1) > self.lx / 2 - PIT_INSET or max(-y0, y1) > self.ly / 2 - PIT_INSET:
            raise Problem("limits")
        if not np.isfinite(
            [self.ground, self.base_z, self.h0, self.floor, self.target, self.gradient, self.tilt]
        ).all():
            raise Problem("vertical")
        if self.clearance < -1e-9:
            raise Problem("abovefloor")
        highest_base = self.base_z + abs(self.tilt) / 2
        if not (self.ground > self.h0 > self.target > highest_base + 0.8 and self.depth > 0):
            raise Problem("vertical")
        # Check both sides separately, including a reversed gradient or offset pit.
        ends = self.regional_head(np.array([-self.lx / 2, self.lx / 2]))
        if ends.min() <= self.target or ends.max() >= self.ground:
            raise Problem("gradient")
        if not (0 < self.offset <= 15.0):
            raise Problem("outside")
        if self.nlay > 1 and self.target <= 0.27 * self.h0 + 0.73 * highest_base + 0.2:
            raise Problem("thickness")
        if (
            self.nlay not in [1, 2, 3, 5]
            or min(self.k, self.kv, self.channel, self.block, self.lower) <= 0
            or self.screen not in ("all", "top", "bottom")
        ):
            raise Problem("layers")


# Each preset changes only the listed values.
EXPERIMENTS = {
    "lecture": {},
    "uniform": {},
    "gravel": {"nlay": 3, "lower": 5.0, "kv": 0.3},
    "block": {"block": 0.35},
    "slope": {"tilt": 6.0},
    "channel": {"channel": 4.0},
    "access": {"restricted": True},
    "neighbour": {"observe": True, "obs_x": 0.0, "obs_y": 40.0},
}


def preset(name):
    return replace(Case(), **EXPERIMENTS[name])


def layout(c, n=7, style="uniform", phase=0.0):
    """Equal arc intervals on the outside offset. Follow only the exterior ring."""
    if not 1 <= int(n) <= 40:
        raise Problem("weights")
    p = polygon(c.vertices)
    if style in ("lecture", "failure") and c.vertices == EXERCISE and not c.restricted:
        a, b = c.length / 2 + c.offset, c.width / 2 + c.offset
        return [
            [a * x / 37.5, b * y / 18.75, float(style != "failure" or j != 4)]
            for j, (x, y) in enumerate(
                [
                    (13.5, 18.75),
                    (-13.0, 18.75),
                    (-37.5, 10.25),
                    (-37.5, -15.25),
                    (0.0, -18.75),
                    (37.5, -15.25),
                    (37.5, 10.25),
                ]
            )
        ]
    rect = p.equals(p.envelope)
    # Standardise the starting corner for every axis-aligned rectangle.
    if rect:
        x0, y0, x1, y1 = p.bounds
        a, b, d, e = x0 - c.offset, y0 - c.offset, x1 + c.offset, y1 + c.offset
        line = shp.LineString([(a, e), (d, e), (d, b), (a, b), (a, e)])
    else:
        line = shp.LineString(p.buffer(c.offset, quad_segs=24, join_style="round").exterior.coords)
    if c.restricted:
        line = line.intersection(shp.box(-c.lx / 2, -c.ly / 2, c.lx / 2, p.bounds[3] - 1.0e-6))
        if line.is_empty or line.length <= 0:
            raise Problem("access")
        if line.geom_type == "MultiLineString":
            line = shp.line_merge(line)
        phase = 0.5
    return [
        [pt.x, pt.y, 1.0]
        for pt in (line.interpolate(float((k + phase) % n) / n, normalized=True) for k in range(n))
    ]


def _edges(lo, hi, dx, span):
    """Exactly match bounding-box faces, then grow towards the regional boundaries."""
    nc = 2 * int(np.ceil(((hi - lo) / dx - 1) / 2)) + 1
    centre = np.linspace(lo, hi, nc + 1)

    def wing(distance):
        d = 2.0 / (max(1, round(2 / dx - 0.5)) + 0.5)
        widths = []
        total = 0.0
        while distance - total > 80.0:
            if total >= 10.0:
                d = min(40.0, d * 1.17)
            widths.append(d)
            total += d
        left = distance - total
        widths.extend([left / 2, left / 2])
        return np.cumsum(widths)

    result = np.r_[lo - wing(span / 2 + lo)[::-1], centre, hi + wing(span / 2 - hi)]
    result[0], result[-1] = -span / 2, span / 2
    return result


class Grid:
    def __init__(self, c):
        c.validate()
        self.poly = polygon(c.vertices)
        x0, y0, x1, y1 = self.poly.bounds
        self.xe = _edges(x0, x1, c.dx, c.lx)
        self.ye = _edges(y0, y1, c.dx, c.ly)[::-1].copy()
        self.x = (self.xe[1:] + self.xe[:-1]) / 2
        self.y = (self.ye[1:] + self.ye[:-1]) / 2
        if c.nlay * len(self.x) * len(self.y) > 415000:
            raise Problem("large")
        x, y = np.meshgrid(self.x, self.y)
        self.area = np.outer(-np.diff(self.ye), np.diff(self.xe))
        self.pit = shp.intersects_xy(self.poly, x, y)
        if self.pit.sum() < 4 or min(x1 - x0, y1 - y0) < c.dx:
            raise Problem("small")
        self.active = np.ones_like(self.pit)
        self.outer = np.zeros_like(self.pit)
        self.outer[:, [0, -1]] = True
        self.bhead = c.regional_head(x)
        base = c.base_z + x * c.tilt / c.lx
        self.bot = (
            np.array([base + (c.h0 - base) * f for f in np.linspace(0.27, 0, c.nlay)])
            if c.nlay > 1
            else base[None]
        )
        self.k = np.full(self.bot.shape, c.k, dtype=float)
        if c.nlay > 1:
            self.k[-1] *= c.lower
        # Both lateral features follow the centre of the selected footprint.
        u, v = x - (x0 + x1) / 2, y - (y0 + y1) / 2
        self.k[:, abs(v - 0.38 * u - 8.0) < 7.0] *= c.channel
        self.k[:, (u >= -50.0) & (u <= -8.0) & (v >= -12.0) & (v <= 24.0)] *= c.block
        self.obs = self.cell(c.obs_x, c.obs_y)
        if c.observe and (
            abs(c.obs_x) > c.lx * 0.45
            or abs(c.obs_y) > c.ly * 0.45
            or self.pit[self.obs]
            or self.poly.covers(shp.Point(c.obs_x, c.obs_y))
        ):
            raise Problem("observer")

    def cell(self, x, y):
        return (
            int(np.searchsorted(-self.ye, -y, side="right") - 1),
            int(np.searchsorted(self.xe, x, side="right") - 1),
        )

    def wells(self, c, points):
        p = np.asarray(points, dtype=float)
        if (
            p.ndim != 2
            or p.shape[1] != 3
            or not 1 <= len(p) <= 40
            or not np.isfinite(p).all()
            or (p[:, 2] < 0).any()
            or not (0 < p[:, 2].sum() < np.inf)
        ):
            raise Problem("weights")
        cells = []
        for x, y, _ in p:
            if (
                abs(x) > c.lx / 2 - WELL_INSET
                or abs(y) > c.ly / 2 - WELL_INSET
                or self.poly.covers(shp.Point(x, y))
            ):
                raise Problem("outside")
            cell = self.cell(x, y)
            if self.pit[cell] or self.outer[cell]:
                raise Problem("outside")
            if c.restricted and max(y, self.y[cell[0]]) >= self.poly.bounds[3]:
                raise Problem("access")
            if cell in cells:
                raise Problem("duplicate")
            cells.append(cell)
        return cells


def analytical(c, points=None):
    """The lecture equivalent-well chart applies only to rectangular pits."""
    poly = polygon(c.vertices)
    a, b = sorted([c.length + 2 * c.offset, c.width + 2 * c.offset], reverse=True)
    eta = (
        float(np.interp(a / b, np.arange(1, 8), [0.58, 0.8, 1.0, 1.19, 1.38, 1.57, 1.75]))
        if a / b <= 7 and poly.equals(poly.envelope)
        else None
    )
    r = eta * b if eta else None
    R = 3000 * c.drawdown * math.sqrt(c.k)
    # Dupuit heads are saturated thicknesses, independent of elevation datum.
    initial = c.h0 - c.pit_base
    final = c.target - c.pit_base
    num = math.pi * c.k * (initial**2 - final**2) * 1000

    def q(dist):
        return num / math.log(R / dist) if dist and R > dist and num > 0 else None

    cap = math.pi * c.diameter * max(final - 3.5, 0) * math.sqrt(c.k) / 15 * 1000
    eq = q(r)
    out = {
        "eta": eta,
        "r": r,
        "R": R,
        "eq": eq,
        "cap": cap,
        "n": math.ceil(1.1 * eq / cap) if eq and cap else None,
        "area_r": math.sqrt(poly.buffer(c.offset, join_style="mitre").area / math.pi),
        "multi": None,
    }
    if points is None:
        return out
    # Weighted log-distance is harmonic inside the pit when sources are outside.
    boundary = np.asarray(shp.segmentize(poly.exterior, 0.25).coords)
    p = np.asarray(points)
    w = p[:, 2] / p[:, 2].sum()
    # Bound peak memory for large jagged polygons and dense well layouts.
    gm = np.empty(len(boundary))
    for j in range(0, len(boundary), 4096):
        part = boundary[j : j + 4096]
        dis = np.hypot(part[:, 0, None] - p[:, 0], part[:, 1, None] - p[:, 1])
        gm[j : j + len(part)] = np.exp(np.log(dis) @ w)
    idx = gm.argmax()
    gm_max = float(gm[idx])
    out.update(gm=gm_max, critical=tuple(map(float, boundary[idx])), multi=q(gm_max))
    return out


_ENGINE_LOCK = threading.Lock()
_TEMP_BIN = None
_LINUX_SHA = "16bd7ea66b1d8440af4168619f5bcc4518e69da4814ef4ceadb2b3407e1a0082"


def _cloud_engine(compressed):
    """One private executable per process, also when the repository is read only."""
    global _TEMP_BIN
    with _ENGINE_LOCK:
        if _TEMP_BIN is not None and (Path(_TEMP_BIN.name) / "mf6").is_file():
            return Path(_TEMP_BIN.name) / "mf6"
        folder = tempfile.TemporaryDirectory(prefix="dewater_engine_")
        target = Path(folder.name) / "mf6"
        try:
            digest = hashlib.sha256()
            with gzip.open(compressed, "rb") as src, target.open("wb") as dst:
                while data := src.read(1024 * 1024):
                    digest.update(data)
                    dst.write(data)
            if digest.hexdigest() != _LINUX_SHA:
                raise Problem("engine")
            target.chmod(0o700)
        except (OSError, EOFError) as exc:
            raise Problem("engine") from exc
        _TEMP_BIN = folder
        return target


def engine():
    custom = os.environ.get("MF6_EXE")
    if custom:
        exe = Path(custom).expanduser().resolve()
    elif platform.machine().lower() in ("amd64", "x86_64") and platform.system() in ("Windows", "Linux"):
        exe = HERE / "bin" / ("win64/mf6.exe" if os.name == "nt" else "linux/mf6")
    else:
        exe = Path(shutil.which("mf6") or "/missing/mf6")
    if (
        not custom
        and platform.system() == "Linux"
        and exe == HERE / "bin/linux/mf6"
        and exe.with_suffix(".gz").is_file()
    ):
        return _cloud_engine(exe.with_suffix(".gz"))
    if not exe.is_file():
        raise Problem("engine")
    if os.name != "nt" and not os.access(exe, os.X_OK) and HERE / "bin" in exe.parents:
        exe.chmod(exe.stat().st_mode | 0o100)
    return exe


def pumping(c, g, points, q):
    cells = g.wells(c, points)
    weights = np.array(points, dtype=float)[:, 2]
    rates = weights / weights.sum() * q
    wel = []
    for j, ((row, col), rate) in enumerate(zip(cells, rates)):
        if rate == 0:
            continue
        bottoms = g.bot[:, row, col]
        ref = np.r_[c.target, bottoms]
        fractions = -np.diff(ref) * g.k[:, row, col]
        if c.screen != "all":
            fractions[:] = 0
            fractions[0 if c.screen == "top" else -1] = 1.0
        for lay, f in enumerate(fractions / fractions.sum()):
            if f > 0:
                wel.append(((lay, row, col), -float(rate * f * LPS), f"W{j + 1:02}"))
    return wel


@dataclass
class Run:
    kind: str
    heads: np.ndarray
    budget: dict  # each pair (in, out), positive L/s
    error: float  # absolute discrepancy in %
    net: float  # net extracted L/s (positive)
    inputs: bytes  # compressed standalone MF6 input files
    log: str
    elapsed: float


def _write(c, g, kind, path, points, q):
    sim = flopy.mf6.MFSimulation(sim_name="pit", sim_ws=path, verbosity_level=0)
    flopy.mf6.ModflowTdis(sim, time_units="DAYS", perioddata=[(1.0, 1, 1.0)])
    newton = c.solver == "newton"
    flopy.mf6.ModflowIms(
        sim,
        outer_dvclose=1.0e-7,
        outer_maximum=120,
        inner_maximum=350,
        inner_dvclose=1.0e-9,
        rcloserecord=[1.0e-5, "STRICT"],
        linear_acceleration="BICGSTAB",
        relaxation_factor=0.97,
        print_option="SUMMARY",
    )
    m = flopy.mf6.ModflowGwf(
        sim, modelname="pit", save_flows=True, newtonoptions="NEWTON UNDER_RELAXATION" if newton else None
    )
    flopy.mf6.ModflowGwfdis(
        m,
        nlay=c.nlay,
        nrow=len(g.y),
        ncol=len(g.x),
        xorigin=g.xe[0],
        yorigin=g.ye[-1],
        delr=np.diff(g.xe),
        delc=-np.diff(g.ye),
        idomain=np.broadcast_to(g.active, g.bot.shape).astype(int),
        top=c.ground,
        botm=g.bot,
        length_units="METERS",
    )
    flopy.mf6.ModflowGwfic(m, strt=np.broadcast_to(g.bhead, g.bot.shape).copy())
    flopy.mf6.ModflowGwfnpf(
        m,
        icelltype=[1] + [0] * (c.nlay - 1),
        k=g.k * 86400,
        k33=g.k * c.kv * 86400,
        alternative_cell_averaging=None if newton else "AMT-HMK",
    )
    for name, j in [("WEST", 0), ("EAST", len(g.x) - 1)]:
        edge = [((l, i, j), g.bhead[i, j]) for i in range(len(g.y)) for l in range(c.nlay)]
        flopy.mf6.ModflowGwfchd(m, stress_period_data=edge, pname=name, filename=name.lower() + ".chd")
    if kind == "pit":
        pit = [((0, int(i), int(j)), c.target) for i, j in zip(*np.where(g.pit))]
        flopy.mf6.ModflowGwfchd(m, stress_period_data=pit, pname="PIT", filename="pit.chd")
    elif kind == "wells":
        if q <= 0 or not np.isfinite(q):
            raise Problem("rate")
        flopy.mf6.ModflowGwfwel(
            m, stress_period_data=pumping(c, g, points, q), boundnames=True, pname="PUMPS", filename="pumps.wel"
        )
    elif kind != "base":
        raise ValueError(kind)
    flopy.mf6.ModflowGwfoc(
        m,
        head_filerecord="pit.hds",
        budget_filerecord="pit.cbc",
        saverecord=[("HEAD", "ALL"), ("BUDGET", "ALL")],
        printrecord=[("BUDGET", "ALL")],
    )
    sim.simulation_data.float_precision = 13
    sim.write_simulation(silent=True)


def solve(c, g, kind, points=None, q=0.0):
    """One completely separate MF6 workspace, no reused boundary files."""
    import time

    start = time.perf_counter()
    exe = engine()
    with tempfile.TemporaryDirectory(prefix="mww_pit_") as folder:
        path = Path(folder)
        _write(c, g, kind, path, points, q)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for fn in sorted(path.iterdir()):
                z.write(fn, fn.name)
        try:
            proc = subprocess.run(
                [str(exe)],
                cwd=path,
                check=False,
                capture_output=True,
                timeout=100,
                text=True,
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as e:
            raise Problem("timeout") from e
        except OSError as e:
            raise Problem("engine", str(e)) from e
        log = proc.stdout + proc.stderr
        if proc.returncode or "Normal termination of simulation" not in log:
            raise Problem("convergence", log[-1800:])
        with flopy.utils.HeadFile(path / "pit.hds", precision="double") as f:
            heads = f.get_data()
        heads[:, ~g.active] = np.nan
        if (
            not np.isfinite(heads[:, g.active]).all()
            or np.max(abs(heads[:, g.active])) > 1.0e6
            or np.any(heads[:, g.active] <= g.bot[:, g.active] + 1.0e-5)
            or (c.nlay > 1 and (heads[1:, g.active] < g.bot[:-1, g.active]).any())
        ):
            raise Problem("dry")
        budget = {}
        with flopy.utils.CellBudgetFile(path / "pit.cbc", precision="double") as f:
            for term, name in [("CHD", "WEST"), ("CHD", "EAST")] + (
                [("CHD", "PIT")] if kind == "pit" else [("WEL", "PUMPS")] if kind == "wells" else []
            ):
                records = f.get_data(text=term, paknam2=name)
                if len(records) != 1:
                    raise Problem("budget")
                flows = records[0]["q"] / LPS
                budget[name] = (float(flows[flows > 0].sum()), float(-flows[flows < 0].sum()))
        inflow, outflow = np.sum(list(budget.values()), axis=0)
        err = float(200 * abs(inflow - outflow) / (inflow + outflow)) if inflow + outflow > 1.0e-6 else 0.0
        net = float(-np.subtract(*budget.get({"pit": "PIT", "wells": "PUMPS"}.get(kind), (0.0, 0.0))))
        if (
            (err > 0.01 and abs(inflow - outflow) > 1.0e-5)
            or (kind == "wells" and abs(q - net) > 1.0e-5)
            or (kind == "pit" and net <= 0)
        ):
            raise Problem("budget")
        return Run(kind, heads, budget, err, net, buf.getvalue(), log, time.perf_counter() - start)


def diagnostics(c, g, run, base):
    head = run.heads[0]
    depth = np.where(g.pit, c.floor, c.ground) - head
    margin = np.where(g.pit, c.target - head, np.nan)
    drawdown = base.heads[0] - head
    i, j = np.unravel_index(np.nanargmin(margin), margin.shape)
    unmet = g.pit & (margin < 0.0)
    return {
        "top": c.ground - head,
        "depth": depth,
        "margin": margin,
        "drawdown": drawdown,
        "critical": (float(g.x[j]), float(g.y[i])),
        "minimum": float(margin[i, j]),
        "maximum": float(np.nanmax(margin)),
        "clearance": float(depth[i, j]),
        "area": float(g.area[unmet].sum()),
        "wet": float(g.area[g.pit & (depth < 0.0)].sum()),
        "offsite": float(drawdown[g.obs]),
    }


def tune(c, g, points, start, progress=None):
    """Bracket then bisect on worst cell. Never call an invalid run a pass."""
    if not (np.isfinite(start) and start > 0):
        raise Problem("rate")
    lo, hi, best = 0.0, None, None
    trace = []
    trial = float(start)
    # First expand until we have a passing rate or an invalid upper bound.
    # An invalid solve cannot certify feasibility. Retain every trial for review.
    for i in range(32):
        if progress:
            progress(i, trial)
        try:
            run = solve(c, g, "wells", points, trial)
            residual = float(c.target - np.max(run.heads[0, g.pit]))
        except Problem as e:
            if e.args[0] not in ("dry", "convergence"):
                raise
            residual = None
        trace.append((trial, residual))
        if residual is None or residual >= 0:
            hi = trial
            best = run if residual is not None else None
        else:
            lo = trial
        if hi is None:
            trial = 1.5 * lo
            continue
        if best and (hi - lo) <= max(0.005, 0.0005 * hi):
            return best, trace
        if hi - lo < 0.0005:
            break
        trial = (hi + lo) / 2
    raise Problem("bracket")
