"""Convergence information from each simulation's retained native listing."""

from html import escape

import numpy as np
import streamlit as st
from matplotlib.ticker import MaxNLocator

from cfp_pumping import downloads
from cfp_pumping import figures as g
from cfp_pumping.convergence import history
from cfp_pumping.controls import panel
from cfp_pumping.result_summary import name as run_name


COUNTS = (
    ("newton", "iter_cfp", g.TEAL),
    ("pcg_calls", "iter_outer", g.BLUE),
    ("pcg_iterations", "iter_inner", g.PURPLE),
)


def stats(frame):
    """Use only reported transient counts, never infer missing values or initial work."""
    rows = frame[frame.time_s > 0]
    for field, key, _ in COUNTS:
        samples = rows[field].dropna()
        if len(samples):
            first = rows.loc[samples.idxmax(), "time_s"]
            yield key, len(samples), float(samples.mean()), int(samples.max()), first


def _summary(t, samples):
    header = ("Run", "iter_summary", "iter_steps", "iter_mean", "iter_max", "iter_peak")
    heads = "".join(f'<th scope="col">{escape(t(s))}</th>' for s in header)
    lines = []
    for row, frame in samples:
        for label, count, mean, maximum, first in stats(frame):
            lines.append(
                f'<tr><th scope="row">{row["id"]}</th><td>{escape(t(label))}</td>'
                f"<td>{count}</td><td>{mean:.2f}</td><td>{maximum}</td>"
                f'<td dir="ltr">{g.duration(first)}</td></tr>'
            )
    if lines:
        st.markdown(
            '<div class="iteration-stats"><table><thead><tr>'
            + heads
            + "</tr></thead><tbody>"
            + "".join(lines)
            + "</tbody></table></div>",
            unsafe_allow_html=True,
        )


def iteration_figure(samples, units="h", log=False):
    """One panel per reported measure, with a gap for each missing sample."""
    plotted = []
    for row, frame in samples:
        r = row["run"]
        # The temporal grid belongs to this run. Exclude steady initialization.
        plotted.append((r, frame.set_index("time_s").reindex(r.t[1:])))
    fields = [
        item for item in COUNTS if any(f[item[0]].notna().any() for _, f in plotted)
    ]
    if not fields:
        return None
    scale = g.TIME[units]
    fig = g.canvas(10, 0.9 + 1.94 * len(fields))
    axes = fig.subplots(len(fields), 1, sharex=True, squeeze=False)[:, 0]
    current = plotted[0][0]
    lo = min(r.t[1] for r, _ in plotted) / scale if log else 0
    hi = max(r.t[-1] for r, _ in plotted) / scale
    shutoff = current.t[current.stop] / scale
    for ax, (field, label, color) in zip(axes, fields):
        g.axis(ax, label)
        ax.axvspan(lo, shutoff, color="#f7e9dd", alpha=0.66, zorder=-2, lw=0)
        ax.axvline(shutoff, color=g.COPPER, ls="--", lw=1)
        if log:
            ax.set_xscale("log")
        for idx, (r, f) in enumerate(plotted):
            values = f[field].to_numpy(dtype=float)
            if np.isfinite(values).any():
                ax.plot(
                    r.t[1:] / scale,
                    values,
                    drawstyle="steps-pre",
                    color=color,
                    alpha=0.6 if idx else 1.0,
                    ls="--" if idx else "-",
                    lw=1.5,
                    marker="o" if not idx else None,
                    ms=2.7,
                    zorder=3 + idx,
                )
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
        ax.set_ylim(bottom=0, top=max(1, ax.get_ylim()[1] * 1.08))
        ax.set_xlim(lo, hi)
    axes[-1].set_xlabel(f"Elapsed time [{units}]")
    if len(samples) == 2:
        g.comparison_key(fig)
    return fig


def _records(t, frame, key):
    if frame.empty:
        st.info(t("iter_missing"))
        return
    columns = {
        "period": t("stress_period"),
        "step": t("diagnostic_step"),
        "time_s": t("Elapsed time") + " [s]",
        "dt_s": "Δt [s]",
        **{k: t(name) for k, name, _ in COUNTS},
    }
    view = frame[list(columns)].astype("Int64").rename(columns=columns)
    flags = frame.cfp_failure | frame.solver_failure
    if flags.any():
        view[t("status")] = np.where(flags, t("rejected"), "")
    st.dataframe(
        view, hide_index=True, width="stretch", height=min(350, 39 + 35 * len(view))
    )
    st.download_button(
        "CSV",
        frame.to_csv(index=False, float_format="%.0f"),
        file_name=f"CFP_iterations_{key}.csv",
        mime="text/csv",
        key=f"iteration_csv_{key}",
        on_click="ignore",
    )


def _notice(t, frame, report, expected=None, uid=None):
    prefix = f"{t('Run')} {uid} / " if uid is not None else ""
    if frame.empty:
        st.info(prefix + t("iter_missing"))
        return
    if report.case.solver.mutpcg == 2:
        st.caption(prefix + t("pcg_suppressed"))
    fields = ["newton"]
    if report.case.solver.mutpcg != 2:
        fields.extend(["pcg_calls", "pcg_iterations"])
    if (
        (expected is not None and len(frame) != expected)
        or frame[fields].isna().any().any()
        or report.clipped
    ):
        st.caption(prefix + t("iter_limited"))


def failed_records(t, report):
    """Keep the original failed listing visible before any optional step inspection."""
    if report.listing or report.evidence:
        with panel(t, "failed_iterations", "iter_detail"):
            st.caption(t("iter_failure"))
            frame = history(report)
            if not frame.empty:
                _notice(t, frame, report)
                st.caption(t("iter_note"))
                _records(t, frame, "failed")
            else:
                st.caption(t("iter_missing"))


def display(t, entries, time_controls):
    # The counts travel with a saved run and disappear when its row is evicted.
    samples = []
    for row, _ in entries:
        run = row["run"]
        if "iterations" not in row:
            row["iterations"] = history(run.report)
        samples.append((row, row["iterations"]))
    with panel(t, "iterations", "iter_summary", True):
        st.caption(t("iter_note"))
        for row, frame in samples:
            r = row["run"]
            _notice(t, frame, r.report, len(r.t), row["id"])
        _summary(t, samples)
        st.caption(t("iter_steady"))
        units, log = time_controls("solver", entries[0][0]["run"])
    fig = iteration_figure(samples, units, log)
    if fig is not None:
        downloads.chart(fig, t, "iterations")
        st.caption(t("shading"))
    with panel(t, "iteration_log", "iter_detail"):
        for row, frame in samples:
            st.text(run_name(row))
            _records(t, frame, row["id"])
    with panel(t, "solver_snapshot", "solver_snapshot"):
        for row, _ in samples:
            opt = row["run"].case.solver
            st.text(run_name(row))
            st.markdown(
                f"**MODFLOW-2005 / PCG**　 MXITER = {opt.mxiter}　 ITER1 = {opt.iter1}　 "
                f"HCLOSE = {opt.hclose:g} m　 RCLOSE = {opt.rclose:g} m³/s"
            )
            st.caption(
                f"RELAX = {opt.pcg_relax:g}　 DAMP = {opt.damp:g}　 MUTPCG = {opt.mutpcg}　 IPRPCG = {opt.iprpcg}"
            )
            st.markdown(
                f"**CFPv2 / Newton–Raphson**　 NITER = {opt.niter}　 EPSILON = {opt.epsilon:g} m　 "
                f"RELAX = {opt.cfp_relax:g}　 P_NR = {opt.p_nr}"
            )
