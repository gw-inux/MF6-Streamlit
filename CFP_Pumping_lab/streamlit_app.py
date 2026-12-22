"""CFP Pumping Lab. Run with python -m streamlit run CFP_Pumping_lab/streamlit_app.py."""

import sys
from base64 import b64encode
from dataclasses import asdict, replace
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from cfp_pumping import downloads
from cfp_pumping import flow_plots as fp
from cfp_pumping.result_summary import name as run_name, summary_html
from cfp_pumping import figures as g
from cfp_pumping import run_history
from cfp_pumping import solver_ui
from cfp_pumping import solver_view
from cfp_pumping.solver import label as solver_label
from cfp_pumping.diagnostics import RunFailed, capture
from cfp_pumping.animation import Sequence, sample_steps
from cfp_pumping.content import (
    ASSETS,
    Catalog,
    available_languages,
    image_bytes,
    uses_english_figures,
)
from cfp_pumping.controls import (
    WIDTH_NAMES,
    WIDTHS,
    extent_label,
    inputs,
    model_label,
    navigation,
    panel,
    ui,
)
from cfp_pumping.derivatives import METHODS
from cfp_pumping.derivatives import table as derivative_table
from cfp_pumping.model import VERSION, Case, executable, periods
from cfp_pumping.results import HEAD_LABELS, export_run, simulate, time_frame

st.set_page_config(
    page_title="Pumping from a discrete element", page_icon="💧", layout="centered"
)
ss = st.session_state
ss.setdefault("runs", [])
ss.setdefault("counter", 0)
ss.setdefault("active_id", None)
ss.setdefault("_views", {})


def delete_run(uid):
    run_history.remove(ss, uid)


def clear_runs():
    run_history.clear(ss)


def header():
    languages = available_languages()
    with st.container(key="language_header"):
        a, b = st.columns(2, vertical_alignment="center")
        lang = a.selectbox(
            "Language / Sprache",
            list(languages),
            format_func=languages.get,
            key="language",
            help="Interface, help and figures / Oberfläche, Hilfe und Abbildungen",
        )
        t = Catalog(lang)
        with b:
            width = ui(
                t,
                "select_slider",
                "Page width",
                "page_width",
                3,
                options=list(WIDTHS),
                format_func=lambda i: t(WIDTH_NAMES[i - 1]),
            )
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    css += ".stApp {--lab-max-width:" + WIDTHS[width] + ";}"
    flags = b64encode(
        (ASSETS / "fonts" / "TwemojiCountryFlags.woff2").read_bytes()
    ).decode("ascii")
    css = css.replace("__FLAG_FONT__", flags)
    if lang in ("ar", "fa"):
        css += ".stMain [data-testid=stMarkdownContainer],.stMain [data-testid=stWidgetLabel]{direction:rtl;text-align:right;} .stMain .katex,.stMain [data-testid=stDataFrame]{direction:ltr;}"
    if lang == "fa":
        # Keep Persian prose RTL without reversing formulas, controls or native records.
        css += """
        .stMain [data-testid=stCaptionContainer],
        .stMain .st-key-run_label_panel input {direction:rtl;text-align:right;}
        .stMain .katex, .stMain :is(pre,code,textarea,input[type=number]),
        .stMain [data-testid=stSlider] [data-testid=stMarkdownContainer],
        .stMain [data-testid=stCaptionContainer] p:has(.katex),
        .stMain .st-key-language [data-testid=stWidgetLabel],
        .stMain .st-key-solver_options_panel [data-testid=stNumberInput] p {
            direction:ltr;unicode-bidi:isolate;
        }
        .stMain [data-testid=stSlider] [data-testid=stWidgetLabel] p {direction:rtl;}
        .stMain [data-testid=stExpander] summary {direction:rtl;}
        .stMain [data-testid=stWidgetLabel] {column-gap:.25rem;}
        [data-testid=stTooltipContent] p {unicode-bidi:plaintext;text-align:start;}
        """
    st.markdown("<style>" + css + "</style>", unsafe_allow_html=True)
    st.title(t("title"))
    if uses_english_figures(lang):
        st.info(t("figure_language_note"))
    lead, _, caption = t.document("intro").partition("<!-- concept -->")
    st.markdown(lead.strip())
    downloads.display(schematic(t.lang, t.entries), caption=caption.strip(), limit=680)
    with panel(t, "intro", "Concept, assumptions and equations"):
        downloads.display(
            schematic(t.lang, t.entries, technical=True),
            caption=t("technical_caption"),
        )
        st.markdown(t.document("theory"))
    return t


@st.cache_data(show_spinner=False, max_entries=24)
def schematic(lang, labels, technical=False):
    return image_bytes(g.concept() if technical else g.catchment(), Catalog(lang))


@st.cache_data(show_spinner=False, max_entries=14)
def preview_images(reach, o, grid, lang, labels):
    return image_bytes(g.setup(reach, o, grid), Catalog(lang))


def chart(fig, key):
    downloads.chart(fig, t, key)


def setup():
    st.subheader("1  " + t("Model & run"), divider="orange")
    cfg, o = inputs(t)
    valid = True
    try:
        ps = periods(cfg)
        o.locate(cfg)
    except ValueError as exc:
        valid = False
        msg = (
            "duration_error"
            if not cfg.pump_min or not cfg.recovery_min
            else "threshold_error"
            if cfg.reynolds_low >= cfg.reynolds_high
            else "input_error"
        )
        st.error(t(msg))
        if msg == "input_error":
            st.code(str(exc))
    with panel(t, "preview", "Model preview", True):
        reach = Case(
            connection=cfg.connection,
            pump_x=cfg.pump_x,
            left_m=cfg.left_m,
            right_m=cfg.right_m,
            left_indirect=cfg.left_indirect,
            right_indirect=cfg.right_indirect,
            extent=cfg.extent,
        )
        grid = ss["_inputs"]["grid"]
        with st.container(key="model_preview_frame"):
            downloads.display(
                preview_images(reach, o, grid, t.lang, t.entries),
                caption=t("preview_caption"),
            )
    try:
        exe = executable()
        if valid:
            volume = t.ltr(
                f"**{cfg.q_m3s:.9g} m³/s** × **{g.duration(cfg.pump_min * 60)}** = **{cfg.volume:.5g} m³**"
            )
            st.markdown(
                f"{volume}　 /　 {t('Recovery')} **{t.ltr(g.duration(cfg.recovery_min * 60))}**"
            )
            st.caption(
                f"{exe.name}　 /　 {t('Pump')} P → {t('Node')} {cfg.well}　 /　 {len(cfg.cols) - 1} {t('Tubes')}　 /　 {t('Time steps')} {sum(p.steps for p in ps) - 1}"
            )
    except (OSError, RuntimeError) as e:
        valid = False
        st.error(t("missing_engine"))
        st.code(str(e))
    # A click requests one simulation. Consume it before drawing the controls
    # so the label, run number and diagnostic describe the same attempt.
    if ss.pop("_run_requested", False) and valid:
        calculate(cfg, o)

    with st.container(key="run_label_panel"):
        label = st.text_input(
            t("Optional run label"),
            max_chars=32,
            placeholder=f"{t('Run')} {ss.counter + 1}",
            key=f"name_next_{ss.counter}",
            help=t.hint("run_label"),
        )
    if label.strip():
        st.markdown(
            "<style>.st-key-run_label_panel{--label-background:#EEF9F0;--label-border:#79B88C;}</style>",
            unsafe_allow_html=True,
        )
    if len(ss.runs) >= run_history.MAX_RUNS:
        st.caption(t("rolling"))
    active = next((d for d in ss.runs if d["id"] == ss.active_id), None)
    failure = ss.get("_last_failure")
    matches = (
        failure.case == cfg if failure else bool(active and active["run"].case == cfg)
    )
    with st.columns([1, 1.55, 1])[1], st.container(key="main_run"):
        st.button(
            t("rerun_model" if matches else "Run model"),
            key="run",
            type="secondary" if matches else "primary",
            width="stretch",
            disabled=not valid,
            help=t.hint("run"),
            on_click=request_calculation,
        )
    with st.container(key="run_feedback"):
        if failure and matches:
            st.error(t("run_error"))
        elif matches:
            uid = active["id"]
            if active["run"].warnings():
                st.warning(t("run_caution", n=uid))
            else:
                st.success(t("run_ok", n=uid))
        elif failure or active:
            st.info(t("changed"))
    return cfg, o, active, failure


def request_calculation():
    ss["_run_requested"] = True


def calculate(cfg, o):
    label = (
        ss.get(f"name_next_{ss.counter}", "").strip() or f"{t('Run')} {ss.counter + 1}"
    )
    ss.active_id = None
    try:
        with st.spinner(t("running"), show_time=True):
            result = simulate(cfg)
    except RunFailed as exc:
        ss["_last_failure"] = exc.report
    except Exception as exc:
        ss["_last_failure"] = capture(None, cfg, "prepare", exc)
    else:
        run_history.save(ss, result, o, label, g.RUN_COLORS)
        ss.pop("_last_failure", None)
        ss.pop("_failed_name", None)
        ss.result_section = "observations"
        return
    ss["_failed_name"] = label


def time_unit(key, r):
    return ui(
        t,
        "radio",
        "Time unit",
        "units_" + key,
        "min" if r.t[-1] <= 7200 else "d" if r.t[-1] > 604800 else "h",
        "units",
        options=list(g.TIME),
        horizontal=True,
        format_func=str,
    )


def time_controls(key, r):
    a, b = st.columns([1.3, 1], vertical_alignment="center")
    with a:
        units = time_unit(key, r)
    with b:
        log = ui(t, "toggle", "Logarithmic time", "log_" + key, False, "log")
    return units, log


def set_time(picker, index):
    # A preset moves the same slider. The next manual choice remains authoritative.
    ss["_views"][picker] = index


def instant(r, key, *, show_time=True):
    picker = f"pick_{key}_{ss.active_id}"
    cols = st.columns([1.4, 1, 1, 1.3], vertical_alignment="center", gap="small")
    cols[0].markdown("**" + t("Output time") + "**")
    for col, (label, idx) in zip(
        cols[1:],
        [("start_time", 0), ("Shutoff", r.stop), ("Final recovery", len(r.t) - 1)],
    ):
        col.button(
            t(label),
            key=f"{key}_{label.split()[0].lower()}",
            on_click=set_time,
            args=(picker, idx),
            help=t.hint("start_time"),
            width="stretch",
        )
    i = ui(
        t,
        "select_slider",
        "Time from start",
        picker,
        r.stop,
        "pick",
        options=list(range(len(r.t))),
        format_func=lambda j: g.duration(r.t[j]),
    )
    if show_time:
        st.caption(output_time(r, i))
    return i


def reference_frame(r, i, previous):
    if previous is None:
        return None
    ref, obs = previous
    idx = fp.aligned_index(r, i, ref)
    if idx is None:
        st.info(t("time_out"))
        return None
    if r.t[i] != ref.t[idx]:
        st.caption(t("time_match") + " / " + t.ltr(g.duration(ref.t[idx])))
    return ref, obs, idx


def output_time(r, i):
    name = "start_time" if not i else "Pumping" if i <= r.stop else "Recovery"
    time = t.ltr(f"$t$ = {g.duration(r.t[i])}")
    return f"{t(name)} / {time} / {t('Time steps')} {i}/{len(r.t) - 1}"


def derivative_settings():
    method = ui(
        t,
        "radio",
        "Derivative method",
        "derivative_method",
        "Midpoint",
        options=METHODS,
        horizontal=True,
    )
    spacing = 0.2
    if method == "Bourdet":
        spacing = ui(
            t,
            "select_slider",
            "Log spacing",
            "derivative_spacing",
            0.2,
            options=[0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0],
            format_func=lambda x: f"{x:g}",
        )
    st.caption(r"$d=D_s=\mathrm{d}s/\mathrm{d}\ln t$ [m] / " + t("derivative_note"))
    if method == "Midpoint":
        st.latex(
            r"t_* = (t_i+t_{i+1})/2,\qquad D_s(t_*)=t_*\frac{s_{i+1}-s_i}{t_{i+1}-t_i}"
        )
    else:
        st.latex(
            r"D_s(t_i)=\frac{m_-\,\Delta\ln t_+ +m_+\,\Delta\ln t_-}{\Delta\ln t_-+\Delta\ln t_+}"
        )
        st.latex(
            r"m_- = \frac{s_i-s_\ell}{\ln(t_i/t_\ell)},\quad m_+=\frac{s_r-s_i}{\ln(t_r/t_i)},\quad \ell<i<r"
        )
        st.caption(t.hint("derivative_spacing"))
    return method, spacing


def station_name(location):
    return ["P / " + t("Pump"), "C / " + t("Conduit"), "M / " + t("Matrix")][
        HEAD_LABELS.index(location)
    ]


def derivative_panel(r, o, selected, previous):
    """Keep the diagnostic and its time controls separate from the main response."""
    with panel(t, "derivative", "Drawdown and derivative"):
        win = ui(
            t,
            "radio",
            "Time interval",
            "derivative_window",
            "Pumping",
            "window",
            options=["Full test", "Pumping", "Recovery"],
            horizontal=True,
        )
        diagnostic = win == "Pumping" and ui(
            t, "toggle", "Log-log diagnostic", "diagnostic", True
        )
        if diagnostic:
            units = ui(
                t,
                "radio",
                "Time unit",
                "units_diagnostic",
                "s",
                "units",
                options=list(g.TIME),
                horizontal=True,
                format_func=str,
            )
            log = True
        else:
            units, log = time_controls("derivative", r)
        method, spacing = derivative_settings()
        if previous is not None and not previous[0].case.early_steps:
            st.caption(t("derivative_missing"))
            previous = None
        chart(
            g.response(
                r,
                o,
                units,
                "Drawdown",
                log,
                selected,
                win,
                method,
                spacing,
                diagnostic,
                previous=previous,
            ),
            "derivative",
        )
        data = derivative_table(r, o, method, spacing, win, selected)
        with st.container(horizontal=True, horizontal_alignment="center"):
            st.download_button(
                t("Derivative") + " / CSV",
                data.to_csv(index=False, float_format="%.12g"),
                "CFP_derivative.csv",
                "text/csv",
                key="derivative_export",
                on_click="ignore",
            )
        if win == "Full test":
            st.caption(t("shading"))
        elif win == "Recovery":
            st.caption(t.hint("window"))
        if diagnostic:
            # Use actual sample and estimate times, including subdivided steps.
            times = t(
                "diagnostic_times",
                sample=f"{r.t[1]:g}",
                estimate=f"{data['phase_time_s'].iat[0]:g}",
            )
            st.caption(times + " " + t.hint("diagnostic"))
        else:
            st.caption(t("down"))


def response_panel(r, o, previous):
    with panel(t, "result_settings", "Response curves", True):
        a, b = st.columns([1.1, 2.4], vertical_alignment="center")
        with a:
            mode = ui(
                t,
                "radio",
                "Quantity",
                "quantity",
                "Drawdown",
                options=["Drawdown", "Head"],
                horizontal=True,
            )
        with b:
            st.markdown("**" + t("Locations") + "**")
            chosen = []
            with st.container(horizontal=True, gap="medium", key="receiver_picker"):
                for j, label in enumerate(HEAD_LABELS):
                    station = "◆●■"[j] + " " + station_name(label)
                    if ui(
                        t,
                        "checkbox",
                        station,
                        "receiver_" + "PCM"[j],
                        True,
                        "receivers",
                    ):
                        chosen.append(label)
        a, b, c = st.columns([1.85, 1.25, 1.1], vertical_alignment="center")
        with a:
            win = ui(
                t,
                "radio",
                "Time interval",
                "window",
                "Full test",
                "window",
                options=["Full test", "Pumping", "Recovery"],
                horizontal=True,
            )
        with b:
            units = time_unit("response", r)
        with c:
            log = ui(t, "toggle", "Logarithmic time", "log_response", False, "log")
        early = False
        if previous is not None and (r.case.cads or previous[0].case.cads):
            early = ui(t, "toggle", "first_hour", "compare_early", False)
    if chosen:
        selected = [HEAD_LABELS.index(j) for j in chosen]
        chart(
            g.response(
                r, o, units, mode, log, selected, win, previous=previous, early=early
            ),
            "response",
        )
        if win == "Full test":
            st.caption(t("shading"))
        elif win == "Recovery":
            st.caption(t.hint("window"))
        if mode == "Drawdown":
            st.caption(t("down"))
        if r.case.early_steps:
            derivative_panel(r, o, selected, previous)
    else:
        st.info(t.hint("receivers"))
    h = r.heads(o)
    peak = int(h[:, 2].argmin())
    if peak > r.stop and h[r.stop, 2] - h[peak, 2] > 1e-6:
        st.info(
            t("late_final")
            if peak == len(h) - 1
            else t("late_peak", delay=g.duration(r.t[peak] - r.t[r.stop]))
        )
    if not r.case.q_ls:
        st.caption(t("zero"))
    elif h[0, 0] - h[r.stop, 0] > 1e-6:
        rate = 100 * (h[-1, 0] - h[r.stop, 0]) / (h[0, 0] - h[r.stop, 0])
        st.caption(t("recovered", pct=f"{rate:.2f}"))


def heads_panel(r, o, previous):
    with panel(t, "maps", "Maps and sections", True):
        i = instant(r, "map", show_time=False)
        time_label = st.empty()
        mode = ui(
            t,
            "radio",
            "Quantity",
            "map_mode",
            "Drawdown",
            "quantity",
            options=["Drawdown", "Head"],
            horizontal=True,
        )
        a, b, c, d = st.columns(4)
        with a:
            grid = ui(t, "toggle", "Grid", "gmap", False)
        with b:
            zoom = ui(t, "toggle", "Zoom to wells", "zmap", False)
        with c:
            if ss["_views"].get("animate", False):
                fixed = st.toggle(
                    t("Fixed scale"),
                    value=True,
                    disabled=True,
                    help=t.hint("smap"),
                    key="fixed_movie",
                )
            else:
                fixed = ui(t, "toggle", "Fixed scale", "smap", True)
        with d:
            contours = ui(t, "toggle", "Contours", "cmap", True)
        animate = ui(t, "toggle", "Map animation", "animate", False)
        if animate:
            locations = ui(
                t,
                "multiselect",
                "Locations",
                "movie_stations",
                HEAD_LABELS,
                "receivers",
                options=HEAD_LABELS,
                format_func=station_name,
            )
            method, spacing = (
                derivative_settings() if r.case.early_steps else (None, 0.2)
            )
            a, b, c = st.columns(3)
            with a:
                count = ui(
                    t,
                    "select_slider",
                    "Frames",
                    "movie_count",
                    24,
                    options=[8, 12, 16, 24, 36, 48, 72],
                    format_func=str,
                )
            with b:
                fps = ui(
                    t,
                    "select_slider",
                    "Playback speed",
                    "movie_fps",
                    4,
                    options=[1, 2, 4, 5, 10],
                    format_func=str,
                )
            with c:
                through = ui(t, "toggle", "End at step", "movie_through", False)
            st.caption(t("movie_note" if method else "movie_drawdown_note"))
    frame = None
    reference = previous[0] if previous else None
    if previous and animate and locations:
        st.caption(t("movie_reference"))
    elif previous:
        frame = reference_frame(r, i, previous)
        if frame and contours:
            st.caption(t("map_overlay"))
    if animate and locations:
        stations = tuple(HEAD_LABELS.index(label) for label in locations)
        seq = Sequence(r, o, mode, grid, zoom, contours, stations, method, spacing)
        frames = sample_steps(r, i, count, through)
        i = movie_view(seq, frames, fps, i)
    else:
        if animate:
            st.info(t.hint("receivers"))
        chart(
            g.spatial(r, o, i, mode, grid, fixed, zoom, contours, previous=frame), "map"
        )
    st.caption(t("map_note"))
    # During playback the sections are embedded in each GIF frame.
    if i is not None:
        time_label.caption(output_time(r, i))
        chart(
            g.sections(r, o, i, mode == "Drawdown", stable=fixed, previous=frame),
            "sections",
        )
    with panel(t, "paired", "Conduit and host cell"):
        j = ui(
            t,
            "selectbox",
            "Conduit node",
            f"pair_{ss.active_id}",
            r.case.well - 1,
            "node",
            options=list(range(len(r.case.cols))),
            format_func=lambda j: node_name(r.case, j),
        )
        units, log = time_controls("paired", r)
        if reference and r.case.nodes_x[j] not in reference.case.nodes_x:
            st.caption(t("location_missing"))
        chart(
            g.node_response(r, j, units, log, mode == "Drawdown", previous=reference),
            "paired",
        )
        st.caption(t.hint("node_history"))


def movie_view(seq, frames, fps, i):
    key = (
        ss.active_id,
        seq.o,
        seq.mode,
        seq.grid,
        seq.zoom,
        seq.contours,
        seq.stations,
        seq.method,
        seq.spacing,
        tuple(frames),
        fps,
        t.lang,
    )
    if len(frames) < 2:
        st.info(t("need_steps"))
    with st.container(horizontal=True, horizontal_alignment="center"):
        build = st.button(
            t("Generate animation"),
            key="make_movie",
            type="primary",
            disabled=len(frames) < 2,
            help=t.hint("animate"),
        )
    if build:
        bar = st.progress(0)
        try:
            data = seq.gif(
                t,
                frames,
                fps,
                lambda n, total: bar.progress(
                    n / total, text=f"{t('Frames')} {n} / {total}"
                ),
                include_sections=True,
            )
            ss["_movie_key"] = key
            ss["_movie"] = data
        except (ValueError, RuntimeError, OSError) as exc:
            st.error(str(exc))
        finally:
            bar.empty()
    if ss.get("_movie_key") == key:
        if ss.get("_movie_selection") != (ss.active_id, i) or build:
            ss["_views"]["movie_step_" + str(ss.active_id)] = i
            ss["_movie_selection"] = (ss.active_id, i)
        data = ss["_movie"]
        with st.container(
            horizontal=True, horizontal_alignment="center", vertical_alignment="center"
        ):
            play = ui(t, "toggle", "Play", "movie_play", True)
            st.download_button(
                t("Animation") + " / GIF",
                data,
                "CFP_map_response.gif",
                "image/gif",
                key="movie_gif",
                on_click="ignore",
            )
        if play:
            st.image(data, width="stretch")
            return
        k = ui(
            t,
            "select_slider",
            "Frames",
            "movie_step_" + str(ss.active_id),
            i,
            "pick",
            options=frames,
            format_func=lambda n: g.duration(seq.r.t[n]),
        )
        chart(seq.figure(k), "movie_frame")
        return k
    chart(seq.figure(i), "movie_frame")
    return i


def node_name(c, j):
    return f"{t('Node')} {j + 1} / {c.nodes_x[j]} m" + (
        " / P" if j + 1 == c.well else ""
    )


def flow_panel(r, previous):
    c = r.case
    ref = previous[0] if previous else None
    with panel(t, "flows", "Flow and exchange", True):
        i = instant(r, "flows")
        a, b = st.columns(2)
        with a:
            j = ui(
                t,
                "selectbox",
                "Conduit node",
                f"node_flows_{ss.active_id}",
                c.well - 1,
                "node",
                options=list(range(len(c.cols))),
                format_func=lambda k: node_name(c, k),
            )
        adj = [u for u in (j - 1, j) if 0 <= u < len(c.cols) - 1]
        with b:
            u = ui(
                t,
                "selectbox",
                "Adjacent tube",
                f"tube_flows_{ss.active_id}_{j}",
                adj[0],
                "tube",
                options=adj,
                format_func=lambda u: (
                    f"{t('Tube')} {u + 1} / {t('Left' if u < j else 'Right')} / {c.midpoints[u]:g} m"
                ),
            )
        temporal = (
            ui(
                t,
                "radio",
                "View",
                "view_flows",
                "Along the conduit",
                "view",
                options=["Along the conduit", "Over time"],
                horizontal=True,
            )
            == "Over time"
        )
        units, log = time_controls("flows", r) if temporal else ("h", False)
        if ref and not temporal:
            reference_frame(r, i, previous)
        if ref and temporal and None in fp.matched_locations(r, j, u, ref):
            st.caption(t("location_missing"))
    chart(fp.hydraulic(r, i, j, u, temporal, units, log, previous=ref), "flows")
    st.caption(t("exchange_note"))
    if not temporal:
        exchange = t.ltr(f"{r.exchange[i, j]:+.5g} m³/s")
        discharge = t.ltr(f"$Q$ = {r.tubes[i, u]:+.5g} m³/s")
        st.caption(
            f"{t('Node')} {j + 1} / {t('Exchange')} {exchange} / {t('Tube')} {u + 1} / {discharge}"
        )
    st.caption(t("shading" if temporal else "pump_line"))
    with panel(t, "re", "flow_state"):
        st.caption(t("regime_note"))
        if c.laminar_only:
            st.caption(t.hint("laminar"))
        st.write(
            f"{t('Lower threshold')} = {c.thresholds[0]:,} / {t('Upper threshold')} = {c.thresholds[1]:,}"
        )
        state = t("Turbulent" if r.turbulent[i, u] else "Laminar")
        st.markdown(
            f"**{t('Tube')} {u + 1}** / t = {g.duration(r.t[i])} / Re = {r.reynolds[i, u]:,.1f} / **{state}**"
        )
        st.write(
            f"{t('Peak')} Re = {r.reynolds[:, u].max():,.1f} / {t('Turbulent')} / {g.duration(r.dt[r.turbulent[:, u]].sum())}"
        )
    chart(fp.regimes(r, i, u, temporal, units, log, previous=ref), "Reynolds")


def budget_panel(r, previous):
    ref = previous[0] if previous else None
    with panel(t, "diagnostics", "Water balance", True):
        view = ui(
            t,
            "radio",
            "View",
            "budget_mode",
            "totals",
            "budget_mode",
            options=["totals", "Over time"],
            horizontal=True,
        )
        if view == "totals":
            cut = ui(
                t,
                "radio",
                "Accumulate to",
                "budget_end",
                "Shutoff",
                "cut",
                options=["Shutoff", "End of recovery"],
                horizontal=True,
            )
        else:
            quantity = ui(
                t,
                "radio",
                "Quantity",
                "budget_quantity",
                "rates",
                "budget_mode",
                options=["rates", "net_volumes"],
                horizontal=True,
            )
            units, log = time_controls("budget", r)
    if view == "totals":
        entries = [("current_run", r, g.BLUE)]
        if ref:
            entries.append(("previous_run", ref, g.COPPER))
        chart(fp.budget(entries, cut), "balance")
        st.caption(t("budget_note"))
    else:
        chart(
            fp.budget_time(
                r, units, log, cumulative=quantity == "net_volumes", previous=ref
            ),
            "balance_time",
        )
        st.caption(t("budget_time_note"))
    full = r.volumes()
    if r.case.left_indirect or r.case.right_indirect:
        st.caption(t("wall_note"))
        st.markdown(
            t('Left') + " **" + t.ltr(f"{full.LeftWall:.6g} m³") + "**　 /　 "
            + t('Right') + " **" + t.ltr(f"{full.RightWall:.6g} m³") + "**"
        )
    a = r.audit()
    if a["max_cumulative_error_pct"] is not None:
        st.write(
            t("Maximum cumulative imbalance")
            + f" / **{a['max_cumulative_error_pct']:.4g}%**"
        )
    combined = t.ltr(f"{a['peak_residual_m3s']:.3g} m³/s")
    conduit = t.ltr(f"{a['peak_pipe_residual_m3s']:.3g} m³/s")
    st.caption(
        f"{t('Peak rate residual')} / {t('Combined residual')} {combined} / {t('Conduit')} {conduit}"
    )
    if r.case.cads:
        audit = r.cads_audit()
        with panel(t, "storage_check", "cads_audit", True):
            st.caption(t("storage_note"))
            st.markdown(
                f"**CADS** / $W$ = {r.case.cads:g} m / $A$ = {audit['area_m2']:.6g} m²  "
                f" / {t('Peak')} |Q| = {audit['peak_abs_rate_m3s']:.6g} m³/s"
            )
            st.markdown(
                f"**{t('Shutoff')}** / ∑ Q Δt = {audit['net_release_at_shutoff_m3']:.7g} m³  "
                f" / ∑ A Δh = {audit['release_from_heads_m3']:.7g} m³"
            )
            st.markdown(
                f"**{t('Recovery')}** / {t('cads_refill')} = {audit['net_recharge_during_recovery_m3']:.7g} m³"
            )
            message = f"{t('Full test')} / max |ΔV| = {audit['max_abs_difference_m3']:.4g} m³ / {t('Tolerance')} = {audit['tolerance_m3']:.4g} m³"
            message += f"  \n{t('Node')} {audit['worst_node']} / max |ΔV| = {audit['worst_node_error_m3']:.4g} m³ / {t('Tolerance')} = {audit['worst_node_tolerance_m3']:.4g} m³"
            if audit["consistent"]:
                st.success(message)
            else:
                st.warning(message)
    with panel(t, "budget", "Budget conventions"):
        st.markdown(t.document("budget"))


def select_previous(d):
    options = {row["id"]: row for row in reversed(ss.runs) if row["id"] != d["id"]}
    a, b = st.columns([1, 1.4], vertical_alignment="center")
    with a:
        enabled = ui(
            t,
            "toggle",
            "compare_previous",
            "compare_previous",
            False,
            disabled=not options,
        )
    if not options:
        b.caption(t("compare_off"))
        return None
    if not enabled:
        return None
    with b:
        uid = ui(
            t,
            "selectbox",
            "previous_run",
            "previous_run",
            next(iter(options)),
            "compare_previous",
            options=list(options),
            format_func=lambda key: run_name(options[key]),
        )
    return options[uid]


def run_table(active=None, obs=None, selection=None, failure=None):
    """Show every retained run. Only the active row can use live receiver edits."""
    rows = [(d, obs if d is active else d["obs"]) for d in reversed(ss.runs)]
    failed = (ss.get("_failed_name", t("Run")), failure.case) if failure else None
    st.markdown(
        summary_html(
            t,
            rows,
            failure=failed,
            active_id=active["id"] if active else None,
            previous_id=selection["id"] if selection else None,
        ),
        unsafe_allow_html=True,
    )


def current(d, o):
    r = d["run"]
    st.write(t("results_intro"))
    selection = select_previous(d)
    entries = [(d, o)]
    previous = None
    if selection:
        previous = selection["run"], selection["obs"]
        entries.append((selection, selection["obs"]))
    run_table(d, o, selection)
    if previous:
        st.caption(t("overlay_note"))
        if g.coords(r.case, o) != g.coords(previous[0].case, previous[1]):
            st.caption(t("different_offsets"))
    if d["obs"] != o:
        st.info(t("moved_obs"))
        if st.button(
            t("Update stored locations"), key="replace_obs", help=t("moved_obs")
        ):
            d["obs"] = o
            st.rerun()
    for note in r.warnings():
        warn = next(
            (
                k
                for k, p in [
                    ("balance", "Maximum"),
                    ("rate", "A step"),
                    ("conf", "Matrix head"),
                    ("cads", "CADS"),
                    ("cadcheck", "Storage check"),
                ]
                if note.startswith(p)
            ),
            None,
        )
        if warn:
            st.warning(
                t("warn_" + warn)
                + (
                    f" / {r.audit()['max_cumulative_error_pct']:.3g}%"
                    if warn == "balance"
                    else ""
                )
            )
        else:
            st.warning(note)
    view = navigation(
        [
            ("observations", "Response"),
            ("maps", "Maps"),
            ("flows", "Flow"),
            ("balance", "Water balance"),
            ("solver", "solver_view"),
        ],
        "result_section",
        t,
    )
    if view == "observations":
        response_panel(r, o, previous)
    elif view == "maps":
        heads_panel(r, o, previous)
    elif view == "flows":
        flow_panel(r, previous)
    elif view == "balance":
        budget_panel(r, previous)
    else:
        solver_view.display(t, entries, time_controls)
    if r.report:
        solver_ui.show_report(t, r.report, r.case, d["id"])
    return entries


def link_label(c):
    return " / ".join(
        t(side) + " " + t(c.mode(side))
        for side in ("Left", "Right")
        if c.mode(side) != "None"
    ) or t("None")


def parameter_table(saved, labels):
    def describe(d):
        r, o = d["run"], d["obs"]
        c = r.case
        values = {
            "extent": extent_label(c.extent),
            "q": c.q_m3s,
            "pump_x": c.pump_x,
            "connection": link_label(c),
            "left_m": -c.nodes_x[0],
            "right_m": c.nodes_x[-1],
            "D": c.diameter,
            "obs_c": o.dx_pipe,
            "obs_mx": o.dx_matrix,
            "obs_my": o.dy_matrix,
            "confined": c.confined,
            "hk": c.hk,
            "sy": c.sy,
            "ss": c.ss,
            "kw": c.k_wall,
            "cads": c.cads,
            "rough": c.roughness,
            "rough_pct": 100 * c.roughness / c.diameter,
            "tort": c.tortuosity,
            "temp": c.temperature,
            "low": c.thresholds[0],
            "high": c.thresholds[1],
            "laminar": c.laminar_only,
            "refine": c.refinement,
            "early_steps": c.early_steps,
        }
        return {
            **{solver_label(k): f"{val:g}" for k, val in asdict(c.solver).items()},
            t("Left") + " / Kwall [m/s]": f"{c.wall_values[0]:.7g}",
            t("Right") + " / Kwall [m/s]": f"{c.wall_values[-1]:.7g}",
            t("Pumping duration"): g.duration(60 * c.pump_min),
            t("Recovery duration"): g.duration(60 * c.recovery_min),
            **{
                model_label(t, k, plain=True): ("✓" if val else "–")
                if isinstance(val, bool)
                else f"{val:.9g}"
                if isinstance(val, float)
                else str(val)
                for k, val in values.items()
            },
        }

    return pd.DataFrame({labels[d["id"]]: describe(d) for d in saved})


def cads_compare(runs):
    """Compare actual samples common to the stored outputs without interpolation."""
    common = set(runs[0][1].t[1 : runs[0][1].stop + 1])
    for _, run, _, _ in runs[1:]:
        common.intersection_update(run.t[1 : run.stop + 1])
    if not common:
        return
    first = min(common)
    rows = []
    for name, r, o, _ in runs:
        k = int(r.t.searchsorted(first))
        h = r.heads(o)
        rows.append(
            {
                t("Run"): name,
                "W CADS [m]": f"{r.case.cads:.7g}",
                **{f"s {loc} [m]": f"{v:.7g}" for loc, v in zip("PCM", h[0] - h[k])},
                "Q CADS [m³/s]": f"{r.rates.CADS.iloc[k]:.7g}",
                "V CADS [m³]": f"{r.volumes(r.stop).CADS:.7g}",
            }
        )
    st.caption(f"**CADS / t = {first:g} s** / " + t("cads_common"))
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    if len({(replace(r.case, cads=0), o) for _, r, o, _ in runs}) > 1:
        st.caption(t("cads_caution"))


def comparison_series(entries):
    """The pair chosen at the top also drives the optional detailed comparison."""
    runs = [(run_name(d), d["run"], o, g.BLUE) for d, o in entries]
    with panel(t, "compare", "compare_series"):
        options = [
            "Drawdown",
            "Extraction",
            "Conduit head",
            "Conduit head profile",
            "Tube discharge",
            "Tube discharge profile",
            "Exchange",
            "Exchange profile",
            "Reynolds number",
            "Reynolds profile",
            "Water balance",
        ]
        storage = any(r.case.cads for _, r, _, _ in runs)
        if storage:
            options.extend(["CADS rate", "CADS volume"])
        early = False
        what = ui(
            t, "selectbox", "Comparison", "compare_what", "Drawdown", options=options
        )
        cut, units, log, loc, side = "Shutoff", "h", False, 0, 1
        if what == "Water balance" or what.endswith("profile"):
            cut = ui(
                t,
                "radio",
                "Output time",
                "comp_end",
                "Shutoff",
                "cut",
                options=["Shutoff", "End of recovery"],
                horizontal=True,
            )
            st.caption(t.hint("cut"))
        else:
            units, log = time_controls("compare", runs[0][1])
            if storage and what in ("Drawdown", "CADS rate", "CADS volume"):
                early = ui(
                    t,
                    "toggle",
                    "first_hour",
                    "series_first_hour",
                    False,
                    "compare_early",
                )
                if what.startswith("CADS"):
                    st.caption(t("storage_note"))
            if what == "Drawdown":
                loc = ui(
                    t,
                    "radio",
                    "Location",
                    "comp_loc",
                    0,
                    "receivers",
                    options=[0, 1, 2],
                    horizontal=True,
                    format_func=lambda x: t(HEAD_LABELS[x]),
                )
                if loc and len({d[2] for d in runs}) > 1:
                    st.info(t("different_offsets"))
            if what in ("Tube discharge", "Reynolds number"):
                side = ui(
                    t,
                    "radio",
                    "Tube side",
                    "comp_side",
                    1,
                    "tube",
                    options=[-1, 1],
                    horizontal=True,
                    format_func=lambda x: t("Left" if x < 0 else "Right"),
                )
            st.caption(t.hint("compare_what"))
        try:
            fig = (
                fp.budget([(name, r, col) for name, r, o, col in runs], cut)
                if what == "Water balance"
                else g.compare(runs, what, units, log, cut, loc, side, early=early)
            )
            chart(fig, "comparison")
        except ValueError as exc:
            if "has no tube" not in str(exc):
                raise
            st.info(t("no_tube", name=str(exc).split(" has no tube")[0]))
        if storage and what in ("Drawdown", "CADS rate", "CADS volume"):
            cads_compare(runs)
        data = []
        for name, r, o, _ in runs:
            frame = time_frame(r, o).assign(run=name)
            if storage:
                frame["cads_width_m"] = r.case.cads
                frame["cads_release_m3s"] = r.rates.CADS.to_numpy()
                frame["cads_net_release_m3"] = (r.rates.CADS.to_numpy() * r.dt).cumsum()
            data.append(frame)
        df = pd.concat(data, ignore_index=True)
        st.download_button(
            t("Compare runs") + " / CSV",
            df.to_csv(index=False, float_format="%.10g"),
            "CFP_comparison.csv",
            "text/csv",
            key="csv_comparison",
            on_click="ignore",
        )


def rename_run(uid):
    for d in ss.runs:
        if d["id"] == uid:
            d["name"] = ss[f"rename_{uid}"].strip() or f"{t('Run')} {uid}"
            ss[f"rename_{uid}"] = d["name"]
            return


def history(entries):
    """Keep downloads and removal together without a separate stored-runs section."""
    if not ss.runs:
        return
    with panel(t, "management", "Manage runs", expanded=ss.get("allow_clear", False)):
        st.caption(t("rolling"))
        for d in ss.runs:
            uid = d["id"]
            r = d["run"]
            o = entries[0][1] if entries and entries[0][0]["id"] == uid else d["obs"]
            a, b, c, e = st.columns([2.4, 1, 1, 1.1], vertical_alignment="center")
            a.text_input(
                f"{t('Run')} {uid}",
                d["name"],
                max_chars=32,
                key=f"rename_{uid}",
                help=t.hint("run_label"),
                on_change=rename_run,
                args=(uid,),
            )
            b.download_button(
                f"{uid} / CSV",
                time_frame(r, o).to_csv(index=False, float_format="%.10g"),
                f"CFP_run_{uid}.csv",
                "text/csv",
                key=f"oldcsv{uid}",
                on_click="ignore",
                width="stretch",
                help=t("Observations"),
            )
            # Evaluate the complete native export only for the run being downloaded.
            c.download_button(
                f"{uid} / ZIP",
                lambda r=r, o=o: export_run(r, o),
                f"CFP_run_{uid}.zip",
                "application/zip",
                key=f"runzip{uid}",
                on_click="ignore",
                width="stretch",
                help=t.hint("prepare"),
            )
            e.button(
                t("Remove"),
                key=f"del{uid}",
                on_click=delete_run,
                args=(uid,),
                width="stretch",
            )
        with panel(t, "parameters", "Parameters and offsets"):
            st.dataframe(
                parameter_table(ss.runs, {d["id"]: run_name(d) for d in ss.runs}),
                width="stretch",
            )
            st.caption(t("offsets"))
        if st.checkbox(t("Allow clearing"), key="allow_clear", help=t("rolling")):
            st.button(t("Clear run history"), on_click=clear_runs, key="clear_all")


def main():
    cfg, o, active, failure = setup()
    entries = []
    if active or failure or ss.runs:
        st.subheader("2  " + t("Results"), divider="orange")
        if failure:
            run_table(failure=failure)
            solver_ui.show_report(t, failure, cfg)
            solver_view.failed_records(t, failure)
        elif active and active["run"].case == cfg:
            entries = current(active, o)
            if len(entries) > 1:
                comparison_series(entries)
        else:
            if active is None:
                st.info(t("no_active_run"))
            run_table()
        history(entries)
    with panel(t, "references", "References"):
        st.markdown(t.document("sources"))
    with st.container(key="lab_footer"):
        st.caption(
            f"{t('developed_by')} Thomas Reimann, Geocentric   /   CFP Pumping Lab v{VERSION}"
        )


if __name__ == "__main__":
    t = header()
    main()
