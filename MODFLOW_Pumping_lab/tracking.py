"""Backward MODPATH 7 tracking for the one-layer Pumping Lab.

Particles start on the inward-flowing faces of each WEL cell at mid-depth.
All wells share one steady velocity field and one MP7 simulation. A release
group and a perimeter order are maintained separately for each active well.
No analytical capture-zone information enters the numerical calculation.
Both the paths and the timed positions come from the actual MP7 run.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import flopy
import numpy as np

from .config import MAX_WELLS


def _join(points, slots, count, dx):
    """Connect only perimeter neighbours. Never bridge a missing release,
    early endpoint or a large jump between divergent trajectories.
    """
    if not len(points):
        return np.empty((0, 2))
    following = np.roll(points, -1, axis=0)
    distance = np.linalg.norm(following - points, axis=1)
    adjacent = (np.roll(slots, -1) - slots) % count == 1
    gaps = distance[adjacent & np.isfinite(distance)]
    # A plotting heuristic, not a reconstruction of any missing trajectory.
    # The median is unreliable if only a few close neighbours remain.
    typical = float(np.median(gaps)) if len(gaps) >= 6 else 0.0
    limit = max(2.5 * dx, 12.0 * typical)
    connect = adjacent & (distance <= limit)
    # The repeated point closes the curve only if the corresponding edge
    # actually exists. NaNs also work for partial curves in Matplotlib.
    result = []
    for p, ok in zip(points, connect):
        result.append(p)
        if not ok:
            result.append((np.nan, np.nan))
    if connect[-1]:
        result.append(points[0])
    return np.asarray(result)


@dataclass
class Tracking:
    paths: list  # one (x, y, elapsed days) array per released particle
    status: np.ndarray  # raw MODPATH 7 endpoint status
    sources: np.ndarray  # diagnostic termination, not a water-budget fraction
    messages: list
    strong_sink: bool
    inflows: np.ndarray  # signed m³/d into WEL from E, N, W and S
    snapshots: dict  # requested day -> array of x, y (NaN if terminated)
    slots: np.ndarray  # index on the full release perimeter
    count: int  # requested number of perimeter slots
    dx: float
    particle_ids: np.ndarray  # globally unique, one-based MP7 identifiers
    crossed_well: np.ndarray  # a path entered another extraction cell

    def points(self, day):
        """Positions at elapsed day. Use MP7 time points for all specified
        dates. Interpolate only for additional dates between path records.
        Do not hold an expired particle at its last position.
        """
        day = float(day)
        if not np.isfinite(day) or day < 0:
            raise ValueError("Tracking time must be finite and nonnegative.")
        if day in self.snapshots:
            return self.snapshots[day].copy()
        xy = np.full((len(self.paths), 2), np.nan)
        for i, p in enumerate(self.paths):
            if p[0, 2] <= day <= p[-1, 2]:
                xy[i] = [np.interp(day, p[:, 2], col) for col in p[:, :2].T]
        return xy

    def coverage(self, day):
        """Fraction of released particles still tracked at elapsed day."""
        return np.isfinite(self.points(day)).all(axis=1).mean().item()

    def isochrone(self, day):
        """Return (x, y) rows with NaNs where a curve cannot be traced."""
        return _join(self.points(day), self.slots, self.count, self.dx)


def _face_inflows(c, mp, folder):
    """Read all well-face flows once from the shared MODFLOW budget."""
    n = c.n
    inflows = []
    with flopy.utils.CellBudgetFile(folder / mp.budgetfilename) as cbc:
        if c.engine == "mf6":
            grid = flopy.mf6.utils.MfGrdFile(folder / mp.grbdis_file)
            ja = cbc.get_data(text="FLOW-JA-FACE")[0].ravel()
            for i, j in c.well_cells:
                node = i * n + j
                # FLOW-JA-FACE rows are positive for water entering this node.
                idx = slice(grid.ia[node] + 1, grid.ia[node + 1])
                q = dict(zip(grid.ja[idx], ja[idx]))
                inflows.append([q.get(k, 0.0) for k in (node + 1, node - n, node - 1, node + n)])
        else:
            right = cbc.get_data(text="FLOW RIGHT FACE")[0][0]
            front = cbc.get_data(text="FLOW FRONT FACE")[0][0]
            for i, j in c.well_cells:
                inflows.append(
                    [
                        -right[i, j],
                        front[i - 1, j] if i else 0.0,
                        right[i, j - 1],
                        -front[i, j] if i < n - 1 else 0.0,
                    ]
                )
    if not np.isfinite(inflows).all():
        raise RuntimeError("Invalid well-cell flow in the MODFLOW budget.")
    return np.asarray(inflows, float)


def _release(c, inflows, well_index, first_id):
    """Counterclockwise face sampling with extra resolution close to the
    downstream axis. Avoid starting on an edge, vertex or stagnation line.
    """
    m = c.particles // 4
    u = (np.arange(m) + 0.5) / m
    # The two particles on either side of the centre of the east face
    # approach the dividing streamlines for the symmetric reference case.
    east = 0.5 + 2.0 * (u - 0.5) * np.abs(u - 0.5)
    east[m // 2 - 1 : m // 2 + 1] = (0.49999, 0.50001)
    e = np.full(m, 1.0e-5)
    x = np.concatenate((1 - e, 1 - u, e, u))
    y = np.concatenate((east, 1 - e, 1 - u, e))
    slots = np.flatnonzero(np.repeat(inflows > 0.0, m))
    if not len(slots):
        raise ValueError("No inflow across the well-cell faces. Check well and river placement.")
    pdata = flopy.modpath.ParticleData(
        partlocs=[(0, *c.well_cells[well_index])] * len(slots),
        particleids=np.arange(first_id, first_id + len(slots), dtype=np.int32),
        structured=True,
        localx=x[slots],
        localy=y[slots],
        localz=0.5,
    )
    group = flopy.modpath.ParticleGroup(
        particlegroupname=f"WELL_{well_index + 1}", particledata=pdata
    )
    return group, slots


def _run(mp, executable, folder):
    mp.write_input()
    try:
        log = folder / "back_console.txt"
        with log.open("wb") as stream:
            run = subprocess.run(
                [str(executable), "back.mpsim"],
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=90,
                check=False,
            )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("MODPATH exceeded 90 s. Try fewer particles or a coarser grid.") from exc
    except OSError as exc:
        raise RuntimeError(
            f"Unable to launch MODPATH 7. Check executable permissions. {exc}"
        ) from exc
    output = log.read_text(errors="replace").strip()
    if run.returncode or "normal termination" not in output.lower():
        raise RuntimeError("MODPATH 7 failed to finish normally.\n" + output[-1200:])


def _records(reader, groups):
    """Split the FloPy records by MP7 sequence number in linear time.

    FloPy 3.12 sorts MP7 files by global particle ID and elapsed time.
    Its public get_alldata() scans all records once per particle, which
    becomes expensive with up to 5,120 releases. Use the already sorted
    buffer when available, with a fallback to the public API.
    """
    data = getattr(reader, "_data", None)
    if data is None:
        data = np.concatenate(reader.get_alldata())
    ids = data["particleid"]
    cuts = np.flatnonzero(np.diff(ids)) + 1
    starts = np.r_[0, cuts]
    if (
        not len(data)
        or not np.array_equal(ids[starts], np.arange(len(groups)))
        or not np.array_equal(data["particlegroup"], groups[ids])
        or not np.array_equal(data["particleidloc"], ids)
    ):
        raise RuntimeError("MODPATH path or time-series IDs do not match particle groups.")
    return np.split(data, cuts)


def _read(c, folder, slots, days):
    """Validate global particle numbers and well membership before splitting."""
    ep = flopy.utils.EndpointFile(folder / "back.mpend").get_alldata()
    ep = ep[np.argsort(ep["particleid"])]
    groups = np.repeat(np.arange(len(slots)), [len(s) for s in slots])
    count = len(groups)
    nodes = np.array([i * c.n + j for i, j in c.well_cells])
    if (
        not np.array_equal(ep["particleid"], np.arange(count))
        or not np.array_equal(ep["particleidloc"], np.arange(count))
        or not np.array_equal(ep["particlegroup"], groups)
        or not np.array_equal(ep["node0"], nodes[groups])
    ):
        raise RuntimeError("MODPATH endpoints do not match well releases.")
    if not np.isin(ep["status"], [2, 3, 4, 5]).all():
        raise RuntimeError("MODPATH reported unreleased, stranded or unfinished particles.")
    occupied = np.zeros(c.n * c.n, dtype=bool)
    occupied[nodes] = True
    crossed = np.zeros(count, dtype=bool)
    paths = []
    for i, p in enumerate(_records(flopy.utils.PathlineFile(folder / "back.mppth"), groups)):
        a = np.column_stack((p["x"], p["y"], p["time"])).astype(float)
        if (
            len(a) < 2
            or not np.isfinite(a).all()
            or a[0, 2] != 0
            or np.any(np.diff(a[:, 2]) < 0)
            or not np.isclose(a[-1, 2], ep["time"][i], rtol=1e-5)
        ):
            raise RuntimeError("Invalid or incomplete MODPATH pathline.")
        # A weak WEL can pass part of its inflow downstream. In backward
        # tracking a path can therefore traverse another pumping cell.
        node = p["node"]
        if np.any((node < 0) | (node >= occupied.size)):
            raise RuntimeError("MODPATH reported a cell outside the model grid.")
        crossed[i] = np.any(occupied[node] & (node != ep["node0"][i]))
        paths.append(a)
    snapshots = {day: np.full((count, 2), np.nan) for day in days}
    for i, ts in enumerate(
        _records(flopy.utils.TimeseriesFile(folder / "back.timeseries"), groups)
    ):
        for day in days:
            match = np.where(np.isclose(ts["time"], day, rtol=1.0e-6, atol=0.0))[0]
            if match.size:
                k = match[0]
                snapshots[day][i] = ts["x"][k], ts["y"][k]
            elif ep["time"][i] > day * 1.00001:
                raise RuntimeError("Missing MP7 time point. Check the requested travel times.")
    source = np.full(count, "Other", dtype="U12")
    source[ep["node"] % c.n == 0] = "Left CHD"
    source[ep["node"] % c.n == c.n - 1] = "Right CHD"
    # RIV is the only package assigned to the upper face in this model.
    source[(ep["status"] == 2) & (ep["cellface"] == 6)] = "River"
    return paths, ep["status"].copy(), source, snapshots, crossed


def track_all(cfg, model, folder, executable) -> tuple[Tracking, ...]:
    """Track all active wells in one MP7 run against the same velocity field.

    Return one result per well in the input order. Without active abstraction,
    there is no well capture to trace and MP7 is not launched. The 1-day
    MODFLOW stress period does not limit steady-state particle travel time.
    """
    c = cfg
    if not c.wells:
        return ()
    if len(c.wells) > MAX_WELLS or len(set(c.well_cells)) != len(c.wells):
        raise ValueError("Select up to five wells in distinct grid cells.")
    if c.q <= 0 or not (0 < c.porosity <= 1):
        raise ValueError("Tracking requires positive abstraction and effective porosity.")
    if c.particles < 8 or c.particles % 8:
        raise ValueError("Use a positive multiple of eight particle positions.")
    days = sorted(set(map(float, c.days)))
    if not days or not np.isfinite(days).all() or days[0] <= 0:
        raise ValueError("Specify positive travel times in days.")
    folder, executable = Path(folder).resolve(), Path(executable).resolve()
    mp = flopy.modpath.Modpath7(
        "back", flowmodel=model, model_ws=str(folder), exe_name=str(executable)
    )
    label = "RIVER LEAKAGE" if c.engine == "mfnwt" else "RIV"
    flopy.modpath.Modpath7Bas(mp, porosity=float(c.porosity), defaultiface={label: 6})
    inflows = _face_inflows(c, mp, folder)
    groups, slots = [], []
    offsets = [0]
    for index, flows in enumerate(inflows):
        group, release = _release(c, flows, index, 1 + offsets[-1])
        groups.append(group)
        slots.append(release)
        offsets.append(offsets[-1] + len(release))
    flopy.modpath.Modpath7Sim(
        mp,
        simulationtype="combined",
        trackingdirection="backward",
        weaksinkoption="pass_through",
        weaksourceoption="stop_at",
        referencetime=float(mp.time_end),
        stoptimeoption="extend",
        timepointdata=[len(days), np.asarray(days)],
        particlegroups=groups,
    )
    _run(mp, executable, folder)
    paths, status, sources, snapshots, crossed = _read(c, folder, slots, days)
    results = []
    for i, flows in enumerate(inflows):
        # Slice by actual releases. Well cells with through-flow have fewer
        # particles and different release slots from a fully capturing cell.
        part = slice(offsets[i], offsets[i + 1])
        strong = bool(np.all(flows >= 0.0))
        messages = _warnings(c, flows, strong, sources[part], crossed[part])
        results.append(
            Tracking(
                paths=paths[part],
                status=status[part],
                sources=sources[part],
                messages=messages,
                strong_sink=strong,
                inflows=flows,
                snapshots={day: xy[part] for day, xy in snapshots.items()},
                slots=slots[i],
                count=c.particles,
                dx=c.dx,
                particle_ids=np.arange(part.start + 1, part.stop + 1),
                crossed_well=crossed[part],
            )
        )
    return tuple(results)


def _warnings(c, inflows, strong, sources, crossed):
    messages = []
    if not strong:
        messages.append(
            "Through-flow occurs in the well cell. Backward paths sample the "
            "inflowing faces, which may include bypassing water. The capture "
            "boundary is uncertain. Refine the grid or increase pumping."
        )
    if not np.isclose(inflows.sum(), c.q, rtol=1.0e-3, atol=1.0e-4):
        messages.append(
            "Well-cell lateral inflow differs from abstraction. Check for river "
            "exchange in the cell or local balance error before interpreting capture."
        )
    other = int(np.sum(sources == "Other"))
    if other:
        messages.append(
            f"{other} particles ended inside the grid away from a recognised "
            "source. These may represent stagnation or local flow termination."
        )
    if crossed.any():
        number = int(crossed.sum())
        subject = "One path enters" if number == 1 else f"{number} paths enter"
        messages.append(
            f"{subject} another pumping cell. MODPATH allows through-flow at weak "
            "sinks. The sampled capture areas may overlap on this grid. Refine "
            "the grid before interpreting their separation."
        )
    return messages


def track(cfg, model, folder, executable):
    """Compatibility entry point for runs with at most one active well."""
    if len(cfg.wells) > 1:
        raise ValueError("Use track_all for simultaneous wells.")
    results = track_all(cfg, model, folder, executable)
    return results[0] if results else None
