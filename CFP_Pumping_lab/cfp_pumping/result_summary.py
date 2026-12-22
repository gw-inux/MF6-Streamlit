"""One row per run, with each result measured at its own shutoff and receivers."""

from html import escape

from cfp_pumping.figures import OBS_COLORS, duration
from cfp_pumping.results import HEAD_LABELS


def name(d):
    return f"{d['id']} / {d['name']}"


def _metres(value):
    # Retain the sign, including values below the meaningful resolution of a run.
    if value == 0:
        return "0"
    return f"{value:.3e}" if abs(value) < 1e-4 else f"{value:.6g}"


def _header(t, results, storage):
    def heading(key, detail=None):
        sub = f"<small>{escape(t(detail))}</small>" if detail else ""
        span = ' rowspan="2"' if results else ""
        return f'<th scope="col"{span}>{escape(t(key))}{sub}</th>'

    heads = [
        heading("Run"),
        heading("status", "solver_time"),
        heading("Pumping"),
        heading("Recovery"),
        heading("Time steps"),
        heading("Derivative analysis"),
    ]
    receivers = ""
    if results:
        heads.append(
            f'<th class="stations-head" colspan="3" scope="colgroup">{escape(t("drawdown_stop"))} [m]</th>'
        )
        stations = "".join(
            f'<th scope="col" style="color:{color}"><b dir="ltr">{marker} {code}</b> {escape(t(loc))}</th>'
            for marker, code, color, loc in zip("◆●■", "PCM", OBS_COLORS, HEAD_LABELS)
        )
        receivers = f"<tr>{stations}</tr>"
        heads.append(heading("Extracted volume"))
        if storage:
            heads.append(
                f'<th scope="col" rowspan="2">CADS<small>{escape(t("cads_out"))} [m³]</small></th>'
            )
    return "<thead><tr>" + "".join(heads) + "</tr>" + receivers + "</thead>"


def _duration(seconds, step):
    return (
        f"{duration(seconds)}<small>Δt₁ = {step:g} s</small>"
        if step
        else duration(seconds)
    )


def _row(
    t, label, c, r=None, obs=None, *, uid=None, role=None, results=False, storage=False
):
    if r is None:
        symbol, state, icon = "×", "rejected", "fail"
        secs, count, first, post = "—", "—", None, None
    else:
        symbol, state, icon = (
            ("!", "review_warning", "check")
            if r.warnings()
            else ("✓", "validated", "pass")
        )
        secs = f"{r.seconds:.3g} s"
        first, post = r.dt[1], r.dt[r.stop + 1]
        steps = r.dt[1:]
        interval = (
            f"{min(steps):g}–{max(steps):g}"
            if min(steps) != max(steps)
            else f"{first:g}"
        )
        count = f"{len(steps)}<small>Δt = {interval} s</small>"

    tag = f"<small>{escape(t(role))}</small>" if role else ""
    cells = [
        f'<th scope="row"><bdi>{escape(label)}</bdi>{tag}</th>',
        f'<td class="status-{icon}"><span dir="ltr"><strong>{symbol}</strong> {secs}</span><small>{escape(t(state))}</small></td>',
        f'<td dir="ltr">{_duration(c.pump_min * 60, first)}</td>',
        f'<td dir="ltr">{_duration(c.recovery_min * 60, post)}</td>',
        f'<td dir="ltr">{count}</td>',
        "<td>"
        + escape(t("analysis_on" if c.early_steps else "analysis_off"))
        + "</td>",
    ]
    if r is not None:
        h = r.heads(obs)
        for color, val in zip(OBS_COLORS, h[0] - h[r.stop]):
            cells.append(
                f'<td dir="ltr" style="color:{color}"><strong>{_metres(val)}</strong></td>'
            )
        cells.append(f'<td dir="ltr">{r.audit()["reported_m3"]:.6g} m³</td>')
        if storage:
            cells.append(f'<td dir="ltr">{r.volumes(r.stop).CADS:.6g}</td>')
    elif results:
        cells.extend(["<td>—</td>"] * (4 + int(storage)))
    row = '<tr class="failed_run">'
    if uid is not None:
        row = f'<tr class="{role or "other_run"}" data-run-id="{int(uid)}">'
    return row + "".join(cells) + "</tr>"


def summary_html(t, entries=(), failure=None, *, active_id=None, previous_id=None):
    """Show all provided (saved run, observation) pairs in display order.

    A failed attempt has a separate row and no invented drawdown or volume.
    Mark the two plotted runs by ID so duplicate names remain unambiguous.
    """
    entries = list(entries)
    results = bool(entries)
    storage = any(d["run"].case.cads for d, _ in entries)
    rows = []
    if failure:
        label, case = failure
        rows.append(_row(t, label, case, results=results, storage=storage))
    for d, obs in entries:
        role = None
        if d["id"] == active_id:
            role = "current_run"
        elif d["id"] == previous_id:
            role = "previous_run"
        r = d["run"]
        rows.append(
            _row(t, name(d), r.case, r, obs, uid=d["id"], role=role, storage=storage)
        )

    return (
        f'<div class="run-summary" dir="auto" tabindex="0" role="region" aria-label="{escape(t("Results"))}">'
        f"<table>{_header(t, results, storage)}<tbody>{''.join(rows)}</tbody></table></div>"
    )
