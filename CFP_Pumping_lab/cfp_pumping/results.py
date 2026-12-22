"""Cross-check CFP, binary heads, cell budgets and the pumping schedule.

All stored rates use m³/s. Rates are end-of-step values over the interval
(t[i-1], t[i]]. A positive signed balance term supplies the coupled system.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from cfp_pumping.model import (
    BOTTOM,
    HEAD,
    PIPE_Z,
    VERSION,
    Case,
    executable,
    launch,
    periods,
    write_inputs,
)

from cfp_pumping.diagnostics import (
    FAILURE,
    INPUTS as IN_FILES,
    Report,
    RunFailed,
    add_logs,
    capture,
    input_archive,
    input_files,
)


def schedule(case):
    entries = [
        (ip, j, 0 if ip == 1 else p.seconds // p.steps, p.well_rate)
        for ip, p in enumerate(periods(case), 1)
        for j in range(1, p.steps + 1)
    ]
    ip, step, dt, q = (np.array(s) for s in zip(*entries))
    return ip, step, dt, np.cumsum(dt), q


def listing_blocks(path, pairs, case):
    """Scan all status lines. Keep one result block, even with verbose iterations."""
    header = re.compile(r"STRESS PERIOD/TIME STEP\s+(\d+)\s+(\d+)")
    seen = 0
    block = None
    keyword = False
    with path.open(encoding="ascii", errors="replace") as listing:
        for line in listing:
            stripped = line.lstrip()
            if "KEYWORD CADS ACTIVE" in line:
                keyword = True
            if stripped and not stripped[0].isdigit() and FAILURE.search(line):
                raise ValueError(line.strip()[:360])
            if "STRESS PERIOD/TIME STEP" in line:
                m = header.search(line)
                if (
                    block is not None
                    or not m
                    or seen >= len(pairs)
                    or tuple(map(int, m.groups())) != pairs[seen]
                ):
                    raise ValueError("Missing or out-of-order CFP results.")
                block = []
            elif block is not None:
                if "BUDGET OF THE PIPE" in line:
                    yield seen, "".join(block)
                    seen += 1
                    block = None
                else:
                    block.append(line)
    if block is not None or seen != len(pairs):
        raise ValueError(f"Incomplete CFP listing. {seen} of {len(pairs)} steps.")
    if keyword != (case.cads > 0):
        raise ValueError("CFPv2 CADS activation in pump.list differs from pump.cfp.")


def parse_listing(path, case):
    """Use CFP's actual FLOW flag, reported Reynolds number and signed node fluxes."""
    ip, step, _, t, q = schedule(case)
    pairs = list(zip(ip, step))
    n = len(case.cols)
    fixed = case.fixed_nodes
    a = np.empty((len(t), n, 8))
    re_values = np.empty((len(t), n - 1))
    turbulent = np.zeros_like(re_values, dtype=bool)
    rounded_q = np.empty_like(re_values)
    for k, block in listing_blocks(path, pairs, case):
        rows = block.partition("NODE#")[2].splitlines()
        if not rows or "QWELL" not in rows[0] or "QFIX" not in rows[0]:
            raise ValueError(
                "This app requires the CFPv2 node table with QWELL and QFIX."
            )
        if "DRY!" in block or re.search(r"\dDRY\b", block):
            raise ValueError(
                "A conduit node went dry. Reduce pumping or increase the supply to the conduit."
            )
        for j in range(n):
            line = rows[1 + j]
            # I5 is followed directly by G14.7. Negative heads can touch the ID.
            if int(line[:5]) != j + 1 or ("FIX" in line) != (j + 1 in fixed):
                raise ValueError(
                    f"Unexpected CFP node or boundary at step {k}, node {j + 1}."
                )
            vals = [
                float(s) for s in line[5:].replace("FIX", " ").replace("D", "E").split()
            ]
            if len(vals) == 12 and "CADS RECHARGE" not in rows[0]:
                vals.insert(4, 0.0)
            if len(vals) != 13:
                raise ValueError("Unrecognized node record in CFPv2 listing.")
            if vals[4] != 0:
                raise ValueError(
                    "Unexpected CADS recharge in a zero-recharge experiment."
                )
            a[k, j] = [vals[i] for i in [0, 1, 2, 3, 5, 6, 7, 12]]
        count = 0
        for line in rows[n + 1 :]:
            if "BUDGET OF THE PIPE" in line:
                break
            if line[18:22] not in ("LAMI", "TURB"):
                continue
            j = count
            if j >= n - 1 or list(map(int, line[:15].split())) != [j + 1, j + 1, j + 2]:
                raise ValueError("Unexpected tube direction, identity or topology.")
            # Extract fields by width. Residence time may overflow at near-zero flow.
            turbulent[k, j] = line[18:22] == "TURB"
            rounded_q[k, j] = float(line[24:39])
            re_values[k, j] = float(line[69:84])
            count += 1
        if count != n - 1:
            raise ValueError(
                f"Missing tube output at step {k}. Expected {n - 1}, read {count}."
            )
    h, hm, ex, cads, pfps, direct, well, fix = np.moveaxis(a, -1, 0)
    if not np.isfinite(a).all() or not np.isfinite(re_values).all():
        raise ValueError("Non-finite CFP results.")
    if case.laminar_only and np.any(turbulent):
        raise ValueError(
            "The imposed transition thresholds were exceeded. Disable the laminar experiment or reduce the rate."
        )
    target = np.zeros_like(well)
    target[:, case.well - 1] = q
    if not np.allclose(well, target, atol=0, rtol=2e-6) or np.any(direct != 0):
        raise ValueError(
            "The signed CFP QWELL schedule or the zero-recharge condition failed verification."
        )
    if np.min(h) <= PIPE_Z + case.diameter / 2 or np.max(np.abs(pfps)) > 1.0e-10:
        raise ValueError(
            "The run leaves the full-pipe regime. Reduce pumping or increase hydraulic supply."
        )
    if np.max(np.abs(fix[:, [j for j in range(n) if j + 1 not in fixed]])) > 1e-10:
        raise ValueError("An unexpected node supplies fixed-head flow.")
    for j in fixed:
        if not np.allclose(h[:, j - 1], HEAD, rtol=0, atol=2e-8):
            raise ValueError("Specified conduit head changed during simulation.")
    if not case.cads and np.any(cads != 0):
        raise ValueError("Unexpected CAD storage in a run with CADS disabled.")
    # The listing rounds Q to 1e-5 m³/s. Use the higher precision output even
    # for very small recovery flows. Verify each tube against listing and time.
    tubes = np.empty_like(rounded_q)
    files = {f.name.upper(): f for f in path.parent.iterdir()}
    for j in range(n - 1):
        p = files[f"TUBE{j + 1:08d}.OUT"]
        series = np.loadtxt(p, skiprows=1, usecols=(0, 1), ndmin=2)
        if series.shape != (len(t), 2) or not np.array_equal(series[:, 0], t + 1):
            raise ValueError(f"Tube {j + 1} output times differ from the schedule.")
        tubes[:, j] = series[:, 1]
    if not np.allclose(rounded_q, tubes, atol=5.1e-6, rtol=6e-5):
        raise ValueError("Tube time series disagree with the CFP listing.")
    return h, hm, ex, cads, well, fix, tubes, re_values, turbulent


def read_matrix(work, case, ex):
    import flopy

    ip, step, _, t, _ = schedule(case)
    hf = flopy.utils.HeadFile(str(work / "pump.hds"))
    try:
        if not np.array_equal(hf.get_times(), t + 1):
            raise ValueError("Head file does not match the elapsed times.")
        matrix = hf.get_alldata(mflay=0)
    finally:
        hf.close()
    if (
        matrix.shape != (len(t), *case.grid.shape)
        or not np.isfinite(matrix).all()
        or np.min(matrix) <= BOTTOM
        or np.max(matrix) > HEAD + 1.0
    ):
        raise ValueError(
            "Dry, missing or invalid matrix heads. Check the extraction rate."
        )
    if not np.allclose(matrix[:, :, [0, -1]], HEAD, atol=1e-6):
        raise ValueError("Matrix specified heads changed.")
    # Rate terms from binary data preserve precision. Record 0 is steady and
    # has no STORAGE. No extra net exchange term is added to the coupled budget.
    left = np.zeros(len(t))
    right = np.zeros(len(t))
    storage = np.zeros(len(t))
    cb = flopy.utils.CellBudgetFile(str(work / "pump.cbc"))
    try:
        # Request full 3D arrays. Some CFP builds miswrite the compact list
        # of constant-head flows. Independently cross-check both boundary
        # fluxes with right-face flows on the two interior interfaces.
        for label in ("CONSTANT HEAD", "FLOW RIGHT FACE", "STORAGE"):
            idx = [
                i
                for i, n in enumerate(cb.recordarray["text"])
                if n.strip() == label.encode()
            ]
            start = 1 if label == "STORAGE" else 0
            if len(idx) != len(t) - start:
                raise ValueError(f"Incorrect number of {label} records.")
            for k, rec in enumerate(idx, start):
                hdr = cb.recordarray[rec]
                if (hdr["kper"], hdr["kstp"]) != (ip[k], step[k]):
                    raise ValueError(f"Incorrect budget record sequence for {label}.")
                data = cb.get_data(idx=rec)[0]
                if data.shape != (1, *case.grid.shape):
                    raise ValueError("Expected noncompact 3D cell budget arrays.")
                if label == "STORAGE":
                    storage[k] = data.sum(dtype=np.float64)
                elif label == "CONSTANT HEAD":
                    if np.any(data[:, :, 1:-1] != 0):
                        raise ValueError("Constant head found at an internal cell.")
                    left[k] = data[0, :, 0].sum(dtype=np.float64)
                    right[k] = data[0, :, -1].sum(dtype=np.float64)
                else:
                    # CFPv2 includes the flux from a co-located CH cell
                    # through the wall in its CONSTANT HEAD record. Check
                    # it here, without adding it to the external budget again.
                    faces = (
                        data[0, :, 0].sum(dtype=np.float64)
                        - (ex[k, 0] if case.left_indirect else 0),
                        -data[0, :, -2].sum(dtype=np.float64)
                        - (ex[k, -1] if case.right_indirect else 0),
                    )
                    if not np.allclose(
                        [left[k], right[k]], faces, atol=2e-10, rtol=1.0e-5
                    ):
                        raise ValueError(
                            "Constant-head rates disagree with intercell flow plus endpoint wall exchange."
                        )
    finally:
        cb.close()
    return matrix, left, right, storage


@dataclass
class Run:
    case: Case
    t: np.ndarray
    dt: np.ndarray
    h: np.ndarray
    matrix: np.ndarray
    exchange: np.ndarray
    cads: np.ndarray
    well: np.ndarray
    fix: np.ndarray
    tubes: np.ndarray
    reynolds: np.ndarray
    turbulent: np.ndarray
    rates: pd.DataFrame
    seconds: float
    inputs: dict
    engine: str
    report: Report | None = None

    @property
    def stop(self):
        return int(np.searchsorted(self.t, self.case.pump_min * 60))

    def heads(self, obs):
        k, r, c = obs.locate(self.case)
        return np.column_stack(
            (self.h[:, self.case.well - 1], self.h[:, k], self.matrix[:, r, c])
        )

    def volumes(self, i=None):
        # Integrate each rate over its own interval, with no one-second SS volume.
        x = self.rates.mul(self.dt, axis=0)
        return x.iloc[: None if i is None else i + 1].sum()

    def cads_audit(self):
        """Check storage against head changes, independently of the rate budget."""
        # CADS area is W times effective tube length, divided between the ends.
        half = np.diff(self.case.nodes_x) * (self.case.tortuosity * self.case.cads / 2)
        areas = np.r_[0, half] + np.r_[half, 0]
        area = float(areas.sum())
        node_head = (self.h[0] - self.h) * areas
        by_head = node_head.sum(axis=1)
        # Check each node too. Equal and opposite errors can cancel in the total.
        node_flux = -self.cads * self.dt[:, None]
        node_error = np.abs(node_head - node_flux.cumsum(axis=0)).max(axis=0)
        rates = self.rates.CADS.to_numpy()
        by_flux = np.cumsum(rates * self.dt)
        error = float(np.max(np.abs(by_head - by_flux)))
        # The listing prints seven significant figures for node heads and rates.
        # Allow rounding in both inputs, scaled to the physical size of the run.
        scale = np.abs(self.h).max(axis=0) * areas + np.abs(node_flux).sum(axis=0)
        tolerance = float(1e-9 + 3e-6 * scale.sum())
        node_tolerance = 1e-10 + 3e-6 * scale
        worst = int(np.argmax(node_error / node_tolerance))
        return dict(
            width_m=self.case.cads,
            area_m2=area,
            peak_abs_rate_m3s=float(np.abs(rates[1:]).max()),
            net_release_at_shutoff_m3=float(by_flux[self.stop]),
            net_recharge_during_recovery_m3=float(by_flux[self.stop] - by_flux[-1]),
            release_from_heads_m3=float(by_head[self.stop]),
            max_abs_difference_m3=error,
            tolerance_m3=tolerance,
            worst_node=worst + 1,
            worst_node_error_m3=float(node_error[worst]),
            worst_node_tolerance_m3=float(node_tolerance[worst]),
            consistent=bool(
                error <= tolerance and node_error[worst] <= node_tolerance[worst]
            ),
        )

    def audit(self):
        volume = self.volumes()
        pump = self.volumes(self.stop)
        denom = self.case.volume
        return dict(
            requested_m3=denom,
            reported_m3=-volume.Well if volume.Well else 0.0,
            pump_residual_m3=pump.Residual,
            residual_m3=volume.Residual,
            peak_residual_m3s=float(self.rates.Residual.iloc[1:].abs().max()),
            peak_pipe_residual_m3s=float(self.rates.PipeResidual.iloc[1:].abs().max()),
            max_cumulative_error_pct=float(
                100
                * np.max(np.abs(np.cumsum(self.rates.Residual.to_numpy() * self.dt)))
                / denom
            )
            if denom
            else None,
        )

    def warnings(self):
        c = self.case
        a = self.audit()
        notes = []
        if (
            a["max_cumulative_error_pct"] is not None
            and a["max_cumulative_error_pct"] > 0.1
        ):
            notes.append(
                f"Maximum cumulative water imbalance is {a['max_cumulative_error_pct']:.3g}% of pumped volume. Inspect the budget before interpreting the curves."
            )
        if a["peak_residual_m3s"] > max(1e-8, 0.005 * c.q_m3s):
            notes.append(
                "A step has a coupled residual above the numerical screening tolerance. Review the rate balance."
            )
        if c.confined and self.matrix.min() < HEAD - 2.0:
            notes.append(
                "Matrix head falls below the assumed confined aquifer top. Reconsider the confined representation."
            )
        if c.cads and not self.cads_audit()["consistent"]:
            notes.append(
                "Storage check failed. CAD storage rates and changes in conduit heads disagree."
            )
        if c.cads and c.q_ls and np.abs(self.cads).max() < 1e-12:
            notes.append("CADS was requested but no CAD storage response was resolved.")
        return notes


def collect(work, case, seconds=0.0, exe=None):
    """Reject incomplete, inconsistent or non-physical results before archiving."""
    work = Path(work)
    _, _, dt, t, _ = schedule(case)
    h, hm, ex, cads, well, fix, tubes, reynolds, turbulent = parse_listing(
        work / "pump.list", case
    )
    matrix, left, right, storage = read_matrix(work, case, ex)
    if not np.allclose(
        hm, matrix[:, case.grid.mid, list(case.cols)], atol=3e-6, rtol=3e-6
    ):
        raise ValueError(
            "Matrix heads in CFP and the MODFLOW head file are inconsistent."
        )
    if not np.allclose(h[0], HEAD, atol=2e-6) or not np.allclose(
        matrix[0], HEAD, atol=2e-6
    ):
        raise ValueError(
            "The initial no-stress steady state is inconsistent with the two boundaries."
        )
    # CFP EXCHANGE and CAD STORAGE are positive out of the pipe. Reverse
    # them when reporting contributions into the conduit. Tube flows cancel.
    rates = pd.DataFrame(
        dict(
            Left=left,
            Right=right,
            Fixed=fix.sum(axis=1),
            Storage=storage,
            CADS=-cads.sum(axis=1),
            Well=well.sum(axis=1),
        )
    )
    rates["Residual"] = rates.sum(axis=1)
    rates["Exchange"] = -ex.sum(axis=1)
    rates["PipeResidual"] = rates.Fixed + rates.CADS + rates.Well + rates.Exchange
    rates["MatrixResidual"] = rates.Left + rates.Right + rates.Storage - rates.Exchange
    # Subtotals for the two CH columns, never additional external sources.
    rates["LeftWall"] = -ex[:, 0] if case.left_indirect else 0.0
    rates["RightWall"] = -ex[:, -1] if case.right_indirect else 0.0
    if not np.isfinite(rates.to_numpy()).all():
        raise ValueError("Non-finite water budget.")
    if rates.PipeResidual.iloc[1:].abs().max() > max(1e-9, 0.001 * case.q_m3s):
        raise ValueError(
            "Conduit water balance failed. Inspect the WELL, exchange and CADS terms."
        )
    if not np.isclose(-np.dot(rates.Well, dt), case.volume, rtol=2e-6, atol=1e-10):
        raise ValueError("Integrated CFP extraction differs from requested volume.")
    inputs = {f"pump.{ext}": (work / f"pump.{ext}").read_bytes() for ext in IN_FILES}
    engine = hashlib.sha256(Path(exe or executable()).read_bytes()).hexdigest()
    return Run(
        case,
        t,
        dt,
        h,
        matrix,
        ex,
        cads,
        well,
        fix,
        tubes,
        reynolds,
        turbulent,
        rates,
        seconds,
        inputs,
        engine,
    )


def preview_inputs(case):
    """Prepare a fresh, audited deck without executing the solver."""
    with tempfile.TemporaryDirectory(prefix="cfp_preview_") as folder:
        work = Path(folder)
        write_inputs(work, case, executable())
        inputs = input_files(work)
        return inputs, input_archive(case, inputs)


def simulate(case, *, timeout=360):
    """Collect diagnostics before cleanup, including validation and timeout failures."""
    with tempfile.TemporaryDirectory(prefix="cfp_pump_") as folder:
        work = Path(folder)
        stage = "prepare"
        try:
            exe = executable()
            write_inputs(work, case, exe)
            stage = "launch"
            elapsed = launch(work, exe, timeout=timeout)
            stage = "validate"
            run = collect(work, case, elapsed, exe)
        except Exception as exc:
            raise RunFailed(capture(work, case, stage, exc)) from exc
        run.report = capture(work, case, "complete")
        return run


HEAD_LABELS = ["Pump", "Conduit observation", "Matrix observation"]
COMPONENTS = {
    "Left": "Left boundary",
    "Right": "Right boundary",
    "Fixed": "Conduit end",
    "Storage": "Matrix storage",
    "CADS": "CAD storage",
    "Well": "Pump",
}


def time_frame(r, obs):
    h = r.heads(obs)
    ip, step, _, _, _ = schedule(r.case)
    phase = np.where(
        r.t == 0, "Steady", np.where(r.t <= r.case.pump_min * 60, "Pumping", "Recovery")
    )
    out = pd.DataFrame(
        dict(
            time_s=r.t,
            time_h=r.t / 3600,
            dt_s=r.dt,
            period=ip,
            step=step,
            phase=phase,
            extraction_Ls=-1000 * r.rates.Well,
        )
    )
    for j, k in enumerate(["pump", "obs_conduit", "obs_matrix"]):
        out[k + "_head_m"] = h[:, j]
        out[k + "_drawdown_m"] = h[0, j] - h[:, j]
    out["extraction_m3s"] = -r.rates.Well
    return out


def export_run(r, obs):
    """Portable input deck and reproducible, machine-readable diagnostic output."""
    import flopy

    grid = r.case.grid
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as z:

        def table(name, frame):
            z.writestr(name, frame.to_csv(index=False, float_format="%.11g"))

        for name, data in r.inputs.items():
            z.writestr("model/" + name, data)
        meta = dict(
            version=VERSION,
            cfpv2_sha256=r.engine,
            flopy=flopy.__version__,
            case=asdict(r.case),
            extraction_m3s=r.case.q_m3s,
            effective_thresholds=r.case.thresholds,
            left_mode=r.case.mode("left"),
            right_mode=r.case.mode("right"),
            node_wall_m_s=r.case.wall_values,
            wall_budget="LeftWall and RightWall are included in Left and Right. Fixed sums direct CFP end flows.",
            observation=asdict(obs),
            audit=r.audit(),
            cads_audit=r.cads_audit(),
            warnings=r.warnings(),
            matrix_x_m=grid.xc,
            cell_width_x_m=grid.dx,
            cell_width_y_m=grid.dy,
            matrix_y_m=grid.yc,
            conduit_x_m=r.case.nodes_x,
            coordinates="x and y from domain centre, east and north positive. Raw solver datum.",
            signs="Rates into the system positive, exchange positive into pipe in rates.csv. Node exchange in nodes.csv uses the native sign, positive into matrix. Tube flow positive east.",
            time="End of interval. Solver time = elapsed time + 1 second. Steady state has zero duration in the analysis.",
        )
        z.writestr("settings.json", json.dumps(meta, indent=2))
        add_logs(z, r.report)
        table("observations.csv", time_frame(r, obs))
        rates = r.rates.add_suffix("_m3s")
        rates.insert(0, "time_s", r.t)
        rates.insert(1, "dt_s", r.dt)
        table("rates.csv", rates)
        vol = r.rates.mul(r.dt, axis=0).cumsum().add_suffix("_m3")
        vol.insert(0, "time_s", r.t)
        table("volumes.csv", vol)
        n = len(r.case.cols)
        table(
            "nodes.csv",
            pd.DataFrame(
                dict(
                    time_s=np.repeat(r.t, n),
                    node=np.tile(np.arange(1, n + 1), len(r.t)),
                    x_m=np.tile(r.case.nodes_x, len(r.t)),
                    conduit_head_m=r.h.ravel(),
                    matrix_head_m=r.matrix[
                        :, r.case.grid.mid, list(r.case.cols)
                    ].ravel(),
                    exchange_to_matrix_m3s=r.exchange.ravel(),
                    cad_storage_native_m3s=r.cads.ravel(),
                    QWELL_m3s=r.well.ravel(),
                    QFIX_m3s=r.fix.ravel(),
                )
            ),
        )
        table(
            "tubes.csv",
            pd.DataFrame(
                dict(
                    time_s=np.repeat(r.t, n - 1),
                    tube=np.tile(np.arange(1, n), len(r.t)),
                    midpoint_x_m=np.tile(r.case.midpoints, len(r.t)),
                    Q_m3s=r.tubes.ravel(),
                    Re=r.reynolds.ravel(),
                    regime=np.where(r.turbulent.ravel(), "turbulent", "laminar"),
                )
            ),
        )
        arr = io.BytesIO()
        np.savez_compressed(
            arr,
            head_m=r.matrix,
            time_s=r.t,
            x_m=grid.xc,
            y_m=grid.yc,
            delr_m=grid.dx,
            delc_m=grid.dy,
        )
        z.writestr("matrix_heads.npz", arr.getvalue())
        for i, k in [(0, "initial"), (r.stop, "shutoff"), (-1, "final")]:
            table(
                f"matrix_{k}.csv",
                pd.DataFrame(
                    dict(
                        x_m=np.tile(grid.xc, len(grid.yc)),
                        y_m=np.repeat(grid.yc, len(grid.xc)),
                        head_m=r.matrix[i].ravel(),
                        drawdown_m=(r.matrix[0] - r.matrix[i]).ravel(),
                    )
                ),
            )
    return source.getvalue()
