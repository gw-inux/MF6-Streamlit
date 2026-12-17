"""One-layer, steady MODFLOW models for the Pumping Lab.

Length and time units are metres and days. The two boundary heads apply
at the centres of columns 0 and n-1. The elapsed time for particle tracking
is independent of the nominal one-day steady flow stress period.
"""

import subprocess
from pathlib import Path

import flopy
import numpy as np

from .config import MAX_WELLS


def _initial(c):
    # Linear discharge potential in the absence of the well and river.
    left, right = c.h_left - c.bottom, c.h_right - c.bottom
    if c.unconfined:
        line = np.sqrt(np.linspace(left**2, right**2, c.n))
    else:
        line = np.linspace(left, right, c.n)
    return c.bottom + np.tile(line, (1, c.n, 1))


def _nwt(c, hk, rivers, folder, executable):
    mf = flopy.modflow
    m = mf.Modflow("flow", version="mfnwt", model_ws=str(folder), exe_name=str(executable))
    mf.ModflowDis(
        m,
        nlay=1,
        nrow=c.n,
        ncol=c.n,
        delr=c.dx,
        delc=c.dx,
        top=c.top,
        botm=c.bottom,
        lenuni=2,
        itmuni=4,
        nper=1,
        nstp=1,
        perlen=1.0,
        steady=True,
    )
    # BAS6 constant-head cells also provide the correct IBOUND for MODPATH.
    ib = np.ones((1, c.n, c.n), dtype=np.int32)
    ib[:, :, [0, -1]] = -1
    bas = mf.ModflowBas(m, ibound=ib, strt=_initial(c))
    # Avoid rounding the head difference to seven significant figures at
    # input, especially when testing small gradients on a short domain.
    bas.strt[0].format.decimal = 8
    mf.ModflowUpw(m, laytyp=int(c.unconfined), hk=hk[None], vka=hk[None], ipakcb=53, iphdry=1)
    if c.well_cells:
        wells = [[0, i, j, -c.q] for i, j in c.well_cells]
        mf.ModflowWel(m, stress_period_data={0: wells}, ipakcb=53)
    if rivers:
        mf.ModflowRiv(
            m,
            stress_period_data={
                0: [[0, i, j, c.river_stage, cond, c.river_bed] for i, j, cond in rivers]
            },
            ipakcb=53,
        )
    mf.ModflowNwt(
        m,
        headtol=1e-7,
        fluxtol=1e-3,
        maxiterout=150,
        options="SPECIFIED",
        linmeth=2,
        ibotav=1,
        dbdtheta=0.85,
        hclosexmd=1e-8,
        mxiterxmd=200,
    )
    mf.ModflowOc(
        m, compact=True, stress_period_data={(0, 0): ["save head", "save budget", "print budget"]}
    )
    m.write_input()
    return m


def _mf6(c, hk, rivers, folder, executable):
    mf = flopy.mf6
    sim = mf.MFSimulation(
        sim_name="pump", sim_ws=str(folder), exe_name=str(executable), verbosity_level=0
    )
    mf.ModflowTdis(sim, time_units="DAYS", nper=1, perioddata=[(1.0, 1, 1.0)])
    mf.ModflowIms(
        sim,
        complexity="MODERATE",
        outer_dvclose=1e-7,
        outer_maximum=150,
        inner_dvclose=1e-9,
        inner_maximum=400,
        rcloserecord=[1e-6, "STRICT"],
        linear_acceleration="BICGSTAB",
    )
    # With no STO package, MF6 solves steady flow.
    m = mf.ModflowGwf(
        sim, modelname="flow", save_flows=True, newtonoptions="NEWTON UNDER_RELAXATION"
    )
    mf.ModflowGwfdis(
        m,
        nlay=1,
        nrow=c.n,
        ncol=c.n,
        delr=c.dx,
        delc=c.dx,
        top=c.top,
        botm=c.bottom,
        length_units="METERS",
    )
    mf.ModflowGwfic(m, strt=_initial(c))
    mf.ModflowGwfnpf(
        m,
        icelltype=int(c.unconfined),
        k=hk[None],
        save_saturation=True,
        save_specific_discharge=True,
    )
    boundaries = [
        ((0, i, j), h) for j, h in ((0, c.h_left), (c.n - 1, c.h_right)) for i in range(c.n)
    ]
    mf.ModflowGwfchd(m, stress_period_data={0: boundaries})
    if c.well_cells:
        wells = [((0, i, j), -c.q) for i, j in c.well_cells]
        mf.ModflowGwfwel(m, stress_period_data={0: wells})
    if rivers:
        mf.ModflowGwfriv(
            m,
            stress_period_data={
                0: [((0, i, j), c.river_stage, cond, c.river_bed) for i, j, cond in rivers]
            },
        )
    mf.ModflowGwfoc(
        m,
        head_filerecord="flow.hds",
        budget_filerecord="flow.cbc",
        saverecord=[("HEAD", "ALL"), ("BUDGET", "ALL")],
        printrecord=[("BUDGET", "ALL")],
    )
    sim.write_simulation(silent=True)
    return m


def _run(engine, folder, executable):
    cmd = [str(executable)] + (["flow.nam"] if engine == "mfnwt" else [])
    log = folder / "flow_console.txt"
    try:
        with log.open("wb") as stream:
            proc = subprocess.run(
                cmd,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=120,
                check=False,
            )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"{engine} exceeded 120 s. Try a coarser grid or milder contrasts."
        ) from exc
    except OSError as exc:
        raise RuntimeError(
            f"Unable to launch {engine}. Check the executable and its permissions. {exc}"
        ) from exc
    output = log.read_text(errors="replace").strip()
    if (
        proc.returncode
        or "normal termination" not in output.lower()
        or "failed to converge" in output.lower()
        or "failed to meet solver convergence" in output.lower()
    ):
        raise RuntimeError(
            f"{engine} failed to finish normally. Check drawdown, K and the river level.\n"
            + output[-1200:]
        )


def _verify_wells(record, c):
    """Check individual rates at one-based grid node numbers, independent of list order."""
    expected = [i * c.n + j + 1 for i, j in c.well_cells]
    if "node" not in (record.dtype.names or ()) or sorted(record["node"]) != sorted(expected):
        raise RuntimeError("The WEL budget does not match the requested well cells.")
    rates = dict(zip(record["node"], record["q"]))
    for k, node in enumerate(expected, start=1):
        if not np.isclose(rates[node], -c.q, rtol=1e-5, atol=1e-7):
            raise RuntimeError(
                f"At W{k} the well cannot sustain the requested rate of {c.q:g} m³/d "
                f"(actual abstraction {-rates[node]:g} m³/d). Reduce pumping or increase K."
            )


def _budget(path, c, with_river):
    # Use the actual signed cell flows. Budget listings round small discrepancies.
    tags = (
        {"CHD": "CONSTANT HEAD", "WEL": "WELLS", "RIV": "RIVER LEAKAGE"}
        if c.engine == "mfnwt"
        else {"CHD": "CHD", "WEL": "WEL", "RIV": "RIV"}
    )
    budget = {}
    with flopy.utils.CellBudgetFile(path) as cbc:
        for key, tag in tags.items():
            if (key == "RIV" and not with_river) or (key == "WEL" and not c.well_cells):
                budget[key] = (0.0, 0.0)
                continue
            records = cbc.get_data(kstpkper=(0, 0), text=tag)
            if len(records) != 1:
                raise RuntimeError(f"Expected a single {tag} record in flow.cbc.")
            array = records[0]
            rates = np.asarray(array["q"] if array.dtype.names else array, dtype=float)
            if not np.all(np.isfinite(rates)):
                raise RuntimeError(f"Non-finite {tag} flux in flow.cbc.")
            if key == "WEL":
                _verify_wells(array, c)
            budget[key] = (float(rates[rates > 0].sum()), float((-rates[rates < 0]).sum()))
    if not np.isclose(budget["WEL"][1], c.total_q, rtol=1e-5, atol=1e-7):
        raise RuntimeError("Total WEL abstraction differs from the requested combined rate.")
    inflow, outflow = np.sum(list(budget.values()), axis=0)
    if abs(inflow - outflow) > max(1e-4, 0.0005 * (inflow + outflow)):
        raise RuntimeError(
            "Water budget discrepancy exceeds 0.1%. Reduce pumping or moderate the K contrast."
        )
    return budget


def solve(cfg, hk, river_cells, folder, executable):
    """Write and solve in a dedicated directory, returning the live FloPy
    groundwater model, a (north-to-south row, west-to-east column) head
    array, and positive (IN, OUT) budget rates in m³/day, by package.

    All active wells pump simultaneously at the same rate c.q per well.
    No WEL package is written when there are no active wells.
    Each river cell is (row, column, reach length in metres). Conductance per
    metre times that length gives the effective cell conductance in m²/day.
    """
    c = cfg
    folder = Path(folder).resolve()
    executable = Path(executable).resolve()
    hk = np.asarray(hk, dtype=float)
    if c.engine not in ("mfnwt", "mf6"):
        raise ValueError(f"Unsupported MODFLOW engine {c.engine!r}.")
    if hk.shape != (c.n, c.n) or not np.isfinite(hk).all() or np.any(hk <= 0):
        raise ValueError("Provide a finite, positive conductivity for every grid cell.")
    if not (c.dx > 0 and min(c.top, c.h_left, c.h_right) > c.bottom and 0 <= c.q < np.inf):
        raise ValueError("Check cell size, aquifer thickness, boundary heads and abstraction.")
    if len(c.well_cells) > MAX_WELLS or len(set(c.well_cells)) != len(c.well_cells):
        raise ValueError(f"Use up to {MAX_WELLS} wells in distinct grid cells.")
    if any(not (0 <= i < c.n and 0 < j < c.n - 1) for i, j in c.well_cells):
        raise ValueError("Place each well inside the model, away from constant-head cells.")
    rivers = []
    for i, j, length in river_cells:
        cond = length * c.river_cond
        if not (
            0 <= i < c.n
            and 0 < j < c.n - 1
            and c.river_stage >= c.river_bed
            and np.isfinite(cond)
            and cond > 0
        ):
            raise ValueError("Check river cells, stage, bed elevation and conductance.")
        rivers.append((i, j, cond))
    folder.mkdir(exist_ok=True, parents=True)
    write = _nwt if c.engine == "mfnwt" else _mf6
    model = write(c, hk, rivers, folder, executable)
    _run(c.engine, folder, executable)
    with flopy.utils.HeadFile(folder / "flow.hds") as hf:
        heads = np.array(hf.get_data(kstpkper=(0, 0))[0], dtype=float)
    if not np.isfinite(heads).all() or np.max(np.abs(heads)) > 1e15 or np.min(heads) <= c.bottom:
        raise RuntimeError(
            "Dry or invalid cells. Reduce pumping, raise the boundary heads or increase K."
        )
    if not (
        np.allclose(heads[:, 0], c.h_left, rtol=2e-6, atol=1e-6)
        and np.allclose(heads[:, -1], c.h_right, rtol=2e-6, atol=1e-6)
    ):
        raise RuntimeError("Computed heads do not match the specified side boundaries.")
    budget = _budget(folder / "flow.cbc", c, bool(rivers))
    return model, heads, budget
