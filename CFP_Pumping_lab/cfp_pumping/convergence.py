"""Iteration evidence from the original MODFLOW/CFPv2 run, without rerunning it."""

import io
import re
import zipfile
import zlib

import pandas as pd

from cfp_pumping.diagnostics import CFP_STEP, FULL_LIMIT, PCG_STEP
from cfp_pumping.results import schedule

# The supplied CFPv2 executable actually spells the name RHAPSON.
_CFP = re.compile(r"STRESS PERIOD/TIME STEP\s+(\d+)\s+(\d+)")
_NEWTON = re.compile(r"NUMBER OF NEWTON[- ](?:RHAPSON|RAPHSON) ITERATIONS:\s*(\d+)")
# MODFLOW uses I4 formatting, so the first digit can sit directly against STEP.
_PCG = re.compile(
    r"(\d+|\*+)\s+CALLS? TO PCG ROUTINE FOR TIME STEP\s*(\d+) IN STRESS PERIOD\s*(\d+)"
)
_TOTAL = re.compile(r"(\d+)\s+TOTAL ITERATIONS")
_COUNTS = ("newton", "pcg_calls", "pcg_iterations")
_FAILURES = ("cfp_failure", "solver_failure")
_COLUMNS = ("period", "step", "time_s", "dt_s", *_COUNTS, *_FAILURES)


def _events(lines):
    """Emit only directly attributed records. Ignore console progress and trial rows."""
    pending = None
    for raw in lines:
        # Long oscillating runs can print hundreds of thousands of tube switches.
        if not pending and raw.startswith(b"TUBE "):
            continue
        line = raw.decode("ascii", errors="replace").strip().upper()
        if not line:
            continue
        if pending:
            key, field, pattern = pending
            pending = None
            if count := pattern.fullmatch(line):
                yield key, field, int(count[1])
                continue
        if "STEP" not in line:
            continue
        if m := _CFP.fullmatch(line):
            pending = (int(m[1]), int(m[2])), "newton", _NEWTON
        elif m := _PCG.fullmatch(line):
            key = int(m[3]), int(m[2])
            if m[1].isdigit():
                yield key, "pcg_calls", int(m[1])
            pending = key, "pcg_iterations", _TOTAL
        elif m := CFP_STEP.search(line):
            yield (int(m[2]), int(m[1])), "cfp_failure", True
        elif m := PCG_STEP.search(line):
            yield (int(m[2]), int(m[1])), "solver_failure", True


def _records(report):
    """Use complete logs when retained, then fall back to the diagnostic excerpts."""
    if report.archive:
        try:
            with zipfile.ZipFile(io.BytesIO(report.archive)) as archive:
                for name in ("pump.list", "pump.list.tail.txt"):
                    if (
                        name in archive.namelist()
                        and archive.getinfo(name).file_size <= FULL_LIMIT
                    ):
                        with archive.open(name) as stream:
                            if name.endswith(".tail.txt"):
                                # The cut can fall in the middle of a PCG count.
                                stream.readline()
                            # Read through EOF for the ZIP integrity check before
                            # accepting any events from this source.
                            return list(_events(io.BufferedReader(stream)))
        except (OSError, EOFError, ValueError, zipfile.BadZipFile, zlib.error):
            pass
    return list(_events(report.listing.encode().splitlines()))


def history(report):
    """Return one row per stress-period/step with recorded iteration or failure evidence.

    time_s is the scheduled end time since pumping began. Steady initialization
    has dt_s = time_s = 0. For a failed step, this is the attempted target time.
    newton is the CFP iteration count printed in the step's final results block.
    It does not sum intermediate conduit solves. pcg_calls counts calls to the
    PCG routine (outer iterations, limited by MXITER). pcg_iterations totals
    the inner iterations over all those calls, while ITER1 limits a single call.

    Absent or ambiguous counts are NaN. MUTPCG=2 normally suppresses both PCG
    counts. Failure flags identify explicit step-specific messages only. False
    never certifies convergence. The run's validated diagnostic remains authoritative.
    """
    if report is None:
        return pd.DataFrame(columns=_COLUMNS)
    try:
        period, step, dt, elapsed, _ = schedule(report.case)
    except (ValueError, TypeError):
        # A preparation failure may not have a valid schedule.
        return pd.DataFrame(columns=_COLUMNS)

    events = _records(report)
    # First-failure evidence can predate the retained tail of a large listing.
    for source in (report.evidence, report.console):
        events.extend(_events(source.encode().splitlines()))
    values = {}
    for key, field, value in events:
        row = values.setdefault(key, {})
        if field in row and row[field] != value:
            value = float("nan")
        row[field] = value

    records = []
    for ip, j, t, length in zip(period, step, elapsed, dt):
        if row := values.get((ip, j)):
            records.append(
                (
                    ip,
                    j,
                    t,
                    length,
                    *(row.get(k, float("nan")) for k in _COUNTS),
                    *(row.get(k, False) for k in _FAILURES),
                )
            )
    frame = pd.DataFrame(records, columns=_COLUMNS)
    return frame.astype({key: float for key in _COUNTS})
