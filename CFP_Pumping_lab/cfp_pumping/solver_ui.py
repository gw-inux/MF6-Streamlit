"""Advanced solver controls, validated records and session-local run diagnostics."""

from dataclasses import replace
import streamlit as st
from cfp_pumping.controls import panel
from cfp_pumping.diagnostics import Report
from cfp_pumping.solver import LIMITS, Solver, label

ss = st.session_state


def change_solver(settings):
    ss["_inputs"]["solver"] = settings
    ss["extended"] = True
    ss.pop("_solver_error", None)
    ss["_editor_rev"] = ss.get("_editor_rev", 0) + 1


def update(key):
    change_solver(replace(ss["_inputs"]["solver"], **{key: ss["setup_solver_" + key]}))


def apply_records(revision):
    try:
        opt = Solver.from_blocks(
            ss["pcg_text_" + str(revision)], ss["cfp_text_" + str(revision)]
        )
    except (ValueError, TypeError, OverflowError) as e:
        ss["_solver_error"] = str(e)[:250]
        return
    change_solver(opt)
    ss["_applied"] = True


def number(t, key):
    opt = ss["_inputs"]["solver"]
    widget = "setup_solver_" + key
    value = getattr(opt, key)
    ss[widget] = value
    lo, hi = LIMITS[key]
    # Keep eight significant digits without padding. A fixed scientific
    # mantissa can hide the exponent when the user selects the narrow width.
    fmt = "%d" if type(lo) is int else "%.8g" if hi < 1 else "%.6g"
    step = (
        1
        if type(lo) is int
        else {"hclose": 1e-9, "rclose": 1e-9, "epsilon": 1e-11}.get(key, 0.01)
    )
    st.number_input(
        label(key),
        min_value=lo,
        max_value=hi,
        step=step,
        format=fmt,
        key=widget,
        on_change=update,
        args=(key,),
        help=t("tip_" + key) + f"  [{lo:g}, {hi:g}]",
    )


def controls(t):
    """Keep the original settings active when the global toggle is off."""
    opt = ss["_inputs"]["solver"]
    default = Solver()
    if opt != default:
        st.caption(
            t("custom_solver")
            + " / "
            + ", ".join(
                f"{label(k)} = {getattr(opt, k):g}"
                for k in LIMITS
                if getattr(opt, k) != getattr(default, k)
            )
        )
    if not ss["extended"]:
        return
    with panel(t, "solver_options", "extended", True):
        st.markdown("**MODFLOW-2005 / PCG**")
        for col, group in zip(
            st.columns(4),
            [
                ("mxiter", "pcg_relax"),
                ("iter1", "damp"),
                ("hclose", "mutpcg"),
                ("rclose", "iprpcg"),
            ],
        ):
            with col:
                for key in group:
                    number(t, key)
        st.markdown("**CFPv2 / Newton–Raphson**")
        for col, key in zip(st.columns(4), ("epsilon", "niter", "cfp_relax", "p_nr")):
            with col:
                number(t, key)
        st.caption(t("solver_note"))
        st.button(
            t("solver_defaults"),
            key="solver_defaults",
            on_click=change_solver,
            args=(default,),
        )
        with panel(t, "records", "edit_records"):
            st.caption(t("edit_note"))
            revision = ss.get("_editor_rev", 0)
            pcg, cfp = opt.blocks()
            with st.form("solver_records"):
                st.text_area(
                    "pump.pcg  /  MXITER  ITER1  NPCOND  IHCOFADD   /   HCLOSE  RCLOSE  RELAX  NBPOL  IPRPCG  MUTPCG  DAMP",
                    pcg,
                    key="pcg_text_" + str(revision),
                    height=96,
                    max_chars=512,
                    help=t("edit_note"),
                )
                st.text_area(
                    "pump.cfp  /  EPSILON  NITER  RELAX  P_NR",
                    cfp,
                    key="cfp_text_" + str(revision),
                    height=125,
                    max_chars=512,
                    help=t("edit_note"),
                )
                st.form_submit_button(
                    t("apply_records"),
                    key="apply_records",
                    on_click=apply_records,
                    args=(revision,),
                )
            if ss.get("_solver_error"):
                st.error(t("rejected_records"))
                st.code(ss["_solver_error"], wrap_lines=True)
            if ss.pop("_applied", False):
                st.success(t("applied_records"))


def show_report(t, report: Report, case, uid=None):
    """The failed case is an immutable snapshot. Editing the retry cannot change it."""
    failed = bool(report.error)
    if failed and report.case != case:
        st.error(t("run_failed"))
    with panel(t, "failure" if failed else "native", "Run diagnostic", failed):
        if failed:
            if report.case != case:
                st.info(t("previous_attempt"))
            st.markdown("**" + t("diag_" + report.kind) + "**")
            if report.period is not None:
                timing = (
                    f" / t = {report.time_s} s" if report.time_s is not None else ""
                )
                st.markdown(
                    f"{t('stress_period')} **{report.period}** / {t('diagnostic_step')} **{report.step}**{timing}"
                )
            if report.evidence:
                st.code(report.evidence, language=None, wrap_lines=True)
            if report.kind in ("cfp", "oscillation", "coupled") and any(
                line.strip().upper().startswith("NORMAL TERMINATION")
                for line in report.console.splitlines()
            ):
                st.caption(t("continued_after_failure"))
            if report.error.partition(" / ")[-1] not in report.evidence.splitlines():
                st.code(report.error, language=None, wrap_lines=True)
            if report.kind == "oscillation" and case.solver.cfp_relax > 0.80:
                st.button(
                    t("set_relax"),
                    key="try_relax",
                    on_click=change_solver,
                    args=(replace(case.solver, cfp_relax=0.8),),
                )
        a = report.case
        opt = a.solver
        st.caption(
            f"Q = {a.q_m3s:g} m³/s  /  CADS = {a.cads:g} m  /  Δt ÷ {a.refinement}  /  "
            f"MXITER = {opt.mxiter}  /  ITER1 = {opt.iter1}  /  HCLOSE = {opt.hclose:g}  /  "
            f"RCLOSE = {opt.rclose:g}  /  EPSILON = {opt.epsilon:g}  /  "
            f"NITER = {opt.niter}  /  CFP RELAX = {opt.cfp_relax:g}"
        )
        if report.archive:
            st.download_button(
                t("failure_files" if failed else "log_files") + " / ZIP",
                report.archive,
                "CFP_failed_run.zip" if failed else f"CFP_logs_{uid}.zip",
                "application/zip",
                key="failed_zip" if failed else f"logs_{uid}",
                on_click="ignore",
            )
        if report.clipped:
            st.warning(t("log_limit"))
        listing = report.listing.splitlines()
        console = report.console.splitlines()
        longer = False
        if len(listing) > 13 or len(console) > 7:
            longer = st.toggle(
                t("long_logs"),
                key="long_failure" if failed else f"long_logs_{uid}",
                help=t("tail") + " / pump.list 13 → 120 / console.txt 7 → 55",
            )
        st.markdown("**pump.list** / " + t("tail"))
        if report.listing:
            st.code(
                report.listing if longer else "\n".join(listing[-13:]),
                language=None,
                height=375 if longer else "content",
            )
        else:
            st.info(t("no_listing"))
        if report.console:
            st.markdown("**console.txt** / " + t("tail"))
            st.code(
                report.console if longer else "\n".join(console[-7:]),
                language=None,
                height=235 if longer else "content",
            )
        if failed:
            st.button(t("dismiss"), key="dismiss_failure", on_click=dismiss)


def dismiss():
    ss.pop("_last_failure", None)
