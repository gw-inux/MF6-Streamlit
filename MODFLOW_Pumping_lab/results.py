"""Post-processing of immutable run snapshots, including two-run comparisons."""

from collections import Counter
from io import BytesIO

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

from . import figures as fig
from .config import ENGINES, K_TYPES, SECONDS
from .experiment import (
    closed_area,
    difference,
    export,
    extremal_paths,
    reference,
    stagnation,
)
from .inputs import _load, panel


def _switch(section):
    st.session_state.section = section


def navigation():
    options = {
        "plume": "Capture & heads",
        "mass": "Water budget",
        "observations": "Compare runs",
        "export": "Data & export",
    }
    section = st.session_state.setdefault("section", "plume")
    with st.container(key="result_section_buttons"):
        for col, (id, label) in zip(st.columns(len(options)), options.items()):
            col.button(
                label,
                key="result_section_" + id,
                type="primary" if id == section else "secondary",
                on_click=_switch,
                args=(id,),
                width="stretch",
            )
    return section


def _model_settings(c):
    """Compare applied model inputs, ignoring hidden values retained by the editor."""
    if c is None:
        return None
    if c.field == "random":
        material = (c.seed, c.block_x, c.block_y, c.k_min, c.k_max)
    elif c.field == "cellwise":
        material = (c.k, c.seed, c.cell_variation)
    elif c.field == "homogeneous":
        material = (c.k,)
    else:
        material = (c.k, c.contrast)
    return (
        c.engine,
        c.size,
        c.n,
        c.unconfined,
        c.b,
        c.gradient,
        c.porosity,
        c.field,
        material,
        (c.wells, c.q, c.particles, c.days) if c.wells else None,
        (c.river, c.stage_offset, c.depth, c.river_cond) if c.river else None,
    )


def _previous_results(cfg, history, displayed):
    """A comparison represents the current model when either selected run matches."""
    current = _model_settings(cfg)
    matching = [i for i, (_, run) in history.items() if current == _model_settings(run.c)]
    if any(i in matching for i in displayed):
        return False
    if matching:
        action = f"Select run **{matching[-1]:02d}** to see results for the current inputs."
    elif cfg is None:
        action = "Correct the highlighted inputs, then rerun the model to update the results."
    else:
        action = "The model settings have changed. Rerun the model to see updated results."
    st.warning(f"**Previous results** · {action}")
    return True


def _display_png(png, previous):
    """Only the on-screen copy is grey. Saved figures and downloads retain colour."""
    if not previous:
        return png
    buffer = BytesIO()
    with Image.open(BytesIO(png)) as image:
        image.convert("L").save(buffer, format="PNG")
    return buffer.getvalue()


def show(figure, key, centre=True, *, previous=False):
    box = st.columns([0.5, 9, 0.5])[1] if centre else st.container()
    png = fig.render(figure)
    box.image(_display_png(png, previous), width="stretch", output_format="PNG")
    with box.expander(
        "**Download previous figure in colour**" if previous else "**Download figure**"
    ):
        a, b = st.columns(2)
        a.download_button(
            "PNG",
            png,
            key=key + "_png",
            file_name=key + ".png",
            mime="image/png",
            on_click="ignore",
            width="stretch",
        )
        b.download_button(
            "PDF",
            fig.render(figure, "pdf"),
            key=key + "_pdf",
            file_name=key + ".pdf",
            mime="application/pdf",
            on_click="ignore",
            width="stretch",
        )


def _diagnostics(r):
    a, b, c, d = st.columns(4)
    if not r.tracks:
        a.metric("Minimum head", f"{r.heads.min():.3f} m")
        b.metric("Maximum head", f"{r.heads.max():.3f} m")
        c.metric("Abstraction", "0 m³/d")
    else:
        if len(r.tracks) == 1:
            a.metric("Well-cell head", f"{r.well_head:.3f} m")
        else:
            a.metric("Active wells", str(len(r.tracks)))
        b.metric("Total abstraction", f"{r.budget['WEL'][1]:,.1f} m³/d")
        released = sum(len(p.paths) for p in r.tracks)
        c.metric("Released particles", f"{released:,} / {len(r.tracks) * r.c.particles:,}")
    d.metric("Budget discrepancy", f"{r.error:+.3g}%")
    for msg in r.warnings:
        st.warning(msg)


def _table(rows):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _timed(r, days, analytical=False, well_index=None):
    return [
        {"Well": f"W{i + 1}", **row}
        for i, p in enumerate(r.tracks)
        if well_index in (None, i)
        for row in _group_times(p, r.c, days, analytical and r.c.simple)
    ]


def _group_times(p, c, days, analytical):
    rows = []
    for t in days:
        xy = p.isochrone(t)
        count = np.isfinite(p.points(t)).all(axis=1).sum()
        valid = p.strong_sink and count == p.count and len(xy) and np.isfinite(xy).all()
        # Withhold a group area if a trajectory crosses another extraction cell.
        area = closed_area(xy) if valid and not p.crossed_well.any() else None
        row = {
            "Time (d)": int(t),
            "Particles present": f"{count} / {len(p.paths)}",
            "Contour": "Closed" if valid else ("Partial" if count else "Ended"),
            "MP7 area (m²)": None if area is None else round(area, 1),
        }
        if analytical:
            try:
                ref = reference(c)
                ideal = (
                    closed_area(np.array(ref.isochrone(t)).T)
                    if c.unconfined
                    else c.q * t / (c.b * c.porosity)
                )
            except ValueError:
                ideal = None
            row["Reference (m²)"] = round(ideal, 1) if ideal else None
            row["Area Δ (%)"] = round(100 * (area / ideal - 1), 3) if area and ideal else None
            if not c.unconfined:
                row["Swept volume Δ (%)"] = (
                    round(100 * ((area - c.dx**2) / ideal - 1), 3) if area and ideal else None
                )
        rows.append(row)
    return rows


def _reference_details(r):
    c = r.c
    ref = reference(c)
    a, b, d = st.columns(3)
    a.metric("Far-upstream width", f"{ref.width:,.2f} m")
    b.metric("Width at the well", f"{ref.width / 2:,.2f} m")
    d.metric("Stagnation distance", f"{ref.stagnation:,.2f} m")
    st.caption(
        f"Grubb (1993) · discharge per unit width {ref.flux:.4g} m²/d · stagnation point at x = {c.wx + ref.stagnation:,.2f} m, y = {c.wy:,.2f} m."
    )
    rows = []
    if (dist := stagnation(r)) is not None:
        rows.append(("Downstream stagnation distance", dist, ref.stagnation))
    edges = extremal_paths(r)
    if edges:
        upstream = c.wx - c.dx
        y = ref.envelope(upstream)[1][0]
        rows.append((f"Width at x = {c.dx:.2f} m", abs(edges[1][-1, 1] - edges[0][-1, 1]), 2 * y))
    if rows:
        _table(
            [
                {
                    "Quantity": k,
                    "Numerical (m)": round(n, 2),
                    "Analytical (m)": round(v, 2),
                    "Δ (%)": round(100 * (n / v - 1), 2),
                }
                for k, n, v in rows
            ]
        )
        st.caption(
            "The numerical width uses the extreme path endpoints at the inner face of the left specified-head column. The finite-width comparison uses the same x. The head saddle uses a quadratic fit along the symmetry axis when resolved."
        )
    if c.unconfined:
        st.info(
            f"Unconfined time curves use semi-analytical Dupuit integration to a 0.10 m radius. The well potential is zero at r₀ = {ref.datum_radius:.1f} m. Holding the mean boundary head equal to the former confined thickness preserves regional discharge and therefore the analytical divide."
        )
    else:
        st.caption(
            "The Bear & Jacobs (1965) isochrones represent a point sink in an infinite confined aquifer."
        )


def _initial(key, default):
    """Use one source of truth for display settings across page switches."""
    st.session_state.setdefault(key, default)
    return key


def capture(r, id, *, previous=False):
    c = r.c
    opt = fig.View()
    left, middle, right = st.columns([1, 1.15, 1.12], vertical_alignment="bottom")
    with left:
        opt.extent = st.selectbox(
            "Map extent",
            ["Capture zone", "Travel times", "Whole domain", "Well cell"]
            if c.wells
            else ["Whole domain"],
            key="map_extent" if c.wells else "flow_extent",
            disabled=not c.wells,
        )
    with middle:
        mode = st.selectbox(
            "Head and K display",
            [
                "Head fill + contours",
                "Head fill",
                "Head contours",
                "Conductivity + head contours",
                "Conductivity",
                "No background",
            ],
            key="map_fill",
        )
        opt.fill = (
            "Head"
            if mode.startswith("Head fill")
            else "Conductivity"
            if mode.startswith("Conductivity")
            else "None"
        )
        opt.contours = "contours" in mode
    with right:
        if c.simple:
            with st.container(key="analytic_panel"):
                opt.analytical = st.toggle("Show analytical solution", key=f"analytic_{id}")
        else:
            with st.container(key="reference_note"):
                st.caption("Analytical overlay requires one well, uniform K, no RIV.")
    with panel(
        "result_settings_panel", "Pathlines, travel times & grid" if c.wells else "Contours & grid"
    ):
        a, b, d = st.columns(3)
        opt.grid = d.toggle("Model grid", key="grid")
        opt.intervals = a.slider("Target contour count", 4, 30, key=_initial("intervals", 12))
        if c.wells:
            opt.paths = a.toggle("Backward paths", key=_initial("paths", True))
            opt.divide = c.simple and a.toggle(
                "Outer paths & saddle",
                key=_initial("outer", True),
                help="The head saddle requires a well on the middle row and sufficient resolution.",
            )
            opt.fronts = b.toggle("MODPATH isochrones", key=_initial("iso", True))
            opt.dots = b.toggle("Particle positions", False, key="dots")
            opt.traces = d.selectbox(
                "Maximum paths per well",
                [16, 32, 48, 64, 128, 256, 512, 1024],
                key=_initial("traces", 48),
            )
            if opt.analytical:
                opt.analytical_divide = a.checkbox(
                    "Capture divide & stagnation", key=_initial("ref_divide", True)
                )
                opt.analytical_times = b.checkbox(
                    "Travel-time reference", key=_initial("ref_times", True)
                )
            opt.times = tuple(
                st.multiselect(
                    "Travel times on map (d)",
                    list(c.days),
                    format_func=lambda t: f"{t:g}",
                    key=_initial(f"times_{id}", list(c.days)),
                )
            )
            st.caption(
                "To add a travel time, change the days in Flow & tracking and rerun. MODPATH saves exact positions at those times."
            )
        else:
            opt.paths = opt.divide = opt.fronts = opt.dots = False
    if opt.analytical and opt.analytical_times:
        for t in c.days:
            try:
                reference(c).isochrone(t)
            except ValueError as exc:
                st.warning(str(exc))
                opt.analytical_times = False
                break
    follow = False
    if len(r.tracks) > 1:
        focus, action = st.columns([1, 2], vertical_alignment="center")
        choice = focus.selectbox(
            "Show tracks from",
            ["All wells"] + [f"W{i + 1}" for i in range(len(r.tracks))],
            key=f"focus_{id}",
        )
        if choice != "All wells":
            opt.well_index = int(choice[1:]) - 1
        follow = action.toggle("Follow particles backward in time", key=f"follow_{id}")
    elif r.tracks:
        follow = st.toggle("Follow particles backward in time", key=f"follow_{id}")
    else:
        st.caption(
            "Pumping is off. This run contains steady heads and a water budget. No particles were released."
        )
    if follow:
        opt.elapsed = st.slider(
            "Elapsed travel time (d)",
            0,
            max(2, int(max(c.days))),
            key=_initial(f"elapsed_{id}", min(50, int(max(c.days)))),
        )
        groups = [p for i, p in enumerate(r.tracks) if opt.well_index in (None, i)]
        active = sum(np.isfinite(p.points(opt.elapsed)).all(axis=1).sum() for p in groups)
        st.caption(
            f"{active} of {sum(len(p.paths) for p in groups)} particles still active. Dots use MODPATH output at the requested times and linear interpolation between pathline records at other times. Paths end when they reach a source."
        )
    timed = _timed(r, c.days, opt.analytical and opt.analytical_times, opt.well_index)
    if any(row["Contour"] != "Closed" for row in timed):
        st.info(
            "Some time contours are incomplete. A path may end early, releases may diverge, or only part of the well cell may receive flow. Use Particle positions to inspect gaps."
        )
    title = (
        f"{c.aquifer}   ·   {K_TYPES[c.field]}"
        + (" + river" if c.river else "")
        + f"   ·   {c.n} × {c.n}"
    )
    if not r.tracks:
        title += "   ·   Pumping off"
    elif len(r.tracks) > 1:
        title += (
            f"   ·   {len(r.tracks)} wells"
            if opt.well_index is None
            else f"   ·   W{opt.well_index + 1} tracks"
        )
    if opt.elapsed is not None:
        title += f"   ·   {opt.elapsed} d backward"
    show(fig.plan(r, opt, title), "capture_" + str(id), previous=previous)
    if not r.tracks:
        return
    if len(r.tracks) > 1:
        st.markdown("#### Active wells")
        _table(
            [
                {
                    "Well": f"W{j}",
                    "Cell x (m)": round(x, 2),
                    "Cell y (m)": round(y, 2),
                    "Q (m³/d)": c.q,
                    "Head (m)": round(head, 4),
                    "Particles": len(p.paths),
                }
                for j, ((x, y), head, p) in enumerate(zip(c.centres, r.well_heads, r.tracks), 1)
            ]
        )
        st.caption(
            "Choose Travel times or Well cell to zoom in on the selected well. All wells contribute to the head field and budget."
        )
    if not extremal_paths(r):
        st.caption(
            "The paths sample capture. The outer envelope is omitted where particles can come from different sources or the flow field is complex."
        )
    if opt.analytical:
        st.markdown("#### Capture geometry")
        _reference_details(r)
    st.markdown("#### Travel times")
    _table(timed)


def _endpoint_note(r, well_index=None):
    if not r.tracks:
        return
    for i, p in enumerate(r.tracks):
        if well_index not in (None, i):
            continue
        name = f" · W{i + 1}" if len(r.tracks) > 1 else ""
        counts = Counter(p.sources)
        st.markdown(
            f"**Backward endpoints{name}**  ·  "
            + "  ·  ".join(f"{key} {n}" for key, n in counts.items())
        )
    st.caption(
        "These are counts of mid-depth particles. Use the water budget for flow rates. A river can exchange water above the sampled paths."
    )


def budget(runs, *, previous=False):
    show(fig.budget_plot(runs), "water_budget", previous=previous)
    st.caption(
        "IN adds water to the aquifer. OUT removes water. The chart plots OUT below zero and labels both rates as magnitudes."
    )
    rows = []
    for i, r in enumerate(runs):
        for name, (inflow, outflow) in list(r.budget.items()) + [("Total", r.totals)]:
            row = {
                "Boundary": name,
                "IN (m³/d)": round(inflow, 4),
                "OUT (m³/d)": round(outflow, 4),
                "Net (m³/d)": round(inflow - outflow, 5),
                "Net (mm/yr)": round((inflow - outflow) * 365000 / r.c.size**2, 4),
            }
            if len(runs) > 1:
                row = {"Run": "AB"[i], **row}
            rows.append(row)
    _table(rows)
    st.caption(
        "Net = IN − OUT. Equivalent depth uses the full model area and 365 days. Discrepancy is 100 × (IN − OUT) divided by the mean of IN and OUT."
    )
    if len(runs) == 1:
        _endpoint_note(runs[0])
        if runs[0].c.river:
            st.info(
                "RIV inflow is leakage from the river into the aquifer. RIV outflow is groundwater discharge to the river. Simultaneous gains and losses can occur along one reach."
            )


def _overview(r):
    c = r.c
    return {
        "Engine": ENGINES[c.engine],
        "Aquifer": c.aquifer,
        "Domain (m)": f"{c.size:g} × {c.size:g}",
        "Grid": f"{c.n} × {c.n}",
        "Cell width (m)": f"{c.dx:.3f}",
        "Layer top (m)": f"{c.top:g}",
        "Specified heads, left / right (m)": f"{c.h_left:.4f} / {c.h_right:.4f}",
        "Gradient": f"{c.gradient:.4f}",
        "K field": K_TYPES[c.field],
        "Random seed": str(c.seed) if c.field in ("random", "cellwise") else "—",
        "Cell K variation": f"±{c.cell_variation:g}%" if c.field == "cellwise" else "—",
        "K block size (m)": f"{c.block_x:g} × {c.block_y:g}" if c.field == "random" else "—",
        "Cell K, min / max (m/s)": f"{r.hk.min() / SECONDS:.3g} / {r.hk.max() / SECONDS:.3g}",
        "Effective porosity": f"{c.porosity:g}",
        "Active wells": str(len(c.wells)),
        "Abstraction per well (m³/d)": f"{c.q:g}" if c.wells else "Off",
        "Total abstraction (m³/d)": f"{c.total_q:g}",
        "Well centres (m)": " · ".join(
            f"W{i} ({x:.2f}, {y:.2f})" for i, (x, y) in enumerate(c.centres, 1)
        )
        or "—",
        "River stage / bed (m)": f"{c.river_stage:.2f} / {c.river_bed:.2f}" if c.river else "Off",
        "Well-cell heads (m)": " · ".join(f"W{i} {h:.5f}" for i, h in enumerate(r.well_heads, 1))
        or "—",
        "Budget discrepancy (%)": f"{r.error:+.4g}",
        "MODFLOW / MODPATH (s)": f"{r.elapsed[0]:.2f} / {r.elapsed[1]:.2f}"
        if r.tracks
        else f"{r.elapsed[0]:.2f} / —",
        "Travel times (d)": ", ".join(f"{t:g}" for t in c.days) if r.tracks else "—",
    }


def compare(history, cfg):
    if len(history) < 2:
        _previous_results(cfg, history, tuple(history))
        st.info(
            "Run a second configuration to compare two scenarios. The first run remains available as reference A."
        )
        return
    ids = list(history)
    left, right = st.columns(2)
    if st.session_state.get("ref_pick") not in ids:
        st.session_state.ref_pick = ids[0]
    aid = left.selectbox("A · Reference", ids, format_func=lambda i: history[i][0], key="ref_pick")
    others = [i for i in ids if i != aid]
    if st.session_state.get("cmp_pick") not in others:
        st.session_state.cmp_pick = others[-1]
    bid = right.selectbox(
        "B · Comparison", others, format_func=lambda i: history[i][0], key="cmp_pick"
    )
    a, b = history[aid][1], history[bid][1]
    previous = _previous_results(cfg, history, (aid, bid))
    for name, r in zip("AB", [a, b]):
        for msg in r.warnings:
            st.warning(f"{name} · {msg}")
    if a.c.size != b.c.size:
        st.info("The maps share a lower-left origin. Head differences use the common area only.")
    if a.c.unconfined != b.c.unconfined:
        st.info(
            "The confined setup adds 10 m of pressure head above the layer top at the mean boundary level. Check the specified heads before interpreting absolute differences."
        )
    both_active = bool(a.tracks and b.tracks)
    if both_active and (
        len(a.tracks) != len(b.tracks) or not np.allclose(a.c.centres, b.c.centres)
    ):
        st.caption("Well layouts differ. The maps preserve the actual cell centres in each run.")
    choices = ["Head maps", "Head difference", "Water budgets"]
    if both_active:
        choices.insert(0, "Pathlines & times")
    else:
        st.caption("Pathline comparison requires pumping in both runs.")
    choice = st.radio(
        "Comparison view",
        choices,
        horizontal=True,
        key="comparison_mode" if both_active else "comparison_flow_mode",
    )
    if choice == "Water budgets":
        budget([a, b], previous=previous)
    else:
        extent = (
            st.selectbox(
                "Comparison extent",
                ["Capture zone", "Travel times", "Whole domain", "Well cell"],
                key=_initial(
                    "comparison_extent", "Whole domain" if "Head" in choice else "Capture zone"
                ),
            )
            if both_active
            else "Whole domain"
        )
        if choice == "Pathlines & times":
            paths = st.toggle("Include backward paths", key=_initial("cmp_paths", True))
            show(
                fig.compare_tracks(a, b, extent, 24 if paths else 0),
                "comparison_tracks",
                previous=previous,
            )
            st.caption(
                "Solid lines show A. Dashed lines show B. Time colours are identical across runs. A missing segment indicates a gap between sampled paths."
            )
            _table(
                [
                    {"Run": name, **row}
                    for name, r in zip("AB", [a, b])
                    for row in _timed(r, r.c.days)
                ]
            )
        elif choice == "Head maps":
            scale = min(a.heads.min(), b.heads.min()), max(a.heads.max(), b.heads.max())
            limits = fig.bounds([a, b], extent)
            opt = fig.View(extent=extent, paths=False, fronts=False, divide=False)
            for box, name, r in zip(st.columns(2), ["A · Reference", "B · Comparison"], [a, b]):
                with box:
                    show(
                        fig.plan(r, opt, name, limits, scale),
                        "head_" + name[0],
                        False,
                        previous=previous,
                    )
            st.caption(
                "Shared coordinates and head colour scale. Each grid retains its original cell-centred heads."
            )
        else:
            d = difference(a, b)
            left, right = st.columns(2)
            left.metric("Mean B − A", f"{np.nanmean(d):+.5g} m")
            right.metric("Maximum |B − A|", f"{np.nanmax(abs(d)):.5g} m")
            show(fig.head_difference(a, b, extent), "head_difference", previous=previous)
            st.caption(
                "B is bilinearly interpolated to A cell centres only where both grids supply data. No extrapolation. Summary statistics use all common centres. Near-well discrepancies are sensitive to cell size and position."
            )
    st.markdown("#### Scenario settings & checks")
    st.dataframe(
        pd.DataFrame({"A · Reference": _overview(a), "B · Comparison": _overview(b)}),
        width="stretch",
    )


def _discard(id):
    s = st.session_state
    s.history.pop(id, None)
    s.pop("bundle", None)
    s.pop("selected_run", None)


def display(cfg):
    s = st.session_state
    # Keep display settings when switching between result sections.
    for key in list(s):
        if key in {
            "map_extent",
            "map_fill",
            "paths",
            "outer",
            "iso",
            "dots",
            "grid",
            "traces",
            "intervals",
            "ref_divide",
            "ref_times",
            "selected_run",
            "ref_pick",
            "cmp_pick",
            "comparison_mode",
            "comparison_flow_mode",
            "comparison_extent",
            "cmp_paths",
        } or key.startswith(("focus_", "analytic_", "times_", "follow_", "elapsed_")):
            s[key] = s[key]
    h = s.history
    if not h:
        return
    st.subheader("Results & comparison", divider="orange")
    current = navigation()
    if current == "observations":
        compare(h, cfg)
        return
    if s.get("selected_run") not in h:
        s.selected_run = list(h)[-1]
    a, b = st.columns([2.5, 1.1], vertical_alignment="bottom")
    id = a.selectbox("Displayed run", list(h), format_func=lambda i: h[i][0], key="selected_run")
    name, r = h[id]
    b.button("Load run settings", on_click=_load, args=(r.c,), width="stretch")
    previous = _previous_results(cfg, h, (id,))
    _diagnostics(r)
    if current == "plume":
        capture(r, id, previous=previous)
    if current == "mass":
        budget([r], previous=previous)
    if current == "export":
        st.dataframe(pd.DataFrame({"Value": _overview(r)}), width="stretch")
        include = r.c.simple and st.checkbox(
            "Include analytical curves", False, key=f"export_ref_{id}"
        )
        info = (
            "The ZIP contains run settings, native input files, grid heads and K, and budget rates."
        )
        if r.c.river:
            info += " The river table gives calculated exchange per cell."
        if r.tracks:
            info += " Well IDs link the wells, paths, endpoints and timed positions."
        st.caption(info + " Coordinates use metres from the lower left.")
        if st.button("Prepare data ZIP", type="primary"):
            with st.spinner("Writing the tables and model inputs…"):
                s.bundle = (id, include, export(r, include))
        if s.get("bundle", (None, None))[:2] == (id, include):
            st.download_button(
                "Download run ZIP",
                s.bundle[2],
                f"pumping_run_{id:02d}.zip",
                "application/zip",
                on_click="ignore",
            )
        with st.expander("**Manage saved runs**"):
            st.caption(
                "Completed runs are held in this browser session. Download data before leaving or removing a run."
            )
            st.button("Remove displayed run", on_click=_discard, args=(id,))
