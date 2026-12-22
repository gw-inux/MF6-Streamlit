"""Visible controls are bound to language-independent model and view state."""

import math
from contextlib import contextmanager

import streamlit as st

from cfp_pumping.model import DEFAULT_EXTENT, DX, EXTENTS, Case, Observation, grid_for
from cfp_pumping.solver import Solver

WIDTHS = {1: "750px", 2: "925px", 3: "1100px", 4: "1400px", 5: "100%"}
WIDTH_NAMES = ["Narrow", "Compact", "Standard", "Large", "Full width"]
ss = st.session_state


def defaults():
    c = Case()
    return dict(
        numbers=False,
        solver=Solver(),
        extent=DEFAULT_EXTENT,
        grid=False,
        connect_left=False,
        connect_right=False,
        left_mode="Direct",
        right_mode="Direct",
        left_m=c.left_m,
        right_m=c.right_m,
        boost_left=False,
        boost_right=False,
        left_factor=10.0,
        right_factor=10.0,
        pump_x=c.pump_x,
        q=c.q_m3s,
        pumpd=1,
        pumph=0,
        pumpm=0,
        recd=5,
        rech=0,
        recm=0,
        auto=True,
        refine=1,
        early_steps=False,
        show_steps=False,
        obs_c=60,
        obs_mx=60,
        obs_my=25,
        confined=c.confined,
        hk=c.hk,
        sy=c.sy,
        ss=c.ss,
        kw=c.k_wall,
        D=c.diameter,
        relative=True,
        rough_pct=10.0,
        rough=c.roughness,
        tort=c.tortuosity,
        temp=c.temperature,
        cads=c.cads,
        low=c.reynolds_low,
        high=c.reynolds_high,
        laminar=c.laminar_only,
    )


def active(reach):
    return [x for x in reach.nodes_x if x in reach.grid.xc[1:-1]]


def geometry(v):
    a, b = v["connect_left"], v["connect_right"]
    out = dict(
        extent=v["extent"],
        connection="Both" if a and b else "Left" if a else "Right" if b else "None",
    )
    for side in ("left", "right"):
        on = v["connect_" + side]
        indirect = on and v[side + "_mode"] == "Indirect"
        out[side + "_indirect"] = indirect
        out[side + "_m"] = v[side + "_m"]
        out[side + "_factor"] = (
            v[side + "_factor"] if indirect and v["boost_" + side] else 1.0
        )
    return out


def positions(v):
    grid = grid_for(v["extent"])
    changes = []
    options = {}

    def constrain(name, choices, default):
        options[name] = choices
        if v[name] not in choices:
            old = v[name]
            v[name] = next(
                (x for x in (-old, default, 0) if x in choices), min(choices, key=abs)
            )
            changes.append((name, old, v[name]))

    for side in ("left_m", "right_m"):
        cap = grid.xc[-2]
        if v[side] > cap:
            changes.append((side, v[side], cap))
            v[side] = cap
    reach = Case(**geometry(v))
    xs = active(reach)
    pump_nodes = [
        x for j, x in enumerate(reach.nodes_x, 1) if j not in reach.fixed_nodes
    ]
    constrain("pump_x", pump_nodes, 0)
    constrain("obs_c", [x - v["pump_x"] for x in reach.nodes_x if x != v["pump_x"]], 60)
    constrain("obs_mx", [x - v["pump_x"] for x in xs], 60)
    constrain("obs_my", [y for y in reach.grid.yc[::-1] if y], 25)
    return options, changes


def configuration(v):
    def minutes(k):
        return v[k + "d"] * 1440 + v[k + "h"] * 60 + v[k + "m"]

    pump = minutes("pump")
    rec = max(1440, pump * 5) if v["auto"] else minutes("rec")
    c = Case(
        pump_x=v["pump_x"],
        q_ls=v["q"] * 1000,
        pump_min=pump,
        recovery_min=rec,
        **geometry(v),
        hk=v["hk"],
        sy=v["sy"],
        ss=v["ss"],
        confined=v["confined"],
        diameter=v["D"],
        k_wall=v["kw"],
        cads=v["cads"],
        tortuosity=v["tort"],
        roughness=height(v),
        temperature=v["temp"],
        reynolds_low=v["low"],
        reynolds_high=v["high"],
        laminar_only=v["laminar"],
        refinement=v["refine"],
        early_steps=v.get("early_steps", False),
        solver=v.get("solver", Solver()),
    )
    return c, Observation(v["obs_c"], v["obs_mx"], v["obs_my"])


def reset_inputs():
    ss["_inputs"] = defaults()
    ss.active_id = None
    ss.input_section = "pipe"
    ss["extended"] = False
    for key in ("_last_failure", "_solver_error", "_applied"):
        ss.pop(key, None)
    ss["_editor_rev"] = ss.get("_editor_rev", 0) + 1
    for k in list(ss):
        if k.startswith(("setup_", "name_next_")):
            del ss[k]


def height(v):
    d = v["D"]
    return min(d * 1.25, max(d * 1e-7, float(f"{v['rough_pct'] * d / 100:.15g}")))


def remember(group, key, name):
    if key in ss:
        v = ss[group]
        v[name] = ss[key]
        if group == "_inputs" and name == "rough":
            v["rough_pct"] = min(
                125.0, max(0.00001, float(f"{100 * v[name] / v['D']:.15g}"))
            )


def select(key, value):
    ss[key] = value


def navigation(items, key, t):
    if ss.get(key) not in dict(items):
        ss[key] = items[0][0]
    with st.container(key=key + "_buttons"):
        for col, (value, label) in zip(st.columns(len(items), gap="small"), items):
            col.button(
                t(label),
                key=key + "_" + value,
                width="stretch",
                type="primary" if ss[key] == value else "secondary",
                on_click=select,
                args=(key, value),
            )
    return ss[key]


@contextmanager
def panel(t, key, label, expanded=False):
    with (
        st.container(key=key + "_panel"),
        st.expander("**" + t(label) + " (" + t("expand") + ")**", expanded=expanded),
    ):
        yield


def bind(kind, label, key, help_text, default=None, *, model=None, view=None, **kwargs):
    # Rebind even after a tab change. Streamlit removes keys for hidden widgets.
    group = "_inputs" if model else "_views"
    name = model or view or key
    store = ss.setdefault(group, {})
    value = store.get(name, default)
    if "options" in kwargs:
        options = kwargs["options"]
        if kind == "multiselect":
            value = [v for v in value if v in options]
        elif value not in options:
            value = default
    ss[key] = value
    actual = getattr(st, kind)(
        label,
        key=key,
        help=help_text,
        on_change=remember,
        args=(group, key, name),
        **kwargs,
    )
    store[name] = actual
    return actual


def ui(t, kind, label, key, default, hint=None, **kw):
    if (
        kind in ("radio", "multiselect", "selectbox", "select_slider")
        and "format_func" not in kw
    ):
        kw["format_func"] = t.label
    return bind(kind, t(label), key, t.hint(hint or key), default, **kw)


LABELS = {
    "q": "Extraction",
    "pump_x": "Pump position",
    "obs_c": "C / Along conduit",
    "obs_mx": "M / Along conduit",
    "obs_my": "M / Perpendicular",
    "D": "Hydraulic diameter",
    "hk": "Matrix conductivity",
    "kw": "Wall permeability",
    "sy": "Specific yield",
    "ss": "Specific storage",
    "cads": "CADS width",
    "rough": "Roughness height",
    "tort": "Tortuosity",
    "temp": "Temperature",
    "low": "Lower threshold",
    "high": "Upper threshold",
    "refine": "Time-step divisor",
    "early_steps": "Derivative analysis",
    "show_steps": "Show time steps",
    "relative": "Percentage of diameter",
    "rough_pct": "Relative roughness",
    "left_m": "Left length",
    "right_m": "Right length",
    "left_factor": "Wall factor",
    "right_factor": "Wall factor",
    "connect_left": "Connect left",
    "connect_right": "Connect right",
    "boost_left": "Increase wall permeability",
    "boost_right": "Increase wall permeability",
    "numbers": "Use number inputs",
    "auto": "Automatic recovery",
    "grid": "Show model grid",
    "laminar": "Laminar only",
    "confined": "Confined matrix",
    "connection": "Conduit connection",
    "extent": "Model extent",
}
UNITS = {
    "q": " Q [m³/s]",
    "pump_x": " x [m]",
    "obs_c": " Δx [m]",
    "obs_mx": " Δx [m]",
    "obs_my": " Δy [m]",
    "D": " D [m]",
    "hk": " K [m/s]",
    "kw": " [m/s]",
    "sy": " Sy [–]",
    "ss": " Ss [1/m]",
    "cads": " [m]",
    "rough": " k [m]",
    "rough_pct": " k/D [%]",
    "left_m": " L₁ [m]",
    "right_m": " L₂ [m]",
    "left_factor": " [–]",
    "right_factor": " [–]",
    "tort": " [–]",
    "temp": " [°C]",
    "low": " Re [–]",
    "high": " Re [–]",
}


# Streamlit Markdown widgets accept KaTeX. Data grid headings are plain text.
SYMBOLS = {
    "q": "Q",
    "pump_x": "x_\\mathrm{P}",
    "obs_c": "\\Delta x_\\mathrm{C}",
    "obs_mx": "\\Delta x_\\mathrm{M}",
    "obs_my": "\\Delta y_\\mathrm{M}",
    "D": "D",
    "hk": "K",
    "kw": "K_\\mathrm{wall}",
    "sy": "S_y",
    "ss": "S_s",
    "cads": "w_\\mathrm{CADS}",
    "rough": "k",
    "rough_pct": "k/D",
    "left_m": "L_1",
    "right_m": "L_2",
    "left_factor": r"F_{\mathrm{wall},1}",
    "right_factor": r"F_{\mathrm{wall},2}",
    "tort": "\\tau",
    "temp": "T_\\mathrm{w}",
    "low": "\\mathrm{Re}_\\mathrm{low}",
    "high": "\\mathrm{Re}_\\mathrm{high}",
}


def model_label(t, k, *, plain=False, suffix=""):
    base = t(LABELS[k])
    unit = UNITS.get(k, "")
    if plain or k not in SYMBOLS:
        return base + unit + suffix
    symbol = "$" + SYMBOLS[k] + "$ [" + unit.split("[", 1)[1]
    return base + " " + t.ltr(symbol + suffix)


def hint(t, k):
    if k in {"left_m", "right_m"}:
        return t.hint("length")
    if k.startswith(("connect_", "boost_")):
        return t.hint(k.split("_")[0])
    if k.endswith("_factor"):
        return t.hint("factor")
    return t.hint(k)


def toggle(t, k):
    return bind("toggle", model_label(t, k), "setup_" + k, hint(t, k), model=k)


def distance(t, k, choices):
    numeric = ss["_inputs"]["numbers"]
    return bind(
        "selectbox" if numeric else "select_slider",
        model_label(t, k),
        "setup_" + k + ("_d" if numeric else ""),
        hint(t, k),
        model=k,
        options=choices,
        format_func=lambda x: f"{x:d} m" if k in ("left_m", "right_m") else f"{x:+g} m",
    )


def log_choices(lo, hi, current):
    """Rounded logarithmic steps plus exact user-entered and limiting values."""
    values = {lo, hi, current}
    for power in range(math.floor(math.log10(lo)), math.ceil(math.log10(hi)) + 1):
        for base in (1, 1.2, 1.5, 1.8, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8, 9):
            x = float(f"{base * 10**power:.2g}")
            if lo <= x <= hi:
                values.add(x)
    return sorted(values)


def pump_choices(current):
    # Each whole litre per second is reachable. Keep the 0.5 L/s reference,
    # zero control and sub-litre values available in the same SI input.
    return sorted(
        {0.0, 0.0005, current}
        | {n / 1000 for n in range(1, 1001)}
        | {k * 10.0**p for p in range(-12, -3) for k in (1, 2, 5)}
    )


def tick_label(x, choices):
    if x == 0:
        return "0"
    # If a custom value nearly coincides with a preset, disambiguate it.
    short = f"{x:.2g}"
    if float(short) != x and (
        float(short) in choices or not math.isclose(x, float(short), rel_tol=1e-12)
    ):
        return f"{x:.10g}"
    return short


def field(t, k, lo, hi, step, fmt, *, disabled=False, log=False):
    v = ss["_inputs"]
    num = v["numbers"]
    key = "setup_" + k + ("_n" if num else "_s")
    label = model_label(t, k)
    if log and not num:
        choices = pump_choices(v[k]) if k == "q" else log_choices(lo, hi, v[k])
        labels = {
            x: f"{x:.10g}" if k == "q" else tick_label(x, choices) for x in choices
        }
        return bind(
            "select_slider",
            label,
            key,
            hint(t, k),
            model=k,
            options=choices,
            format_func=labels.get,
            disabled=disabled,
        )
    return bind(
        "number_input" if num else "slider",
        label,
        key,
        hint(t, k),
        model=k,
        min_value=lo,
        max_value=hi,
        step=step,
        format=fmt,
        disabled=disabled,
    )


def span(t, k, maxday):
    v = ss["_inputs"]
    st.markdown(
        "**" + t("Pumping duration" if k == "pump" else "Recovery duration") + "**"
    )
    for col, unit, label, limit in zip(
        st.columns(3), ("d", "h", "m"), ("Days", "Hours", "Minutes"), (maxday, 23, 59)
    ):
        with col:
            locked = unit != "d" and v[k + "d"] == maxday
            if locked:
                v[k + unit] = 0
            bind(
                "number_input",
                t(label),
                "setup_" + k + unit,
                t.hint(k) + " / " + t(label) + f" 0–{limit}",
                model=k + unit,
                min_value=0,
                max_value=limit,
                step=1,
                disabled=locked,
            )


def extent_label(extent):
    return f"{extent} × {extent} m" if extent else "1 300 × 1 045 m (v0.3)"


def grid_summary(t, g):
    nx, ny = len(g.dx), len(g.dy)
    dx = "20" if g.dx[0] == DX else "10–20"
    return (
        t("Grid") + ": " + t.ltr(f"{nx} × {ny} × 1") + "  \n"
        + t("Specified head") + ": " + t.ltr(f"$x$ = ±{g.xc[-1]} m") + "  \n"
        + t.ltr(rf"$\Delta x$ = {dx} m / $\Delta y$ = 5–{max(g.dy):g} m")
    )


def pipe_controls(t, v):
    with panel(t, "pipe", "Conduit properties", True):
        pipe, storage, regime = st.columns(3, gap="large")
        with pipe:
            field(t, "D", 0.01, 3.0, 0.001, "%.3f")
            field(t, "tort", 1.0, 5.0, 0.01, "%.2f")
            # The callbacks update v before the new widgets are drawn. A change
            # in diameter preserves k/D in both roughness representations.
            v["rough"] = height(v)
            if v["relative"]:
                field(t, "rough_pct", 0.00001, 125.0, 0.1, "%.7g", log=True)
            else:
                field(
                    t,
                    "rough",
                    v["D"] * 1e-7,
                    v["D"] * 1.25,
                    v["D"] * 1e-4,
                    "%.8e",
                    log=True,
                )
            relative = toggle(t, "relative")
            st.caption(
                f"**$k$ = {height(v):.7g} m**"
                if relative
                else f"**$k/D$ = {v['rough_pct']:.7g} %**"
            )
        with storage:
            field(t, "kw", 1e-8, 1e-3, 1e-6, "%.4e", log=True)
            field(t, "cads", 0.0, 1.0, 0.005, "%.4f")
            field(t, "temp", 1.0, 35.0, 0.5, "%.1f")
        with regime:
            field(t, "high", 1, 100000, 100, "%d", disabled=v["laminar"])
            field(t, "low", 1, 100000, 100, "%d", disabled=v["laminar"])
            if toggle(t, "laminar"):
                st.caption(t.hint("laminar"))
    with panel(t, "reach", "Model extent and boundary conditions", True):
        conduit, basin = st.columns([1.13, 1], gap="large")
        g = grid_for(v["extent"])
        with basin:
            st.markdown("**" + t("Catchment") + "**")
            bind(
                "select_slider",
                model_label(t, "extent"),
                "setup_extent",
                t.hint("extent"),
                model="extent",
                options=list(EXTENTS),
                format_func=extent_label,
            )
            dimensions = r"$L_x$ × $L_y$ = **" + extent_label(v["extent"]) + "**"
            st.markdown(t.ltr(dimensions))
            st.markdown(grid_summary(t, g))
            st.caption(t("fixed_grid"))
            st.caption(t("legacy_grid"))
        with conduit:
            st.markdown("**" + t("Conduit") + "**")
            for side in ("left", "right"):
                st.markdown("###### " + t(side.title() + " boundary"))
                if toggle(t, "connect_" + side):
                    length = f" = **{g.xc[-1]} m**"
                    st.markdown(model_label(t, side + "_m", suffix=length))
                    mode = bind(
                        "radio",
                        t("Conduit connection") + " / " + t(side.title()),
                        "setup_" + side + "_mode",
                        t.hint("mode"),
                        model=side + "_mode",
                        options=["Direct", "Indirect"],
                        format_func=t,
                        horizontal=True,
                    )
                    st.caption(
                        t("direct_note" if mode == "Direct" else "indirect_note")
                    )
                    if mode == "Indirect" and toggle(t, "boost_" + side):
                        field(t, side + "_factor", 1.0, 1000.0, 1.0, "%.4g", log=True)
                        st.caption(
                            r"$K_{\mathrm{wall}}$ = "
                            + f"{v['kw'] * v[side + '_factor']:.6g} m/s"
                        )
                elif v["numbers"]:
                    distance(t, side + "_m", list(g.xc[g.half + 1 : -1]))
                else:
                    field(t, side + "_m", DX, g.xc[-2], DX, "%d")
            nodes = Case(**geometry(v)).nodes_x
            a, b = nodes[0], nodes[-1]
            st.caption(r"$L_1+L_2$ = " + f"{b - a} m")
    with panel(t, "matrix", "Matrix properties", True):
        conf = toggle(t, "confined")
        a, b, c = st.columns(3, gap="large")
        with a:
            field(t, "hk", 1e-8, 1e-3, 1e-6, "%.4e", log=True)
        with b:
            field(t, "sy", 1e-5, 0.3, 0.001, "%.5f", disabled=conf, log=True)
        with c:
            field(t, "ss", 1e-9, 1e-3, 1e-7, "%.4e", disabled=not conf, log=True)
        st.caption(
            f"$T$ = {18 * v['hk']:.4g} m²/s / $S$ = {18 * v['ss']:.4g} / "
            + t.hint("ss")
            if conf
            else f"$T_0$ = {20 * v['hk']:.4g} m²/s / " + t.hint("sy")
        )


def stations(t):
    from html import escape

    from cfp_pumping.figures import OBS_COLORS
    from cfp_pumping.results import HEAD_LABELS

    items = []
    for symbol, code, label, color in zip("◆●■", "PCM", HEAD_LABELS, OBS_COLORS):
        items.append(
            f'<span><b style="color:{color}">{symbol} {code}</b> {escape(t(label))}</span>'
        )
    st.markdown(
        '<div class="stations">' + "".join(items) + "</div>", unsafe_allow_html=True
    )


def inputs(t):
    from cfp_pumping import figures as g
    from cfp_pumping import solver_ui

    v = ss.setdefault("_inputs", defaults())
    v.setdefault("early_steps", False)
    v.setdefault("solver", Solver())
    with st.container(key="setup_tools"):
        settings, numbers, grid, derivatives, reset = st.columns(
            [1.05, 1.07, 1.02, 1.10, 1], gap="small", vertical_alignment="center"
        )
        settings.toggle(t("extended"), key="extended", help=t("solver_note"))
        with numbers:
            toggle(t, "numbers")
        with grid:
            toggle(t, "grid")
        with derivatives:
            toggle(t, "early_steps")
        reset.button(
            t("Reset parameters"),
            key="reset",
            help=t.hint("reset"),
            on_click=reset_inputs,
            width="stretch",
        )
    solver_ui.controls(t)
    section = navigation(
        [
            ("pipe", "Conduit & matrix"),
            ("flow", "Pumping & timing"),
            ("obs", "Observation wells"),
        ],
        "input_section",
        t,
    )
    opts, changes = positions(v)
    for k, old, new in changes:
        st.info(t("adjust", label=model_label(t, k), old=old, new=new))
    if section == "pipe":
        pipe_controls(t, v)
    elif section == "flow":
        with panel(t, "boundary", "Pumping", True):
            a, b = st.columns(2, gap="large")
            with a:
                field(t, "q", 0.0, 1.0, 1e-6, "%.9e", log=True)
            with b:
                distance(t, "pump_x", opts["pump_x"])
            st.caption(t("rate_note"))
        with panel(t, "time", "Pumping and recovery", True):
            a, b = st.columns([1, 1], gap="large")
            with a:
                span(t, "pump", 14)
            with b:
                if toggle(t, "auto"):
                    rec = configuration(v)[0].recovery_min
                    st.markdown(
                        "**" + t("Recovery") + " / " + t.ltr(g.duration(rec * 60)) + "**"
                    )
                    st.caption(t.hint("auto"))
                else:
                    span(t, "rec", 84)
        with panel(t, "engine", "Time steps and grid"):
            a, b = st.columns(2, vertical_alignment="center")
            with a:
                bind(
                    "select_slider",
                    model_label(t, "refine") + r" / $\Delta t$",
                    "setup_refine",
                    t.hint("refine"),
                    model="refine",
                    options=list(range(1, 6)),
                    format_func=str,
                )
            with b:
                toggle(t, "show_steps")
            schedule_table(t, configuration(v)[0])
    else:
        stations(t)
        with panel(t, "observation", "Conduit observation", True):
            distance(t, "obs_c", opts["obs_c"])
            st.caption(t.hint("obs_c"))
        with panel(t, "complexity", "Matrix observation", True):
            a, b = st.columns(2)
            with a:
                distance(t, "obs_mx", opts["obs_mx"])
            with b:
                distance(t, "obs_my", opts["obs_my"])
            st.caption(t("offsets"))
    cfg, o = configuration(v)
    if cfg.nodes_x.index(cfg.pump_x + o.dx_pipe) + 1 in cfg.fixed_nodes:
        st.info(t("fixed_c"))
    return cfg, o


def timing_summary(t, enabled, pumping_dt, recovery_dt):
    """Describe the selected schedule or a saved run using its own first steps."""
    status = t("analysis_on" if enabled else "analysis_off")
    return (
        f"**{t('Derivative analysis')}**　 /　 {status}　 /　 "
        f"{t('Pumping')} Δt₁ = {pumping_dt:g} s　 /　 "
        f"{t('Recovery')} Δt₁ = {recovery_dt:g} s"
    )


def schedule_table(t, cfg):
    import pandas as pd

    from cfp_pumping import figures as g
    from cfp_pumping.model import periods

    try:
        ps = periods(cfg)
    except ValueError:
        return
    pump = ps[1]
    recovery = next(p for p in ps if p.phase == "Recovery")
    st.markdown(
        timing_summary(
            t,
            cfg.early_steps,
            pump.seconds // pump.steps,
            recovery.seconds // recovery.steps,
        )
    )
    st.markdown(t.document("timing"))
    st.markdown(grid_summary(t, cfg.grid))
    if ss["_inputs"]["show_steps"]:
        from cfp_pumping.content import image_bytes
        from cfp_pumping.downloads import display

        display(image_bytes(g.timing(cfg), t), caption=t("steps_note"))
    rows = []
    end = 0
    for i, p in enumerate(ps, 1):
        start = end
        end += p.seconds if i > 1 else 0
        rows.append(
            [
                i,
                t(p.phase),
                g.duration(start),
                g.duration(end),
                p.steps,
                p.seconds // p.steps if i > 1 else 0,
                f"{p.well_rate:.9g}" if p.well_rate else "0",
            ]
        )
    st.dataframe(
        pd.DataFrame(
            rows,
            columns=[
                t("Period"),
                t("Phase"),
                t("From"),
                t("To"),
                t("Time steps"),
                "Δt [s]",
                "QWELL [m³/s]",
            ],
        ),
        hide_index=True,
        width="stretch",
    )
