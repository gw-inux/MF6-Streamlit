"""Preserve listing evidence before a transient solver directory disappears."""

from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

from cfp_pumping.model import VERSION, Case, periods

# Bound the per-session log footprint, particularly with Newton tracing on.
# A real failed case can print hundreds of thousands of repeated switch lines.
FULL_LIMIT = 128 * 1024**2
TAIL_LIMIT = 1024**2
COMPRESSED_LIMIT = 16 * 1024**2
INPUTS = ("nam", "dis", "bas", "lpf", "pcg", "oc", "rch", "cfp", "coc", "crch")
FAILURE = re.compile(
    r"NO CONVERGENCE IN CONDUIT|!!\s*NO CONVERGENCE|FAILED TO CONVERGE|"
    r"CONVERGENCE FAILURE|ERROR IN CRCH|WRONG NODE IN CRCH|"
    r"FAIL(?:ED|URE) TO MEET SOLVER",
    re.IGNORECASE,
)
CFP_STEP = re.compile(
    r"NO CONVERGENCE IN CONDUIT IN STEP\s+(\d+)\s*,\s*PERIOD\s+(\d+)", re.IGNORECASE
)
PCG_STEP = re.compile(
    r"(?:FAILED|FAILURE) TO MEET SOLVER.*?TIME STEP\s*(\d+) OF STRESS PERIOD\s*(\d+)",
    re.IGNORECASE,
)
CONSOLE_STEP = re.compile(r"STRESS PERIOD:\s*(\d+)\s+TIME STEP:\s*(\d+)", re.IGNORECASE)
DRY = re.compile(r"(\d+)\s*DRY!")
SWITCH = re.compile(r"TUBE\s+(\d+)\s+SWITCH\s+(LAM|TURB)\s*->\s*(TURB|LAM)")


def read_tail(path, size=TAIL_LIMIT):
    try:
        with path.open("rb") as f:
            length = f.seek(0, 2)
            f.seek(max(0, length - size))
            data = f.read()
        return data, length
    except OSError:
        return b"", 0


def text_tail(data, lines):
    return "\n".join(data.decode("utf-8", errors="replace").splitlines()[-lines:])[
        -60000:
    ].strip()


def input_files(work):
    return {
        f"pump.{ext}": (work / f"pump.{ext}").read_bytes()
        for ext in INPUTS
        if (work / f"pump.{ext}").is_file()
    }


def input_archive(case, inputs):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "settings.json",
            json.dumps({"version": VERSION, "case": asdict(case)}, indent=2),
        )
        for name, data in inputs.items():
            z.writestr("model/" + name, data)
    return buf.getvalue()


@dataclass
class Report:
    case: Case
    stage: str
    error: str = ""
    kind: str = ""
    period: int | None = None
    step: int | None = None
    time_s: int | None = None
    evidence: str = ""
    listing: str = ""
    console: str = ""
    clipped: bool = False
    archive: bytes = b""


class RunFailed(RuntimeError):
    def __init__(self, report):
        self.report = report
        super().__init__(report.error + "\n" + report.evidence)


def _classify(report, listing, console):
    # A CFP non-convergence warning can be followed by "NORMAL TERMINATION".
    # Prefer the first reported failure over the last progress marker.
    iteration = CFP_STEP.search(listing)
    coupled = PCG_STEP.search(listing)
    dry = DRY.search(listing)
    lines = []
    step = min(
        (m for m in (iteration, coupled) if m), key=lambda m: m.start(), default=None
    )
    if step:
        report.step, report.period = map(int, step.groups())
    elif report.stage == "launch":
        # A validation problem can refer to an earlier output. The last console
        # marker is useful only when the executable itself stopped mid-run.
        progress = CONSOLE_STEP.findall(console)
        if progress:
            report.period, report.step = map(int, progress[-1])
    if report.period and report.step:
        ps = periods(report.case)
        k = report.period - 1
        if 0 <= k < len(ps) and 1 <= report.step <= ps[k].steps:
            report.time_s = (
                0
                if k == 0
                else sum(p.seconds for p in ps[1:k])
                + report.step * (ps[k].seconds // ps[k].steps)
            )
    if report.stage == "launch" and re.search(
        r"exceeded\s+\S+\s+seconds|timed out", report.error, re.IGNORECASE
    ):
        report.kind = "timeout"
    elif dry or "full-pipe" in report.error or "went dry" in report.error:
        report.kind = "dry"
    elif (iteration and step is iteration) or (
        not step and "NO CONVERGENCE" in listing
    ):
        report.kind = "cfp"
        # A later time step may have entirely different iteration behaviour.
        end = iteration.start() if iteration else listing.find("NO CONVERGENCE")
        context = listing[max(0, end - 12000) : end].rsplit(
            "STRESS PERIOD/TIME STEP", 1
        )[-1]
        if "OSCILLATIONS" in context:
            report.kind = "oscillation"
            lines.extend(
                row.strip()[:190]
                for row in [
                    line
                    for line in context.splitlines()
                    if SWITCH.search(line) or "OSCILLATIONS" in line
                ][-5:]
            )
    elif coupled or "MEET SOLVER" in listing or "MEET SOLVER" in console:
        report.kind = "coupled"
    else:
        report.kind = report.stage
    if dry:
        lines.append(listing[dry.start() :].partition("\n")[0][:140])
    for match in (iteration, coupled, FAILURE.search(listing)):
        if match:
            a = listing.rfind("\n", 0, match.start()) + 1
            lines.append(listing[a:].partition("\n")[0].strip()[:220])
    report.evidence = "\n".join(dict.fromkeys(lines))


def _zip(work, report, logs, tails_only):
    buf = io.BytesIO()
    with zipfile.ZipFile(
        buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3
    ) as z:
        if report.error:
            for name, data in input_files(work).items():
                z.writestr("model/" + name, data)
        for path, tail, length in logs:
            if not length:
                continue
            if tails_only or length > FULL_LIMIT:
                report.clipped = True
                z.writestr(path.name + ".tail.txt", tail)
            else:
                z.write(path, path.name)
        details = {
            k: v
            for k, v in vars(report).items()
            if k not in ("case", "archive", "listing", "console")
        }
        details.update(
            version=VERSION,
            case=asdict(report.case),
            log_bytes={path.name: length for path, tail, length in logs},
        )
        z.writestr("diagnostic.json", json.dumps(details, indent=2))
    return buf.getvalue()


def capture(work, case, stage, error=None):
    """Read the real files and retain useful evidence even if ZIP creation fails."""
    message = (
        ""
        if error is None
        else f"{type(error).__name__} / {str(error).strip() or stage}"
    )
    report = Report(case, stage, message)
    if work is None:
        report.kind = stage
        return report
    logs = [
        (Path(work) / name, *read_tail(Path(work) / name))
        for name in ("pump.list", "console.txt")
    ]
    data = logs[0][1]
    report.listing = text_tail(data, 120)
    report.console = text_tail(logs[1][1], 55)
    if error is not None:
        listing = data.decode("utf-8", errors="replace")
        # A run can finish printing long after its first failed CFP step.
        # Locate the first failure if the tail starts later.
        if logs[0][2] > TAIL_LIMIT:
            try:
                with logs[0][0].open("rb") as f:
                    previous = b""
                    while chunk := f.read(256 * 1024):
                        region = previous + chunk
                        # The common large log is a long sequence of tube switches.
                        # Skip decoding those chunks when no failure marker is present.
                        upper = region.upper()
                        if not any(
                            token in upper
                            for token in (b"CONVERG", b"CRCH", b"MEET SOLVER")
                        ):
                            previous = region[-12000:]
                            continue
                        match = FAILURE.search(region.decode("latin-1"))
                        if match:
                            listing = region[max(0, match.start() - 12000) :].decode(
                                "latin-1"
                            ) + f.read(32768).decode("latin-1")
                            break
                        previous = region[-12000:]
            except OSError:
                pass
        try:
            _classify(report, listing, report.console)
        except (ValueError, TypeError, IndexError):
            report.kind = stage
    try:
        report.archive = _zip(work, report, logs, False)
        if len(report.archive) > COMPRESSED_LIMIT:
            report.archive = _zip(work, report, logs, True)
    except (OSError, ValueError, zipfile.BadZipFile):
        report.clipped = True
    return report


def add_logs(target, report):
    if report and report.archive:
        with zipfile.ZipFile(io.BytesIO(report.archive)) as src:
            for name in src.namelist():
                with src.open(name) as a, target.open("diagnostics/" + name, "w") as b:
                    shutil.copyfileobj(a, b)
