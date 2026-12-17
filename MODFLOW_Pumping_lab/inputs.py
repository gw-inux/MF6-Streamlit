"""Teaching presets and editable model inputs. Controls retain hidden values."""

from contextlib import contextmanager
from dataclasses import asdict, replace

import streamlit as st

from .config import ENGINES, GRIDS, K_TYPES, MAX_WELLS, Config, conductivity, river_intersections
from .editor import editor

CASES = {
    "1 · Confined reference": (
        Config(),
        "Estimate how far the well captures water from downstream. Run the model and look at the outer paths before revealing the analytical solution.",
    ),
    "2 · Water table": (
        Config(unconfined=True),
        "Keep K, pumping and the gradient fixed. Predict how the change in saturated thickness affects the divide and the travel times.",
    ),
    "3 · Random conductivity": (
        Config(field="random"),
        "Follow the same particles through a reproducible K field. Display conductivity behind the paths and compare against case 1.",
    ),
    "4 · River exchange": (
        Config(river=((1200.0, 3000.0), (1200.0, 0.0)), stage_offset=1.5, river_cond=5.0),
        "Compare the river inflow with pumping. Vary stage or move the reach. Can river leakage occur without any mid-depth path ending in the river?",
    ),
    "5 · Coarse grid": (
        Config(n=51),
        "Compare against case 1. Examine the pumping cell and 50-day contour at both resolutions, then increase to 301 cells per side.",
    ),
    "6 · River without pumping": (
        Config(
            well_on=False, river=((1200.0, 3000.0), (1200.0, 0.0)), stage_offset=1.5, river_cond=5.0
        ),
        "Compare heads and river leakage with case 4. How much does pumping change exchange with the river?",
    ),
    "7 · Interacting wells": (
        Config(well=(1500.0, 1200.0), extra_wells=((1500.0, 1800.0),), q=432.0),
        "Two wells share the total abstraction of case 1. Compare their individual capture zones and the combined flow field.",
    ),
    "8 · Cell-by-cell conductivity": (
        Config(field="cellwise"),
        "Inspect conductivity at a fixed resolution, then increase the variation. Compare with the larger blocks in case 3.",
    ),
}


def _settings(c):
    obj = asdict(c)
    obj.update(
        count=1 + len(c.extra_wells),
        selected=1,
        river_on=bool(c.river),
        river_x=c.river[0][0] if c.river else 0.4 * c.size,
        vertices=c.river
        if c.river and c.river != ((c.river[0][0], c.size), (c.river[0][0], 0.0))
        else (),
        day1=int(c.days[0]),
        day2=int(c.days[1]) if len(c.days) > 1 else 0,
        more=", ".join(f"{d:g}" for d in c.days[2:]),
        edit=None,
    )
    # Stable initial positions keep existing wells fixed as the count increases.
    defaults = ((0.5, 0.5), (0.5, 0.3), (0.5, 0.7), (0.5, 0.1), (0.5, 0.9))
    points = (c.well, *c.extra_wells)
    for i, (fx, fy) in enumerate(defaults, 1):
        x, y = points[i - 1] if i <= len(points) else (fx * c.size, fy * c.size)
        obj[f"x{i}"], obj[f"y{i}"] = float(x), float(y)
    if c.q == 0:
        obj.update(well_on=False, q=Config().q)
    return obj


def _load(c):
    s = st.session_state
    s.setup = _settings(c)
    s.edit_rev = s.get("edit_rev", 0) + 1
    s["run_label"] = ""
    for k in list(s):
        if k.startswith("u_"):
            del s[k]


def _changed(name):
    s = st.session_state
    data = s.setup
    v = s["u_" + name]
    if name == "size" and v != data[name]:
        ratio = v / data[name]
        for k in ["river_x"] + [f"{axis}{j}" for j in range(1, MAX_WELLS + 1) for axis in "xy"]:
            data[k] = min(v, data[k] * ratio)
        data["vertices"] = tuple(
            (min(v, x * ratio), min(v, y * ratio)) for x, y in data["vertices"]
        )
        s.edit_rev += 1
    if name in {"count", "selected", "n", "well_on", "river_on"}:
        s.edit_rev += 1
    if name == "count":
        data["selected"] = min(data["selected"], v)
    if not v and (
        (name == "well_on" and data["edit"] == "well")
        or (name == "river_on" and data["edit"] == "river")
    ):
        data["edit"] = None
    data[name] = v


def _widget(fn, name, label, **kw):
    s = st.session_state
    key = "u_" + name
    s[key] = s.setup[name]
    return fn(label, key=key, on_change=_changed, args=(name,), **kw)


def _number(name, label, low, high, step, fmt=None, help=None, slide=True):
    fn = st.slider if slide and st.session_state.get("sliders", False) else st.number_input
    kw = dict(min_value=low, max_value=high, step=step, help=help)
    if fmt:
        kw["format"] = fmt
    return _widget(fn, name, label, **kw)


@contextmanager
def panel(id, label, expanded=False):
    with st.container(key=id), st.expander("**" + label + "**", expanded=expanded):
        yield


def parse_days(a, b, extra):
    values = [float(a)] + ([float(b)] if b else [])
    try:
        values += [float(s.strip()) for s in extra.split(",") if s.strip()]
    except ValueError as exc:
        raise ValueError(
            "Use commas between additional travel times, for example 100, 730."
        ) from exc
    if (
        len(set(values)) != len(values)
        or len(values) > 5
        or any(not 1 <= t <= 3650 or not t.is_integer() for t in values)
    ):
        raise ValueError("Use up to five distinct whole numbers between 1 and 3,650 days.")
    return tuple(sorted(values))


def _build(v):
    c = Config(**{k: v[k] for k in Config.__dataclass_fields__})
    line = v["vertices"] or ((v["river_x"], v["size"]), (v["river_x"], 0.0))
    points = tuple((v[f"x{i}"], v[f"y{i}"]) for i in range(1, v["count"] + 1))
    return replace(
        c, well=points[0], extra_wells=points[1:], river=tuple(line) if v["river_on"] else ()
    )


def _straight():
    s = st.session_state
    s.setup["vertices"] = ()
    s.setup["edit"] = None
    s.edit_rev += 1


def _centre():
    s = st.session_state
    v = s.setup
    j = v["selected"]
    v[f"x{j}"] = v[f"y{j}"] = v["size"] / 2
    s.edit_rev += 1


def _map_mode(mode):
    s = st.session_state
    s.setup["edit"] = mode
    s.edit_rev += 1


def _domain(v):
    _number(
        "size",
        "Side length (m)",
        1000.0,
        6000.0,
        100.0,
        "%.0f",
        "The square domain scales all well and river coordinates when resized.",
    )
    _widget(st.selectbox, "n", "Cells per side", options=GRIDS, format_func=lambda n: f"{n} × {n}")
    st.caption(f"One layer · Δx = Δy = {v['size'] / v['n']:.2f} m")
    _widget(st.toggle, "unconfined", "Unconfined aquifer")
    _number(
        "b",
        "Mean boundary head (m)" if v["unconfined"] else "Aquifer thickness (m)",
        10.0,
        50.0,
        1.0,
        "%.1f",
        "Heights use the aquifer base as zero. In unconfined mode this is the mean saturated thickness at the side boundaries.",
    )
    _number("porosity", "Effective porosity (–)", 0.05, 0.45, 0.01, "%.2f")
    _widget(st.selectbox, "field", "K field", options=list(K_TYPES), format_func=K_TYPES.get)
    if v["field"] != "random":
        _number("k", "Base K (m/s)", 0.0001, 0.005, 0.0001, "%.3e", slide=False)
    if v["field"] in ("random", "cellwise"):
        _number("seed", "Seed", 0, 2147483647, 1, slide=False)
    if v["field"] == "random":
        _number("block_x", "Block size in x (m)", 5.0, 6000.0, 5.0, "%.1f")
        _number("block_y", "Block size in y (m)", 5.0, 6000.0, 5.0, "%.1f")
        for k, lab in [("k_min", "Minimum K (m/s)"), ("k_max", "Maximum K (m/s)")]:
            _number(k, lab, 1e-6, 0.05, 0.00001, "%.3e", slide=False)
        st.caption("Fixed physical blocks with log-uniform K. Refinement samples the same field.")
    elif v["field"] == "cellwise":
        _number("cell_variation", "K range around base (±%)", 1.0, 90.0, 1.0, "%.1f")
        spread = v["cell_variation"] / 100.0
        st.caption(
            f"Each cell samples K independently from {v['k'] * (1 - spread):.3g} to {v['k'] * (1 + spread):.3g} m/s on a log scale. Changing the grid changes the physical field."
        )
    elif v["field"] != "homogeneous":
        _number("contrast", "Conductivity contrast", 1.0, 100.0, 1.0, "%.1f")
        st.caption("Channel K is multiplied by the contrast. Lens and barrier K are divided by it.")


def _boundaries(v):
    _number(
        "gradient",
        "Regional hydraulic gradient (–)",
        0.0001,
        0.004,
        0.0001,
        "%.4f",
        "The imposed drop from left to right uses the distance between the centres of the two outer columns.",
    )
    temp = _build(v)
    st.caption(f"Left head {temp.h_left:.3f} m · right head {temp.h_right:.3f} m")
    _widget(
        st.toggle,
        "well_on",
        "Pumping wells (WEL)",
        help="Switch off all wells while retaining their positions and rates for the next run.",
    )
    if v["well_on"]:
        _widget(st.selectbox, "count", "Number of wells", options=tuple(range(1, MAX_WELLS + 1)))
        _number(
            "q",
            "Abstraction per well (m³/d)",
            100.0,
            4000.0,
            10.0,
            "%.1f",
            "All active wells pump at the same positive rate. WEL entries are negative.",
        )
        st.caption(f"Total {temp.total_q:,.1f} m³/d · {temp.total_q / 86.4:.2f} L/s")
        if v["count"] > 1:
            _widget(
                st.selectbox,
                "selected",
                "Well to position",
                options=tuple(range(1, v["count"] + 1)),
                format_func=lambda j: f"W{j}",
            )
        j = v["selected"]
        xcol, ycol = st.columns(2, gap="small")
        with xcol:
            _number(f"x{j}", f"W{j} x (m)", 0.0, v["size"], 10.0, "%.2f", slide=False)
        with ycol:
            _number(f"y{j}", f"W{j} y (m)", 0.0, v["size"], 10.0, "%.2f", slide=False)
        edit = v["edit"] == "well"
        a, b = st.columns([2.4, 1], gap="small")
        a.button(
            "Close map"
            if edit
            else ("Edit well on map" if v["count"] == 1 else "Edit wells on map"),
            on_click=_map_mode,
            args=(None if edit else "well",),
            key="map_wells",
            width="stretch",
        )
        b.button(
            "Centre",
            on_click=_centre,
            key="centre_well",
            width="stretch",
            help=f"Move W{j} to the domain centre.",
        )
    else:
        st.caption("No abstraction · specified heads remain active.")
    _widget(st.toggle, "river_on", "Include river (RIV)")
    if v["river_on"]:
        if v["vertices"]:
            st.caption(f"Custom river · {len(v['vertices'])} vertices")
        else:
            _number("river_x", "North–south river x (m)", 0.0, v["size"], 10.0, "%.2f", slide=False)
        editing = v["edit"] == "river"
        st.button(
            "Close map"
            if editing
            else ("Edit river on map" if v["vertices"] else "Draw river on map"),
            key="map_river",
            on_click=_map_mode,
            args=(None if editing else "river",),
            width="stretch",
        )
        if v["vertices"]:
            st.button("Restore straight river", on_click=_straight, width="stretch")
        _number("stage_offset", "Stage relative to mean head (m)", -5.0, 5.0, 0.1, "%.2f")
        _number("depth", "Stage above river bed (m)", 0.1, 8.0, 0.1, "%.2f")
        _number(
            "river_cond",
            "Conductance per metre (m/d)",
            0.01,
            100.0,
            0.1,
            "%.2f",
            "Riverbed K × width / bed thickness. Multiply by reach length in each cell to get its conductance.",
            slide=False,
        )
        st.caption(
            f"Stage {temp.river_stage:.2f} m · bed {temp.river_bed:.2f} m. Leakage into the aquifer equals conductance × [stage − max(head, bed)]."
        )
        if not temp.unconfined:
            st.caption("RIV represents an effective connection through the overlying material.")


def _engine(v):
    _widget(st.selectbox, "engine", "Flow engine", options=list(ENGINES), format_func=ENGINES.get)
    if not v["well_on"]:
        st.caption("Steady flow only. Activate pumping for backward particle tracking.")
        return
    _widget(
        st.selectbox,
        "particles",
        "Particle positions per well",
        options=[64, 128, 256, 512, 1024],
        help="MODPATH releases particles on the inward-flowing faces of each well cell.",
    )
    a, b = st.columns(2, gap="small")
    with a:
        _number("day1", "Time 1 (d)", 1, 3650, 1, slide=False)
    with b:
        _number(
            "day2", "Time 2 (d)", 0, 3650, 1, help="Use 0 for only one primary time.", slide=False
        )
    _widget(
        st.text_input,
        "more",
        "Additional times (d)",
        placeholder="e.g. 100, 730",
        help="Up to five distinct whole-day values in total. Separate times with commas.",
    )
    st.caption(f"Steady state · MODPATH 7 backward · {v['particles'] * v['count']:,} positions")
    if v["count"] > 1:
        st.caption(
            "All wells pump simultaneously. Paths and time contours are grouped by their starting well."
        )


def _geometry(v, cfg):
    s = st.session_state
    with st.container(border=True):
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.markdown("**Edit geometry** · Apply the map changes to update the model preview.")
        b.button("Close map", on_click=_map_mode, args=(None,), key="map_close", width="stretch")
        event = editor(
            cfg.size,
            cfg.n,
            cfg.wells,
            cfg.river or None,
            conductivity(cfg),
            key=f"drawing_{s.edit_rev}",
            mode=v["edit"],
            selected=v["selected"] - 1 if cfg.wells else 0,
        )
        if event:
            if len(event["wells"]) != len(cfg.wells):
                st.error("The well count changed. Reopen the map.")
                return
            for i, (x, y) in enumerate(event["wells"], 1):
                v[f"x{i}"], v[f"y{i}"] = x, y
            if event["river"] and tuple(event["river"]) != cfg.river:
                v["vertices"] = tuple(event["river"])
            st.rerun()


def inputs():
    s = st.session_state
    if "setup" not in s:
        _load(Config())
    v = s.setup
    with panel("scenario_presets_panel", "Guided experiments & starting settings"):
        a, b = st.columns([2, 1], vertical_alignment="bottom")
        name = a.selectbox("Experiment", list(CASES), key="preset")
        setting, task = CASES[name]
        b.button(
            "Load settings", key="preset_button", on_click=_load, args=(setting,), width="stretch"
        )
        st.markdown(task)
        st.caption(
            "Loading a preset replaces the current inputs. Completed runs remain available for comparison."
        )
    st.subheader("Model & run", divider="orange")
    with st.container(key="general_settings"):
        title, sliders, grid = st.columns([1.05, 1.5, 1.5], vertical_alignment="center")
        title.markdown("**General settings**")
        sliders.toggle("Use sliders where available", key="sliders")
        grid.toggle(
            "Show grid in preview",
            key="preview_grid",
            help="The origin is at the lower left. Increasing x points east and increasing y points north.",
        )
    left, mid, right = st.columns([1.0, 1.12, 1.0])
    with left, panel("spatial_panel", "Domain & grid", True):
        _domain(v)
    with mid, panel("boundary_panel", "Boundary conditions", True):
        _boundaries(v)
    with right, panel("solver_panel", "Flow & tracking", True):
        _engine(v)
    cfg = _build(v)
    if v["edit"]:
        _geometry(v, cfg)
    try:
        if cfg.wells:
            cfg = replace(cfg, days=parse_days(v["day1"], v["day2"], v["more"]))
        cfg.validate()
    except ValueError as exc:
        st.error(str(exc))
        return None
    if cfg.river:
        cells = river_intersections(cfg)
        st.caption(
            f"RIV · {len(cells)} cells · {sum(length for _, _, length in cells):,.1f} m of channel · stage {cfg.river_stage:.2f} m · bed {cfg.river_bed:.2f} m"
        )
    return cfg
