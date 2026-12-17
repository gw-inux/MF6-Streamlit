"""A completed run is a snapshot, independent of subsequent input edits."""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import platform
import tempfile
import time
import zipfile
from dataclasses import asdict, dataclass
from io import BytesIO, StringIO
from pathlib import Path

import numpy as np
from scipy.interpolate import RegularGridInterpolator

from .analytical import Reference
from .config import SECONDS, VERSION, Config, conductivity, river_intersections
from .flow import solve


_LINUX_HASHES = {
    "mf6": "16bd7ea66b1d8440af4168619f5bcc4518e69da4814ef4ceadb2b3407e1a0082",
    "mfnwt": "fb3c66303c270e9ef2753d1057a7bda8c9f60eeda0f43a9c1afe4d679b8ec33d",
    "mp7": "097afea8dc8bec3b69765ada3f91f8d6728210de445f4c0b3c31be1dacf747a1",
}


def program(name, work=None):
    """Use bundled engines. Cloud builds expand only the engine(s) needed for this run."""
    if name not in _LINUX_HASHES:
        raise ValueError("Unsupported groundwater program.")
    system = platform.system()
    if system not in ("Windows", "Linux") or platform.machine().lower() not in ("x86_64", "amd64"):
        raise RuntimeError(
            "The included executables support 64-bit Windows and Linux on Intel/AMD processors."
        )
    root = Path(__file__).resolve().parent / "bin"
    exe = (
        root
        / ("win64" if system == "Windows" else "linux")
        / (name + (".exe" if system == "Windows" else ""))
    )
    packed = exe.with_suffix(".gz")
    if system == "Linux" and work is not None and packed.is_file():
        # Leave the deployment repository untouched. Each run has
        # a private directory, avoiding collisions between concurrent users.
        dest = Path(work) / ".engines" / name
        dest.parent.mkdir(exist_ok=True)
        with gzip.open(packed, "rb") as src, dest.open("xb") as out:
            shutil.copyfileobj(src, out, length=1024**2)
        with dest.open("rb") as src:
            if hashlib.file_digest(src, "sha256").hexdigest() != _LINUX_HASHES[name]:
                raise RuntimeError(f"Checksum mismatch for {name}. Restore the original .gz file.")
        dest.chmod(0o700)
        return dest
    if not exe.is_file():
        raise FileNotFoundError(
            f"Missing {exe.name}. Extract the full archive, including bin, before starting the lab."
        )
    if system == "Linux" and not exe.stat().st_mode & 0o100:
        exe.chmod(exe.stat().st_mode | 0o100)
    return exe


def reference(c):
    if not c.simple:
        raise ValueError("The reference requires one active well, uniform K and no river.")
    return Reference(
        k=c.k * SECONDS,
        q=c.q,
        porosity=c.porosity,
        thickness=c.b,
        h_left=c.h_left,
        h_right=c.h_right,
        length=c.span,
        unconfined=c.unconfined,
        x_well=c.wx - c.dx / 2,
    )


@dataclass
class Run:
    c: Config
    hk: np.ndarray
    heads: np.ndarray
    budget: dict
    tracks: tuple
    elapsed: tuple
    files: bytes

    @property
    def particles(self):
        """One-well interface for the homogeneous benchmark."""
        return self.tracks[0] if self.tracks else None

    @property
    def well_heads(self):
        return tuple(float(self.heads[cell]) for cell in self.c.well_cells)

    @property
    def totals(self):
        return np.sum(list(self.budget.values()), axis=0)

    @property
    def error(self):
        i, o = self.totals
        return float(200 * (i - o) / (i + o))

    @property
    def well_head(self):
        return self.well_heads[0] if self.c.wells else None

    @property
    def warnings(self):
        c = self.c
        msg = [
            (f"W{number} · " if len(self.tracks) > 1 else "") + note
            for number, track in enumerate(self.tracks, 1)
            for note in track.messages
        ]
        if c.unconfined and self.heads.max() >= c.top:
            msg.append("Some heads reach the model top. The convertible layer is locally confined.")
        if not c.unconfined and self.heads.min() < c.top:
            msg.append(
                "Head falls below the layer top. The constant-thickness calculation is formally confined. Try the unconfined model."
            )
        if c.field == "random" and min(c.block_x, c.block_y) < c.dx:
            msg.append(
                "Some K blocks are narrower than a cell. Refinement will resolve more of this field."
            )
        if c.simple:
            ref = reference(c)
            if ref.stagnation < c.dx * 3:
                msg.append(
                    "The reference stagnation point is within three cell widths of the well. Refine the grid to resolve the divide."
                )
            if (
                ref.width > 2 * min(c.wy, c.size - c.wy)
                or ref.stagnation >= c.size - c.wx - c.dx / 2
            ):
                msg.append(
                    "The ideal capture zone approaches or crosses the boundaries. The finite domain can strongly affect the result."
                )
        return msg


def _snapshot(folder):
    """Keep portable model input files. Omit bulky arrays of native output."""
    dest = BytesIO()
    omit = {
        ".lst",
        ".list",
        ".hds",
        ".cbc",
        ".grb",
        ".mppth",
        ".mpend",
        ".timeseries",
        ".mpnam.out",
        ".mplst",
        ".ts",
        ".mpobs",
        ".budget",
        ".out",
        ".mpts",
        ".pathline",
        ".endpoint",
        ".log",
    }
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for path in folder.iterdir():
            if path.is_file() and path.suffix.lower() not in omit and "console" not in path.name:
                z.write(path, path.name)
    return dest.getvalue()


def simulate(c, stage=None):
    c.validate()
    hk = conductivity(c)
    rivers = river_intersections(c)
    with tempfile.TemporaryDirectory(prefix="pumping_") as name:
        work = Path(name).resolve()
        t0 = time.perf_counter()
        m, head, budget = solve(c, hk, rivers, work, program(c.engine, work))
        t1 = time.perf_counter()
        tracks = ()
        if c.wells:
            from .tracking import track_all

            if stage:
                stage()
            tracks = track_all(c, m, work, program("mp7", work))
            if len(tracks) != len(c.wells):
                raise RuntimeError("The returned MODPATH groups do not match the active wells.")
        duration = time.perf_counter() - t1 if tracks else 0.0
        return Run(c, hk, head, budget, tracks, (t1 - t0, duration), _snapshot(work))


def stagnation(run):
    """Only on a symmetry axis. Fit a parabola at the first interior head maximum."""
    c = run.c
    if not c.simple or c.row != c.n // 2 or not run.particles.strong_sink:
        return None
    h = run.heads[c.row, c.col :]
    peaks = np.flatnonzero((h[1:-1] >= h[:-2]) & (h[1:-1] > h[2:])) + 1
    if not len(peaks) or peaks[0] < 2:
        return None
    j = peaks[0]
    return (j + 0.5 * (h[j - 1] - h[j + 1]) / (h[j - 1] - 2 * h[j] + h[j + 1])) * c.dx


def extremal_paths(run):
    """Ordered extremes at the left CHD. No hull or closure across sources."""
    p = run.particles
    if not run.c.simple or not p.strong_sink or not all(s == "Left CHD" for s in p.sources):
        return []
    y = [path[-1, 1] for path in p.paths]
    return [p.paths[int(i)] for i in (np.argmin(y), np.argmax(y))]


def width_at(run, x):
    """Distance between extreme paths on a finite upstream section."""
    ys = []
    for path in extremal_paths(run):
        idx = np.flatnonzero((path[:-1, 0] >= x) & (path[1:, 0] < x))
        if not len(idx):
            return None
        a, b = path[idx[-1] : idx[-1] + 2, :2]
        ys.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
    return abs(ys[1] - ys[0]) if len(ys) == 2 else None


def closed_area(xy):
    if len(xy) < 3 or not np.isfinite(xy).all():
        return None
    x, y = np.asarray(xy).T
    return 0.5 * abs(x @ np.roll(y, -1) - y @ np.roll(x, -1))


def difference(a, b):
    """Comparison minus reference on reference centres in both data footprints."""
    if a.c.size == b.c.size and a.c.n == b.c.n:
        return b.heads - a.heads
    approx = RegularGridInterpolator((b.c.y, b.c.x), b.heads, bounds_error=False, fill_value=np.nan)
    return approx((a.c.y[:, None], a.c.x[None, :])) - a.heads


def _array_csv(array, header):
    txt = StringIO()
    np.savetxt(txt, array, delimiter=",", fmt="%.11g", header=header, comments="")
    return txt.getvalue()


def export(run, include_reference=False):
    """Portable inputs and tidy tables. Numerical coordinates are absolute."""
    buf = BytesIO()
    c = run.c
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        with zipfile.ZipFile(BytesIO(run.files)) as files:
            for name in files.namelist():
                z.writestr("native/" + name, files.read(name))
        data = {
            "lab": VERSION,
            "inputs": asdict(c),
            "dx_m": c.dx,
            "h_left_m": c.h_left,
            "h_right_m": c.h_right,
            "top_m": c.top,
            "bottom_m": c.bottom,
            "well_cell_centre_m": c.centres[0] if len(c.wells) == 1 else None,
            "active_well_count": len(c.wells),
            "active_wells_m": c.wells,
            "well_cell_centres_m": c.centres,
            "well_heads_m": run.well_heads,
            "active_rate_per_well_m3_d": c.q if c.wells else 0.0,
            "total_abstraction_m3_d": c.total_q,
            "tracking_performed": bool(run.tracks),
            "budget_in_out_m3_d": run.budget,
            "discrepancy_percent": run.error,
            "warnings": run.warnings,
        }
        z.writestr("run.json", json.dumps(data, indent=2))
        z.writestr(
            "budget.csv",
            "boundary,in_m3_d,out_m3_d\n"
            + "".join(f"{k},{i:.10g},{o:.10g}\n" for k, (i, o) in run.budget.items()),
        )
        xx, yy = np.meshgrid(c.x, c.y)
        z.writestr(
            "grid.csv",
            _array_csv(
                np.column_stack([a.ravel() for a in (xx, yy, run.heads, run.hk / SECONDS)]),
                "x_m,y_m,head_m,K_m_s",
            ),
        )
        if c.river:
            z.writestr(
                "river.csv",
                "row_1based,column_1based,reach_m,conductance_m2_d,stage_m,bed_m,exchange_into_aquifer_m3_d\n"
                + "".join(
                    f"{i + 1},{j + 1},{length:.10g},{c.river_cond * length:.10g},{c.river_stage:.10g},{c.river_bed:.10g},{c.river_cond * length * (c.river_stage - max(run.heads[i, j], c.river_bed)):.10g}\n"
                    for i, j, length in river_intersections(c)
                ),
            )
        if run.tracks:
            z.writestr(
                "wells.csv",
                "well_id,x_requested_m,y_requested_m,x_center_m,y_center_m,row_1based,column_1based,abstraction_m3_d,head_m,particles_released\n"
                + "".join(
                    f"W{k},{x:.10g},{y:.10g},{xc:.10g},{yc:.10g},{i + 1},{j + 1},{c.q:.10g},{head:.10g},{len(t.paths)}\n"
                    for k, ((x, y), (xc, yc), (i, j), head, t) in enumerate(
                        zip(c.wells, c.centres, c.well_cells, run.well_heads, run.tracks), 1
                    )
                ),
            )
            z.writestr(
                "endpoints.csv",
                "particle_id,status,endpoint_group,well_id,crossed_other_well\n"
                + "".join(
                    f"{pid},{code},{source},W{w},{int(other)}\n"
                    for w, t in enumerate(run.tracks, 1)
                    for pid, code, source, other in zip(
                        t.particle_ids, t.status, t.sources, t.crossed_well
                    )
                ),
            )
            with z.open("pathlines.csv", "w") as stream:
                stream.write(b"particle_id,x_m,y_m,elapsed_d,well_id\n")
                for w, t in enumerate(run.tracks, 1):
                    for pid, path in zip(t.particle_ids, t.paths):
                        np.savetxt(stream, path, fmt=f"{pid},%.11g,%.11g,%.11g,W{w}")
            for day in c.days:
                z.writestr(
                    f"particles_{day:g}d.csv",
                    "particle_id,x_m,y_m,well_id\n"
                    + "".join(
                        f"{pid},{x:.11g},{y:.11g},W{w}\n"
                        for w, t in enumerate(run.tracks, 1)
                        for pid, (x, y) in zip(t.particle_ids, t.points(day))
                    ),
                )
        if include_reference and c.simple:
            r = reference(c)

            def curve(key, xy):
                z.writestr(
                    "reference/" + key + ".csv",
                    _array_csv(np.array(xy).T + [c.wx, c.wy], "x_m,y_m"),
                )

            curve("divide", r.envelope(c.wx))
            for t in c.days:
                try:
                    curve(
                        ("dupuit_" if c.unconfined else "bear_jacobs_") + f"{t:g}d", r.isochrone(t)
                    )
                except ValueError as exc:
                    z.writestr(f"reference/omitted_{t:g}d.txt", str(exc))
    return buf.getvalue()
