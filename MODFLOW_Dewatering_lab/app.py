"""MWW01 • a two-step steady dewatering exercise using independent MF6 decks."""

import io
import threading
from dataclasses import replace

import numpy as np
import pandas as pd
import streamlit as st

from .exports import archive, well_frame
from .figures import elevation_profile, plan, section
from .labels import ERRORS
from .model import (
    EXERCISE,
    VERSION,
    Grid,
    Problem,
    analytical,
    diagnostics,
    layout,
    polygon,
    preset,
    solve,
    tune,
)
from .point_editor import edit_pit, edit_wells

st.set_page_config(page_title="MWW01 · Dewatering Lab", page_icon="💧", layout="wide")
st.markdown(
    """<style>
.block-container {max-width:1130px;padding-top:3rem;padding-bottom:3rem}
h1,h2,h3{letter-spacing:-.025em}
[data-testid="stMetricValue"] {font-size:clamp(1.05rem,2.4vw,1.58rem);font-variant-numeric:tabular-nums}
[data-testid="stMetricLabel"] p {font-size:.87rem;font-weight:550}
[data-testid="stExpander"] summary p {font-weight:600}
[data-testid="stCaptionContainer"] p{line-height:1.48}
</style>""",
    unsafe_allow_html=True,
)

ss = st.session_state
ss.setdefault("epoch", 0)
ss.setdefault("history", [])
ss.setdefault("step", 1)
ss.setdefault("inputs", {})
ss.setdefault("shapes", {})
ss.setdefault("drawing_rev", 0)
ss.setdefault("layout_rev", 0)
ss.setdefault("count_rev", 0)
ss.setdefault("n", 7)


def t(en, de):
    return de if lang == "de" else en


def fmt(v, unit="", digits=2):
    if v is None or not np.isfinite(v):
        return "—"
    s = f"{v:.{digits}f}"
    return (s.replace(".", ",") if lang == "de" else s) + (" " + unit if unit else "")


def problem(exc):
    st.error(t(*ERRORS[exc.args[0]]))
    if len(exc.args) > 1:
        with st.expander(t("Run log", "Rechenprotokoll")):
            st.code(exc.args[1])


def discard_design():
    for k in ("wells", "rates", "post", "pack", "custom", "arrangement", "pending_layout"):
        ss.pop(k, None)
    ss.layout_rev += 1
    ss.inputs = {k: v for k, v in ss.inputs.items() if not k.startswith("w_")}


def invalidate():
    ss.pop("pre", None)
    discard_design()
    ss.step = 1


def reset():
    invalidate()
    ss.inputs = {}
    ss.epoch += 1
    ss.shapes = {}
    ss.n = 7
    ss.drawing_rev += 1


def switch(step):
    ss.jump = True
    ss.step = step if step == 1 or ss.get("pre") else 1


def widget(name):
    """Use distinct keys for both languages. Model values outlive hidden widgets."""
    return f"{ss.epoch}_{name}_{lang}"


def choice(name, label, options, default, **kw):
    d = ss.inputs.get(name, default)
    if d not in options:
        d = default
    k = widget(name)
    if k in ss and ss[k] not in options:
        ss[k] = d
    value = st.selectbox(
        label, list(options), index=list(options).index(d), key=k, format_func=options.get, **kw
    )
    ss.inputs[name] = value
    return value


def num(name, label, initial, lo, hi, step, digits=2, **kw):
    initial = ss.inputs.get(name, initial)
    if digits == 0:
        value = st.number_input(label, int(lo), int(hi), int(initial), int(step), key=widget(name), **kw)
    else:
        value = st.number_input(
            label,
            float(lo),
            float(hi),
            float(initial),
            float(step),
            format=f"%.{digits}f",
            key=widget(name),
            **kw,
        )
    ss.inputs[name] = value
    return value


def flag(name, label, default=False, **kw):
    ss.inputs[name] = st.toggle(label, value=ss.inputs.get(name, default), key=widget(name), **kw)
    return ss.inputs[name]


def metrics(items):
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value, border=True)


@st.cache_resource
def lock():
    return threading.RLock()


def chart(fig, name, export=False, compact=False):
    png = io.BytesIO()
    with lock():
        fig.savefig(png, format="png", dpi=154, bbox_inches="tight", pad_inches=0.14)
    width = 80 if compact else ss.get("figure_width", 80)
    pad = (100 - width) / 2
    with st.columns([pad, width, pad], gap=None)[1]:
        st.image(png.getvalue(), width="stretch")
        if export:
            with st.container(horizontal=True):
                st.download_button(
                    "PNG", png.getvalue(), f"{name}.png", "image/png", key="png_" + name, on_click="ignore"
                )
                pdf = io.BytesIO()
                with lock():
                    fig.savefig(pdf, format="pdf", bbox_inches="tight", pad_inches=0.14, dpi=240)
                st.download_button(
                    "PDF",
                    pdf.getvalue(),
                    f"{name}.pdf",
                    "application/pdf",
                    key="pdf_" + name,
                    on_click="ignore",
                )
    fig.clear()


def balance(run, base=None):
    labels = {
        "WEST": t("West · CHD", "West · CHD"),
        "EAST": t("East · CHD", "Ost · CHD"),
        "PIT": t("Pit · CHD", "Baugrube · CHD"),
        "PUMPS": t("Wells · WEL", "Brunnen · WEL"),
    }
    rows = [[labels[k], max(0.0, a), max(0.0, b)] for k, (a, b) in run.budget.items()]
    rows.append([t("Total", "Summe"), *np.sum(list(run.budget.values()), axis=0)])
    st.dataframe(
        pd.DataFrame(rows, columns=[t("Boundary", "Randbedingung"), "IN [L/s]", "OUT [L/s]"]).round(5),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        t(
            "IN enters the aquifer. OUT leaves it. Balance error",
            "IN fließt in den Grundwasserleiter, OUT aus ihm heraus. Bilanzfehler",
        )
        + f"  {run.error:.2e} %"
    )
    if base:
        st.caption(
            t("Unpumped reference · west boundary net inflow", "Referenz ohne Entnahme · Nettozustrom West")
            + "  "
            + fmt(base.budget["WEST"][0] - base.budget["WEST"][1], "L/s", 4)
        )


def reference(c, points=None):
    with st.expander(
        t("Lecture comparison · analytical estimates", "Vergleich mit der Übung · analytische Abschätzungen")
    ):
        a = analytical(c, points)
        st.write(
            t(
                "The lecture assumes a homogeneous aquifer and radial supply at the empirical Sichardt radius. Here the west and east boundaries supply the model. The two estimates can differ substantially.",
                "Die Übung setzt einen homogenen Leiter mit radialem Zustrom an der empirischen Reichweite nach Sichardt voraus. Hier liefern die West- und Ostränder das Wasser. Die Ergebnisse können deutlich abweichen.",
            )
        )
        st.latex(r"R_S=3000\,s\sqrt{K},\qquad Q=\frac{\pi K(H_0^2-h_\mathrm{t}^2)}{\ln(R_S/r)}")
        st.caption(
            t(
                "H₀ and hₜ are saturated thicknesses above the local base at the pit centroid. Use m and m/s. For rectangles r = η b from the lecture chart, interpolated for aspect ratios 1–7 on the nominal well rectangle. For other shapes only the well-group comparison is shown in step 2.",
                "H₀ und hₜ sind gesättigte Mächtigkeiten über der lokalen Basis am Flächenschwerpunkt. Eingaben in m und m/s. Bei Rechtecken folgt r = η b aus dem Diagramm der Übung, interpoliert für Seitenverhältnisse 1–7 des Brunnenrechtecks. Für andere Formen wird nur die Brunnengruppe in Schritt 2 verglichen.",
            )
        )
        items = [("Rₛ", fmt(a["R"], "m")), (t("Equivalent well", "Ersatzbrunnen"), fmt(a["eq"], "L/s"))]
        if points is not None:
            items.append((t("Well group", "Brunnengruppe"), fmt(a["multi"], "L/s")))
        metrics(items)
        if points is None and a["eq"]:
            st.latex(
                r"q_F=\pi d\,(h_\mathrm{t}-3.5\,\mathrm{m})\sqrt{K}/15,\qquad n=\left\lceil1.10 Q/q_F\right\rceil"
            )
            st.write(
                t("Start-up allowance +10%", "Vorlaufzuschlag +10 %")
                + f"  ·  {fmt(1.1 * a['eq'], 'L/s')}   ·   "
                + t("Assumed capacity", "Geschätztes Fassungsvermögen")
                + f"  {fmt(a['cap'] or None, 'L/s')}   ·   n = {a['n'] or '—'}"
            )
            st.caption(
                t(
                    "The 3.5 m local drawdown and 0.60 m borehole diameter are exercise assumptions. The allowance is separate from the steady model.",
                    "Die Übung setzt 3,5 m lokale Absenkung und 0,60 m Bohrdurchmesser voraus. Der Zuschlag bleibt von der stationären Rechnung getrennt.",
                )
            )
        if points is not None:
            st.latex(r"\ln r_g(P)=\sum_i\frac{Q_i}{\sum_j Q_j}\ln r_i(P)")
            st.write(
                t(
                    "Forchheimer check at the perimeter point with the largest weighted geometric mean distance",
                    "Nachweis nach Forchheimer am Randpunkt mit dem größten gewichteten geometrischen Abstand",
                )
                + f"  ·  x = {fmt(a['critical'][0], 'm')}, y = {fmt(a['critical'][1], 'm')}, r = {fmt(a['gm'], 'm')}"
            )
            st.caption(
                t(
                    "Perimeter sampled at intervals ≤ 0.25 m. A dash indicates a radius outside the formula’s range.",
                    "Randabstände ≤ 0,25 m. Ein Strich kennzeichnet einen Radius außerhalb des Gültigkeitsbereichs.",
                )
            )
        st.caption("IGW · Walther & Reimann, Grundwasserbewirtschaftung §8.1.4 · GWBmC T10, 57–58, 69–71.")


def render_map(c, g, points, stage, run=None, base=None, ds=None):
    ispit = stage == "pit"
    zopts = {
        "site": t("Site", "Baustelle"),
        "pit": t("Pit", "Baugrube"),
        "full": t("Full domain", "Gesamtgebiet"),
    }
    fields = {
        "geometry": t("Plan view", "Lageplan"),
        "k": t("Hydraulic conductivity", "Leitfähigkeit"),
        "section": t("Vertical section", "Vertikalschnitt"),
    }
    if run:
        result = {"head": t("Hydraulic head", "Hydraulische Höhe")}
        if not ispit:
            result.update(
                top=t("Model top − water table", "Modelloberkante − GW-Stand"),
                depth=t("Ground or floor − water table", "Gelände bzw. Sohle − GW-Stand"),
                margin=t("Target − water table", "Absenkungsziel − GW-Stand"),
            )
        result["drawdown"] = t("Drawdown", "Absenkung")
        fields = {**result, **fields}
    tag = stage + ("_out" if run else "_in")
    left, mid, right = st.columns([1.7, 1, 0.6], vertical_alignment="bottom")
    preview = ispit and run is None
    with left:
        field = choice(
            tag + "_field",
            t("Preview", "Vorschau") if preview else t("View", "Darstellung"),
            fields,
            "head" if run else "geometry",
        )
    with mid:
        zoom = choice(tag + "_zoom", t("Extent", "Ausschnitt"), zopts, "full" if preview else "site")
    with right:
        grid = flag(tag + "_grid", t("Grid", "Netz"), disabled=field == "section")
    lev = 0
    if c.nlay > 1 and field in ("head", "drawdown", "k"):
        lev = choice(tag + "_layer", t("Layer", "Schicht"), {i: str(i + 1) for i in range(c.nlay)}, 0)
    if field == "section":
        left, right = st.columns(2)
        with left:
            along = choice(tag + "_dir", t("Section along", "Schnittrichtung"), {"x": "x", "y": "y"}, "x")
        coord = ds["critical"] if ds else g.poly.representative_point().coords[0]
        with right:
            val = coord[1 if along == "x" else 0]
            cut = choice(
                tag + "_cut",
                t("Cut location", "Schnittlage"),
                {
                    "auto": t(
                        "Critical cell" if ds else "Through pit",
                        "Kritische Zelle" if ds else "Durch die Baugrube",
                    ),
                    "manual": t("Set coordinate", "Koordinate eingeben"),
                },
                "auto",
            )
            if cut == "manual":
                span = (c.ly if along == "x" else c.lx) / 2
                val = num(
                    f"{tag}_pos_{along}_{span:g}",
                    ("y" if along == "x" else "x") + " [m]",
                    val,
                    -span,
                    span,
                    0.5,
                )
        with lock():
            fig = section(
                c, g, points, lang, run.heads if run else None, base.heads if base else None, along, val, zoom
            )
        st.caption(
            t(
                "The floor is a check surface. Only wells in the selected row or column are marked. The dashed profile before calculation is the imposed regional plane.",
                "Die Sohle ist die Prüffläche. Markiert sind Brunnen der Schnittzeile oder -spalte. Vor der Berechnung zeigt die gestrichelte Linie das regionale Vorgabegefälle.",
            )
        )
    else:
        values = {"geometry": None, "k": g.k[lev]}
        if run:
            values.update(head=run.heads[lev], drawdown=base.heads[lev] - run.heads[lev])
            if ds:
                values.update(top=ds["top"], depth=ds["depth"], margin=ds["margin"])
        mark = ds["critical"] if ds and field not in ("k", "geometry") and lev == 0 else None
        with lock():
            fig = plan(c, g, points, lang, field, values[field], zoom, grid, mark, lev, stage=stage)
        if field == "margin":
            st.caption(
                t(
                    "Red means the water table is above target. Blue shows additional clearance. The cross marks the highest pit water table.",
                    "Rot zeigt einen zu hohen Grundwasserstand, Blau die zusätzliche Reserve. Das Kreuz markiert den höchsten Grundwasserstand in der Baugrube.",
                )
            )
        elif field == "top":
            st.caption(
                t(
                    "Depth below the original model top, including inside the pit.",
                    "Abstand zur ursprünglichen Modelloberkante, auch in der Baugrube.",
                )
            )
        elif field == "depth":
            st.caption(
                t(
                    "Inside the pit the floor replaces terrain. Negative values mean water above the reference surface. The colour scale is logarithmic beyond ±0.5 m.",
                    "In der Baugrube ersetzt die Sohle das Gelände. Negative Werte bedeuten Wasser über der Bezugsfläche. Farbskala außerhalb ±0,5 m logarithmisch.",
                )
            )
        elif field == "head" and lev:
            st.caption(
                t(
                    "This is the piezometric head of the deeper layer. All floor checks use the upper water table.",
                    "Druckhöhe der tieferen Schicht. Maßgebend für die Sohlprüfung ist der obere Grundwasserstand.",
                )
            )
    chart(fig, tag + "_" + field, run is not None)


def settings():
    with st.expander(t("Excavation and target", "Baugrube und Absenkungsziel"), expanded=True):
        l, m, r = st.columns([1.2, 1, 1])
        with l:
            mode = choice(
                "shape",
                t("Pit outline", "Grundriss"),
                {
                    "exercise": t("IGW · 71 × 33.5 m", "IGW · 71 × 33,5 m"),
                    "rectangle": t("Draw a rectangle", "Rechteck zeichnen"),
                    "polygon": t("Draw a polygon", "Polygon zeichnen"),
                    "size": t("Enter dimensions", "Maße eingeben"),
                },
                "exercise",
            )
        with m:
            floor = num("floor", t("Floor elevation [m]", "Sohlhöhe [m]"), 8.0, -1000.0, 9000.0, 0.1)
        with r:
            target = num("target", t("Target head [m]", "Zielwasserstand [m]"), 7.5, -1000.0, 9000.0, 0.1)
        l, m, r = st.columns([1.2, 1, 1])
        with l:
            terrain = num("ground", t("Model top [m]", "Modelloberkante [m]"), 13.5, -1000.0, 9000.0, 0.1)
        with m:
            bottom = num(
                "bottom",
                t("Base at model centre [m]", "Basis im Modellzentrum [m]"),
                0.0,
                -1000.0,
                9000.0,
                0.1,
                help=t(
                    "For a sloping aquifer this is the elevation at x = 0. The diagram shows the local base at the pit.",
                    "Bei geneigter Basis gilt diese Höhe bei x = 0. Die Skizze zeigt die lokale Basis an der Baugrube.",
                ),
            )
        with r:
            h0 = num(
                "initial",
                t("Initial head at pit [m]", "Ausgangsstand an der Baugrube [m]"),
                12.5,
                -1000.0,
                9000.0,
                0.1,
                help=t(
                    "Estimated water table before pumping, referenced to the area centroid of the pit. Use one elevation datum for all levels.",
                    "Geschätzter Grundwasserstand ohne Entnahme am Flächenschwerpunkt der Baugrube. Für alle Höhen gilt dasselbe Bezugssystem.",
                ),
            )
        st.caption(
            t("Required drawdown", "Erforderliche Absenkung")
            + f"  **{fmt(h0 - target, 'm')}**    ·    "
            + t("Required clearance below floor", "Mindestabstand unter Sohle")
            + f"  **{fmt(floor - target, 'm')}**"
        )
        profile_slot = st.container()
        vertices = EXERCISE
        if mode == "size":
            l, m = st.columns(2)
            with l:
                byarea = flag("area_on", t("Use area and aspect ratio", "Fläche und Seitenverhältnis vorgeben"))
            if byarea:
                with l:
                    area = num("area", t("Area [m²]", "Fläche [m²]"), 2378.5, 20, 6000000, 50)
                with m:
                    ratio = num("ratio", t("Length / width", "Länge / Breite"), 71 / 33.5, 0.1, 10, 0.1, 5)
                a, b = (area * ratio) ** 0.5 / 2, (area / ratio) ** 0.5 / 2
            else:
                with l:
                    a = num("length", t("Length [m]", "Länge [m]"), 71, 4, 2800, 1) / 2
                with m:
                    b = num("width", t("Width [m]", "Breite [m]"), 33.5, 4, 2050, 1) / 2
            vertices = ((-a, b), (a, b), (a, -b), (-a, -b))
        elif mode != "exercise":
            vertices = ss.shapes.get(mode, ())
            drawing_slot = st.container()
    with st.expander(t("Aquifer and regional flow", "Grundwasserleiter und Grundströmung"), expanded=False):
        presets = {
            "lecture": t("Homogeneous sand", "Homogener Sand"),
            "gravel": t("Three layers · basal gravel", "Drei Schichten · Basiskies"),
            "block": t("Low-K block", "Gering durchlässiger Block"),
            "channel": t("Gravel channel", "Kiesrinne"),
            "slope": t("Sloping base", "Geneigte Basis"),
        }
        left, mid, right = st.columns([1.35, 1, 1])
        with left:
            geology = choice("geology", t("Hydrogeology", "Hydrogeologie"), presets, "lecture")
        with mid:
            k = num("k", t("Sand K [m/s]", "K des Sandes [m/s]"), 0.0005, 0.000001, 0.02, 0.00005, 6)
        with right:
            grad = num(
                "gradient",
                t("Gradient to the east [–]", "Gefälle nach Osten [–]"),
                0.0001,
                -0.002,
                0.002,
                0.00005,
                5,
            )
        info = {
            "lecture": t(
                "One unconfined layer with a horizontal base.",
                "Eine ungespannte Schicht mit horizontaler Basis.",
            ),
            "gravel": t(
                "The lowest of three layers has 5 times the sand K. Vertical K is 30% of horizontal K.",
                "In der tiefsten der drei Schichten gilt der fünffache K-Wert. Vertikal gelten 30 % des horizontalen K-Werts.",
            ),
            "block": t(
                "A 42 × 36 m block overlaps the western pit margin. Its K is 35% of the sand K.",
                "Ein 42 × 36 m großer Block überlagert den westlichen Bereich. Sein K beträgt 35 % des Sandwertes.",
            ),
            "channel": t(
                "A diagonal gravel channel crosses the site with four times the sand K.",
                "Eine diagonale Kiesrinne quert den Standort mit dem vierfachen K-Wert.",
            ),
            "slope": t(
                f"The base rises from {fmt(bottom - 3, 'm')} in the west to {fmt(bottom + 3, 'm')} in the east.",
                f"Die Basis steigt von {fmt(bottom - 3, 'm')} im Westen auf {fmt(bottom + 3, 'm')} im Osten an.",
            ),
        }
        st.info(info[geology])
        base = preset(geology)
        a, b, d = st.columns(3)
        with a:
            domain = choice(
                "domain",
                t("Domain [m]", "Modellgebiet [m]"),
                {1000: "1 000 × 750", 2000: "2 000 × 1 500", 3000: "3 000 × 2 250"},
                2000,
            )
        with b:
            dx = choice(
                "dx",
                t("Cell size near pit [m]", "Zellweite an der Baugrube [m]"),
                {10.0: "10.0", 5.0: "5.0", 2.0: "2.0", 1.0: "1.0", 0.5: "0.5"},
                1.0,
            )
        with d:
            solver = choice(
                "solver", t("Solution", "Lösungsverfahren"), {"picard": "Picard", "newton": "Newton"}, "picard"
            )
        head_slot = st.container()
        if flag("obs", t("Additional observation point", "Zusätzliche Messstelle")):
            l, r = st.columns(2)
            with l:
                ox = num("ox", "x [m]", 0.0, -1350, 1350, 5)
            with r:
                oy = num("oy", "y [m]", 40.0, -1012.5, 1012.5, 5)
            base = replace(base, observe=True, obs_x=ox, obs_y=oy)
    if mode in ("rectangle", "polygon"):
        with drawing_slot:
            draft = edit_pit(vertices, mode, lang, f"draw_{mode}_{ss.drawing_rev}", lx=domain, ly=domain * 0.75)
            if draft is not None:
                try:
                    polygon(draft)
                except Problem as exc:
                    problem(exc)
                else:
                    ss.shapes[mode] = tuple(map(tuple, draft))
                    ss.drawing_rev += 1
                    invalidate()
                    st.rerun()
            if vertices:
                st.caption(
                    t(
                        "Calculations use the last applied outline.",
                        "Berechnet wird der zuletzt übernommene Umriss.",
                    )
                    + "  ·  "
                    + fmt(polygon(vertices).area, "m²", 1)
                )
    c = replace(
        base,
        vertices=vertices or EXERCISE,
        h0=h0,
        water_depth=terrain - h0,
        base_z=bottom,
        depth=terrain - floor,
        clearance=floor - target,
        gradient=grad,
        k=k,
        lx=domain,
        ly=domain * 0.75,
        dx=dx,
        solver=solver,
    )
    with profile_slot:
        # Keep the levels visible while drawing, even when no polygon has been applied yet.
        if c.ground > max(c.floor, c.h0) and c.h0 > c.target > c.pit_base and c.floor >= c.target:
            with lock():
                fig = elevation_profile(c, lang)
            chart(fig, "elevations", compact=True)
            if not vertices and c.tilt:
                st.caption(
                    t(
                        "Until a pit is applied, the sketch uses the model centre.",
                        "Bis zur Übernahme des Umrisses gilt die Basis im Modellzentrum.",
                    )
                )
    if not vertices:
        return None
    with head_slot:
        st.caption(
            t(
                "The regional gradient sets the west and east boundary heads. The estimated water table passes through the pit centroid at",
                "Das Gefälle bestimmt die Festpotenziale im Westen und Osten. Der geschätzte Grundwasserstand am Flächenschwerpunkt beträgt",
            )
            + " **"
            + fmt(c.h0, "m")
            + "**   ·   "
            + f"x = {fmt(polygon(vertices).centroid.x, 'm')}"
        )
    return c


def first():
    c = settings()
    if not c:
        invalidate()
        st.info(
            t(
                "Finish the drawing with Apply pit to build the model.",
                "Den Umriss mit „Baugrube übernehmen“ bestätigen.",
            )
        )
        return
    if ss.get("pre") and ss.pre[0] != c:
        invalidate()
        st.info(
            t(
                "The model changed. Recalculate inflow before returning to the wells.",
                "Das Modell wurde geändert. Berechnen Sie den Andrang vor dem nächsten Brunnenlauf neu.",
            )
        )
    try:
        g = Grid(c)
    except Problem as e:
        invalidate()
        problem(e)
        return
    st.subheader(t("Model preview", "Modellvorschau"), divider="blue")
    st.caption(
        t("Unconfined", "Ungespannt")
        + f"  ·  {c.lx:g} × {c.ly:g} m  ·  "
        + t("West CHD", "CHD West")
        + f"  **{fmt(g.bhead[0, 0], 'm', 3)}**   ·   "
        + t("East CHD", "CHD Ost")
        + f"  **{fmt(g.bhead[0, -1], 'm', 3)}**"
    )

    exact, area = g.poly.area, g.area[g.pit].sum()
    st.caption(
        t("Pit area", "Baugrubenfläche")
        + f"  **{fmt(exact, 'm²', 1)}**   ·   "
        + t("In the grid", "Im Netz")
        + f"  {fmt(area, 'm²', 1)}  ({g.pit.sum()} "
        + t("cells", "Zellen")
        + ")"
    )
    if abs(area / exact - 1) > 0.02:
        st.warning(
            t(
                "The grid area differs from the outline by more than 2%. Check a finer grid.",
                "Die Rasterfläche weicht um mehr als 2 % ab. Prüfen Sie eine feinere Diskretisierung.",
            )
        )
    render_map(c, g, [], "pit")
    if st.button(
        t("Run MODFLOW 6 · Estimate pit inflow", "MODFLOW 6 starten · Wasserandrang berechnen"),
        type="primary",
        key="estimate",
        width="stretch",
    ):
        ss.pop("pre", None)
        discard_design()
        try:
            with st.spinner(
                t(
                    "Computing background flow and the pit water balance …",
                    "Grundströmung und Baugrubenbilanz werden berechnet …",
                )
            ):
                ss.pre = (c, solve(c, g, "base"), solve(c, g, "pit"))
        except Problem as exc:
            problem(exc)
    if not ss.get("pre"):
        reference(c)
        return
    _, base, pit = ss.pre
    st.subheader(t("Water balance and starting rates", "Wasserbilanz und Anfangsraten"), divider="blue")
    a, b = st.columns([1.45, 1])
    with a:
        balance(pit, base)
        obs = g.cell(*g.poly.centroid.coords[0])
        st.caption(
            t(
                "Unpumped MODFLOW head in the cell nearest the pit centroid",
                "MODFLOW-Ruhewasserstand in der Zelle am Flächenschwerpunkt",
            )
            + f"  **{fmt(base.heads[0][obs], 'm', 4)}**"
        )
    with b:
        n = st.number_input(t("Planned wells", "Geplante Brunnen"), 1, 40, ss.n, 1, key=widget("planned"))
        if ss.n != n:
            ss.n = n
            discard_design()
        st.latex(r"Q_\mathrm{well}=\frac{Q_\mathrm{pit,out}-Q_\mathrm{pit,in}}{n}")
        st.caption(
            t(
                "The well count only divides the estimate. Step 2 tests the drawdown.",
                "Die Brunnenzahl verteilt den Andrang. Der Absenkungsnachweis folgt in Schritt 2.",
            )
        )
    if pit.budget["PIT"][0] > 0.0001:
        st.warning(
            t(
                "Part of the pit CHD supplies the aquifer. Check the gross exchanges.",
                "Ein Teil des Baugruben-CHD speist den Grundwasserleiter. Prüfen Sie die Bruttoströme.",
            )
        )
    metrics(
        [
            (t("Pit inflow · net", "Nettoandrang"), fmt(pit.net, "L/s", 3)),
            (t("Daily volume", "Tagesmenge"), fmt(pit.net * 86.4, "m³/d", 1)),
            (t("Initial rate per well", "Anfangsrate je Brunnen"), fmt(pit.net / ss.n, "L/s", 4)),
        ]
    )
    st.button(
        t("Continue to well placement  →", "Weiter zur Brunnenanordnung  →"),
        on_click=switch,
        args=(2,),
        key="continue",
        width="stretch",
        type="primary",
    )
    render_map(c, g, [], "pit", pit, base)
    reference(c)


def set_positions(points, custom=True):
    ss.wells = [[float(x), float(y), 1.0] for x, y, _ in points]
    ss.rates = None
    ss.n = len(points)
    ss.custom = custom
    ss.layout_rev += 1
    ss.pop("post", None)
    ss.pop("pack", None)


def reset_shares():
    ss.rates = None
    ss.layout_rev += 1
    ss.pop("post", None)
    ss.pop("pack", None)


def well_inputs(c, g, pit):
    with st.expander(t("Well layout and discharge", "Brunnenanordnung und Entnahme"), expanded=True):
        l, m, r = st.columns(3)
        with l:
            n = st.number_input(
                t("Number of wells", "Brunnenzahl"), 1, 40, int(ss.n), 1, key=widget(f"n_{ss.count_rev}")
            )
        with m:
            offset = num("w_offset", t("Offset from pit [m]", "Abstand zur Baugrube [m]"), 2.0, 1.0, 15.0, 0.5)
        with r:
            method = choice(
                "w_method",
                t("Automatic layout", "Automatische Anordnung"),
                {
                    "uniform": t("Equal spacing", "Gleiche Abstände"),
                    "access": t("North side blocked", "Nordseite gesperrt"),
                    **(
                        {"lecture": t("Fig. 19 · seven wells", "Abb. 19 · sieben Brunnen")}
                        if c.vertices == EXERCISE and n == 7
                        else {}
                    ),
                },
                "uniform",
            )
        phase = 0.0
        screen = "all"
        with st.expander(t("Placement options and screens", "Anordnung und Filterstrecken")):
            l, r = st.columns(2)
            with l:
                phase = num(
                    "w_phase",
                    t("Shift in fractions of a spacing", "Versatz als Anteil des Abstandes"),
                    0.0,
                    0.0,
                    0.99,
                    0.05,
                    disabled=method != "uniform",
                )
            with r:
                screen = choice(
                    "w_screen",
                    t("Pumping layer", "Entnahmeschicht"),
                    {
                        "all": t("All · fixed transmissivity shares", "Alle · feste T-Anteile"),
                        "top": t("Uppermost only", "Nur oberste Schicht"),
                        "bottom": t("Deepest only", "Nur tiefste Schicht"),
                    },
                    "all",
                    disabled=c.nlay == 1,
                )
            st.caption(
                t(
                    "The screen option splits each well’s rate according to K × saturated thickness at the target. An individual layer can also take the entire rate.",
                    "Bei mehreren Schichten erfolgt die Aufteilung nach K × gesättigter Mächtigkeit beim Zielwasserstand. Alternativ ist eine einzelne Entnahmeschicht wählbar.",
                )
            )
        c = replace(c, offset=offset, screen=screen if c.nlay > 1 else "all", restricted=method == "access")
        config = (n, offset, method, phase)
        if ss.get("pending_layout") is not None:
            rows = ss.pop("pending_layout")
            set_positions(rows)
            ss.count_rev += 1
            ss.arrangement = (
                len(rows),
                offset,
                method if len(rows) == 7 or method != "lecture" else "uniform",
                phase,
            )
            st.rerun()
        if ss.get("arrangement") != config or not ss.get("wells"):
            set_positions(layout(c, n, method, phase), False)
            ss.arrangement = config
        if ss.custom:
            st.info(
                t(
                    "Individual positions are active. Changing the count, offset or automatic layout replaces them and restores equal shares.",
                    "Individuelle Positionen aktiv. Änderungen an Anzahl, Abstand oder automatischer Anordnung ersetzen diese und verteilen die Entnahme gleichmäßig.",
                )
            )
            if st.button(t("Restore automatic layout", "Automatische Anordnung wiederherstellen")):
                ss.pop("arrangement", None)
                st.rerun()
        elif method == "lecture":
            st.caption(
                t(
                    "Approximate locations from the exercise sketch. They differ from equal perimeter spacing.",
                    "Näherungsweise aus der Übungsskizze abgelesene Standorte mit ungleichen Abständen.",
                )
            )
        if flag("w_map", t("Place or move wells on the map", "Brunnen per Mausklick setzen oder verschieben")):
            st.caption(
                t(
                    "Apply wells commits the points and divides the pit inflow equally again.",
                    "„Brunnen übernehmen“ speichert die Punkte und verteilt den Andrang wieder gleichmäßig.",
                )
            )
            proposed = edit_wells(
                c.vertices, ss.wells, lang, f"editor_{ss.layout_rev}", c.restricted, lx=c.lx, ly=c.ly
            )
            if proposed is not None:
                try:
                    g.wells(c, proposed)
                except Problem as exc:
                    problem(exc)
                else:
                    ss.pending_layout = proposed
                    st.rerun()
        points = ss.wells
        try:
            g.wells(c, points)
        except Problem as exc:
            problem(exc)
            st.caption(
                t(
                    "Try fewer wells, a different offset or individual positions.",
                    "Weniger Brunnen, anderen Abstand oder individuelle Standorte testen.",
                )
            )
            return None
        share = pit.net / len(points)
        rev = ss.layout_rev
        left, right = st.columns([1.25, 1.3], vertical_alignment="bottom")
        with left:
            individual = flag(
                f"w_ind_{rev}", t("Set individual rates", "Einzelraten eingeben"), ss.get("rates") is not None
            )
        with right:
            if individual:
                st.caption(
                    t(
                        "Change the L/s column. Zero switches a well off.",
                        "Spalte L/s bearbeiten. Null schaltet einen Brunnen ab.",
                    )
                )
            else:
                common = num(
                    f"w_q_{rev}", t("Each well [L/s]", "Je Brunnen [L/s]"), share, 0.0, 100000.0, 0.1, 5
                )
        if individual:
            initial = ss.get("rates") or [share] * len(points)
            df = pd.DataFrame(
                [[f"W{i + 1:02}", x, y, float(initial[i])] for i, (x, y, _) in enumerate(points)],
                columns=["ID", "x [m]", "y [m]", "L/s"],
            )
            with st.form(key=f"rate_form{rev}"):
                data = st.data_editor(
                    df,
                    hide_index=True,
                    num_rows="fixed",
                    width="stretch",
                    disabled=["ID", "x [m]", "y [m]"],
                    column_config={
                        "x [m]": st.column_config.NumberColumn(format="%.2f"),
                        "y [m]": st.column_config.NumberColumn(format="%.2f"),
                        "L/s": st.column_config.NumberColumn(
                            min_value=0.0, max_value=100000.0, format="%.5f", required=True
                        ),
                    },
                    key=f"rates_table_{rev}",
                )
                if st.form_submit_button(t("Apply individual rates", "Einzelraten übernehmen")):
                    rates = data["L/s"].to_numpy(dtype=float)
                    if not np.isfinite(rates).all() or (rates < 0).any() or rates.sum() <= 0:
                        problem(Problem("weights"))
                        return None
                    ss.rates = rates.tolist()
                    ss.layout_rev += 1
                    st.rerun()
            rates = initial
            st.caption(
                t("Calculations use the last applied table.", "Berechnet wird die zuletzt übernommene Tabelle.")
            )
        else:
            rates = [common] * len(points)
        active = [[x, y, float(q)] for (x, y, _), q in zip(points, rates)]
        total = sum(rates)
        a, b = st.columns([2.2, 1], vertical_alignment="center")
        with a:
            st.write(
                t("Equal starting share", "Gleicher Anfangsanteil")
                + f" **{fmt(share, 'L/s', 4)}**  ·  "
                + t("Current total", "Aktuelle Summe")
                + f" **{fmt(total, 'L/s', 3)}**  ({fmt(total / pit.net * 100, '%', 1)})"
            )
        with b:
            st.button(
                t("Reset to equal shares", "Gleichmäßig verteilen"),
                key="equal",
                on_click=reset_shares,
                width="stretch",
            )
        if total <= 0:
            problem(Problem("rate"))
            return None
    return c, active, total


def three_dimensional_results(c, g, points, base, run):
    """Render only an already accepted result. All controls are display-only."""
    try:
        from .view3d import scene, standalone
    except ImportError:
        st.warning(
            t(
                "Install the supplied requirements to activate the 3D view. The plan view remains available.",
                "Installieren Sie die mitgelieferten Pakete für die 3D-Ansicht. Der Lageplan bleibt verfügbar.",
            )
        )
        return False

    a, b, d = st.columns([1.2, 1, 1.1])
    with a:
        field = choice(
            "three_field",
            t("3D surface", "3D-Oberfläche"),
            {"head": t("Water table", "Grundwasserstand"), "drawdown": t("Drawdown", "Absenkung")},
            "head",
        )
    with b:
        zoom = choice(
            "three_zoom",
            t("Extent", "Ausschnitt"),
            {
                "site": t("Site", "Baustelle"),
                "pit": t("Pit", "Baugrube"),
                "full": t("Full domain", "Gesamtgebiet"),
            },
            "site",
        )
    with d:
        ve = choice(
            "three_ve",
            t("Vertical exaggeration", "Vertikale Überhöhung"),
            {"auto": t("Automatic", "Automatisch"), **{str(i): f"{i}×" for i in [1, 2, 5, 10, 20, 50, 100]}},
            "auto",
        )
    a, b, d = st.columns([1.2, 1, 1.1], vertical_alignment="center")
    with a:
        show_target = flag("three_target", t("Target outline", "Absenkungsziel"), True)
    with b:
        dense = zoom == "full" or len(points) > 14
        show_ids = flag(
            "three_labels_dense" if dense else "three_labels", t("Well IDs", "Brunnennummern"), not dense
        )
    fig = scene(c, g, points, base, run, lang, field, zoom, ve, show_target, show_ids)
    meta = fig.layout.meta
    factor = fmt(meta["vertical_exaggeration"], digits=1).rstrip("0").rstrip(".,") + "×"
    options = {
        "displaylogo": False,
        "scrollZoom": True,
        "responsive": True,
        "toImageButtonOptions": {"filename": f"MWW01_3D_{field}", "scale": 2},
    }
    headline = t("Water table", "Grundwasserstand") if field == "head" else t("Drawdown", "Absenkung")
    title = f"MWW01 · {headline} · Q = {fmt(run.net, 'L/s', 3)}"
    note = (
        t("Vertical exaggeration", "Vertikale Überhöhung")
        + " "
        + factor
        + "   ·   "
        + (
            t("Upper water table elevation", "Höhe des Grundwasserspiegels")
            if field == "head"
            else t(
                "Drawdown increases downwards from the unpumped reference",
                "Absenkung gegenüber dem Ruhezustand, nach unten positiv",
            )
        )
    )
    if meta["thinned"]:
        note += "   ·   " + t("Display sampled from the full grid", "Ausgedünntes Darstellungsnetz")
    if meta["shown_wells"] < len(points):
        note += "   ·   " + t(
            f"{meta['shown_wells']} of {len(points)} wells in view",
            f"{meta['shown_wells']} von {len(points)} Brunnen im Ausschnitt",
        )
    tip = t(
        "Drag to rotate, scroll to zoom and hover over a well to read its rate. Use the camera reset in the toolbar to return to the starting view.",
        "Zum Drehen ziehen, zum Zoomen scrollen. Mit dem Mauszeiger über einem Brunnen die Rate ablesen. Die Kamera lässt sich in der Werkzeugleiste zurücksetzen.",
    )
    with d:
        st.download_button(
            t("Save interactive HTML", "Interaktives HTML speichern"),
            data=lambda: standalone(fig, title, note, tip, options, lang),
            file_name=f"MWW01_3D_{field}.html",
            mime="text/html",
            key="save_scene",
            on_click="ignore",
            width="stretch",
        )
    st.caption(note)
    st.plotly_chart(
        fig, key="well_scene", theme=None, config=options, width="stretch", alt=title + " · " + note
    )
    st.caption(tip)
    with st.expander(t("How to read the 3D view", "Hinweise zur 3D-Ansicht")):
        st.write(
            t(
                "The surface joins the simulated upper-layer cell heads. Drawdown is the head before pumping minus the pumped head at the same cell. The lower ends of the well markers sit on the model surface. Their height only separates the labels. Hover over the upper markers for the actual rates, including rates from the search. Grey marks indicate inactive wells.",
                "Die Oberfläche verbindet die berechneten Potenziale der obersten Schicht. Die Absenkung entspricht dem Ruhewasserstand minus dem Wasserstand bei Entnahme in derselben Zelle. Die unteren Punkte der Brunnenmarkierungen liegen auf der Modelloberfläche. Die Linien dienen der Beschriftung. Die tatsächlichen Raten, auch nach der Suche, werden an den oberen Punkten angezeigt. Grau markiert inaktive Brunnen.",
            )
        )
        st.write(
            t(
                "The outlines show the floor and target along the pit perimeter. In drawdown view their reference is the local unpumped head. Parts below the water table can be hidden. The diamond marks the smallest margin on the full grid. Switch off 3D to inspect the target margin map and cross sections.",
                "Die Linien markieren Sohle und Absenkungsziel am Grubenrand. In der Absenkungsansicht beziehen sie sich auf den örtlichen Ruhewasserstand. Unter der Oberfläche liegende Abschnitte können verdeckt sein. Die Raute zeigt die kleinste Reserve im vollständigen Netz. Schalten Sie 3D für die Karte der Reserve und die Schnitte aus.",
            )
        )
    return True


def postprocess(c, g, points, base, pit, run, trace):
    ds = diagnostics(c, g, run, base)
    m = ds["minimum"]
    if trace:
        st.info(
            t(
                "Showing the rate found by the search. The controls above still show your starting rates.",
                "Angezeigt wird das Suchergebnis. Oben stehen weiterhin Ihre Anfangsraten.",
            )
        )
        if st.button(
            t("Use these rates for the next trial", "Gefundene Raten für den nächsten Lauf verwenden"),
            key="adopt",
        ):
            ss.rates = [q * run.net / sum(z[2] for z in points) for _, _, q in points]
            ss.layout_rev += 1
            ss.pop("post", None)
            ss.pop("pack", None)
            st.rerun()
    metrics(
        [
            (t("Total abstraction", "Gesamtentnahme"), fmt(run.net, "L/s", 3)),
            (t("Highest head in pit", "Höchster GW-Stand"), fmt(c.target - m, "m", 3)),
            (t("Least floor clearance", "Kleinster Sohlabstand"), fmt(ds["clearance"], "m", 3)),
            (t("Minimum margin", "Kleinste Reserve"), fmt(m, "m", 4)),
        ]
    )
    x, y = ds["critical"]
    if m >= 0:
        st.success(
            t(
                "Every pit cell meets the target. Check whether a lower rate still works.",
                "Alle Sohlzellen erreichen das Ziel. Prüfen Sie, wie weit sich die Entnahme reduzieren lässt.",
            )
            if not trace
            else t(
                "Every pit cell meets the target at the verified upper end of the search interval.",
                "Am geprüften oberen Ende des Suchintervalls erreichen alle Zellen das Ziel.",
            )
        )
    else:
        st.warning(
            t(
                f"Another {fmt(-m, 'm', 3)} of drawdown is needed at the critical cell. The target is missed on {fmt(ds['area'], 'm²', 1)}.",
                f"An der kritischen Zelle fehlen {fmt(-m, 'm', 3)} Absenkung. Auf {fmt(ds['area'], 'm²', 1)} wird das Ziel verfehlt.",
            )
        )
    st.caption(
        t("Critical cell", "Kritische Zelle")
        + f"  x = {fmt(x, 'm')}, y = {fmt(y, 'm')}   ·   "
        + t("Area with water above floor", "Fläche mit Wasser über der Sohle")
        + f"  {fmt(ds['wet'], 'm²', 1)}"
    )
    enable_3d = flag("three_on", t("Interactive 3D view", "Interaktive 3D-Ansicht"))
    if not enable_3d or not three_dimensional_results(c, g, points, base, run):
        render_map(c, g, points, "wells", run, base, ds)
    if c.observe:
        i, j = g.obs
        st.write(
            t("Observation cell", "Messzelle")
            + f"  ·  x = {fmt(g.x[j], 'm')}, y = {fmt(g.y[i], 'm')}  ·  "
            + t("Drawdown", "Absenkung")
            + f"  **{fmt(ds['offsite'], 'm', 3)}**"
        )
    wf = well_frame(c, g, points, run)
    cap = analytical(c, points)["cap"]
    if cap and wf.Q_L_s.max() > cap:
        st.warning(
            t(
                "The illustrative lecture capacity is exceeded at one or more wells.",
                "Das beispielhafte Fassungsvermögen aus der Übung ist an mindestens einem Brunnen überschritten.",
            )
        )
    with st.expander(t("Water balance and actual rates", "Wasserbilanz und tatsächliche Einzelraten")):
        balance(run)
        st.caption(
            t(
                "Requested coordinates, cell centres and layer discharges. Cell heads are averaged over the grid cell and can differ from well water levels.",
                "Gewünschte Koordinaten, Zellzentren und Schichtentnahmen. Zellpotenziale können vom Betriebswasserstand im Brunnen abweichen.",
            )
        )
        st.dataframe(
            wf.rename(
                columns={
                    "initial_Q_L_s": t("Start [L/s]", "Start [L/s]"),
                    "cell_x_m": t("Cell x", "Zelle x"),
                    "cell_y_m": t("Cell y", "Zelle y"),
                    "Q_L_s": "Q [L/s]",
                    "head_L1_m": "h₁ [m]",
                }
            ).round(5),
            hide_index=True,
        )
        if trace:
            st.caption(
                t(
                    "A blank margin indicates a rejected dry or failed run. The search stops once the interval is within 0.05% or 0.005 L/s, whichever is larger.",
                    "Leere Reserven kennzeichnen verworfene Läufe. Abbruch bei 0,05 % oder 0,005 L/s Intervallbreite, je nach größerem Wert.",
                )
            )
            st.dataframe(
                pd.DataFrame(trace, columns=["Q [L/s]", t("Minimum margin [m]", "Kleinste Reserve [m]")]),
                hide_index=True,
            )
    reference(c, points)
    if st.button(t("Prepare model and CSV export", "Modelle und CSV-Export vorbereiten"), key="makezip"):
        ss.pack = archive(c, g, points, base, pit, run, trace)
    if ss.get("pack"):
        st.download_button(
            t("Download models and results", "Modelle und Ergebnisse herunterladen"),
            ss.pack,
            "Dewatering_MF6_results.zip",
            "application/zip",
            on_click="ignore",
        )


def second():
    c, base, pit = ss.pre
    g = Grid(c)
    st.write(
        t(
            "The pit CHD is now removed. The same aquifer and regional boundaries remain. Adjust the wells until the water table meets the target across the pit.",
            "Die CHD-Randbedingung in der Baugrube ist aufgehoben. Grundwasserleiter und äußere Ränder bleiben gleich. Passen Sie die Brunnen an, bis die gesamte Baugrube das Ziel erreicht.",
        )
    )
    st.caption(
        t("From step 1", "Aus Schritt 1")
        + f"   ·   **{fmt(pit.net, 'L/s', 3)}**   ·   "
        + t("Floor", "Sohle")
        + f" {fmt(c.floor, 'm')}   ·   "
        + t("Target head", "Zielwasserstand")
        + f" **{fmt(c.target, 'm')}**   ·   "
        + t("Required clearance", "Mindestabstand")
        + f" {fmt(c.clearance, 'm')}"
    )
    inputs = well_inputs(c, g, pit)
    if inputs is None:
        ss.pop("post", None)
        ss.pop("pack", None)
        return
    c, points, total = inputs
    key = (c, tuple(map(tuple, points)))
    if ss.get("post") and ss.post[0] != key:
        ss.pop("post", None)
        ss.pop("pack", None)
    l, r = st.columns(2)
    single = l.button(t("Run well model", "Brunnenmodell rechnen"), key="run", type="primary", width="stretch")
    search = r.button(
        t("Find rate for all pit cells", "Rate für alle Sohlzellen suchen"), key="tune", width="stretch"
    )
    st.caption(
        t(
            "The search scales all active rates together. It checks clearance at cell centres. Capacity, off-site drawdown and stability require separate checks.",
            "Die Suche skaliert alle aktiven Raten gemeinsam. Sie prüft den Abstand in den Zellzentren. Fassungsvermögen, Absenkung im Umfeld und Standsicherheit sind separat zu prüfen.",
        )
    )
    if search or single:
        ss.pop("post", None)
        ss.pop("pack", None)
        status = st.empty()
        try:
            if search:

                def progress(i, q):
                    status.info(t("Trial", "Prüflauf") + f"  {i + 1}    ·    {fmt(q, 'L/s', 3)}")

                run, trace = tune(c, g, points, total, progress)
            else:
                with st.spinner(t("Running MODFLOW 6 with wells …", "MODFLOW 6 rechnet mit Brunnen …")):
                    run, trace = solve(c, g, "wells", points, total), []
            ss.post = (key, run, trace)
            d = diagnostics(c, g, run, base)
            ss.history.append(
                [
                    ss.inputs.get("geology"),
                    g.poly.area,
                    c.target,
                    sum(q > 0 for _, _, q in points),
                    pit.net,
                    run.net,
                    d["minimum"],
                    d["area"],
                    d["offsite"] if c.observe else None,
                ]
            )
            ss.history = ss.history[-25:]
        except Problem as exc:
            problem(exc)
        finally:
            status.empty()
    if ss.get("post"):
        postprocess(c, g, points, base, pit, *ss.post[1:])
    else:
        render_map(c, g, points, "wells")
    if ss.history:
        with st.expander(t("Compare trials", "Versuche vergleichen")):
            history = pd.DataFrame(
                ss.history,
                columns=[
                    t("Preset", "Variante"),
                    "A [m²]",
                    t("Target [m]", "Ziel [m]"),
                    "n",
                    "CHD [L/s]",
                    "WEL [L/s]",
                    t("Margin [m]", "Reserve [m]"),
                    t("Deficit [m²]", "Defizit [m²]"),
                    t("Obs. s [m]", "Messst. s [m]"),
                ],
            )
            history.iloc[:, 0] = history.iloc[:, 0].map(
                {
                    "lecture": t("Sand", "Sand"),
                    "gravel": t("Gravel", "Kies"),
                    "block": "Block",
                    "slope": t("Slope", "Neigung"),
                    "channel": t("Channel", "Rinne"),
                }
            )
            st.dataframe(history.round(4))
            st.download_button(
                "CSV",
                history.to_csv(index=False).encode("utf-8-sig"),
                "trials.csv",
                "text/csv",
                on_click="ignore",
            )
            if st.button(t("Clear comparison", "Vergleich leeren")):
                ss.history = []
                st.rerun()


title, world = st.columns([4.7, 1.1])
with world:
    lang = st.selectbox(
        "Language · Sprache",
        ["en", "de"],
        format_func=lambda x: {"en": "English", "de": "Deutsch"}[x],
        key="language",
    )
with title:
    st.caption(f"MWW01     /     MODFLOW 6     •     {VERSION}")
    st.title(t("Construction pit dewatering", "Baugrubenentwässerung"))
st.write(
    t(
        "How much water must you pump to keep the water table below the excavation floor? First estimate the inflow by fixing the head in the pit. Then replace that boundary with wells and check whether the target is met across the entire pit.",
        "Wie viel Wasser müssen Sie fördern, damit der Grundwasserstand unter der Baugrubensohle bleibt? Ermitteln Sie zuerst den Andrang bei vorgegebenem Wasserstand in der Baugrube. Ersetzen Sie dann diese Randbedingung durch Brunnen und prüfen Sie das Absenkungsziel in der gesamten Baugrube.",
    )
)
nav = st.container()
if ss.pop("jump", False):
    # A click on Continue may occur several screens below the first field.
    # This fixed local script contains no user input.
    st.html(
        """<script>
    requestAnimationFrame(()=>document.querySelector('[data-testid="stMain"]')?.scrollTo({top:0,behavior:"instant"}))
    </script>""",
        unsafe_allow_javascript=True,
    )
if ss.step == 2 and ss.get("pre"):
    second()
else:
    first()
with nav:
    a, b, d = st.columns([2, 2, 0.75])
    a.button(
        t("1   Estimate inflow · CHD", "1   Andrang ermitteln · CHD"),
        key="step1",
        width="stretch",
        on_click=switch,
        args=(1,),
        type="primary" if ss.step == 1 else "secondary",
    )
    b.button(
        t("2   Optimise wells · WEL", "2   Brunnen optimieren · WEL"),
        key="step2",
        width="stretch",
        on_click=switch,
        args=(2,),
        disabled=not ss.get("pre"),
        type="primary" if ss.step == 2 else "secondary",
    )
    d.button(t("Reset", "Neustart"), width="stretch", on_click=reset, key="reset")
with st.expander(t("Model assumptions and figure size", "Modellannahmen und Abbildungsgröße")):
    ss.inputs["plot_width"] = st.select_slider(
        t("Figure width", "Abbildungsbreite"),
        [50, 60, 70, 80, 95],
        value=ss.inputs.get("plot_width", 80),
        format_func=lambda value: f"{value} %",
        key="figure_width",
    )
    st.write(
        t(
            "The regional heads are fixed in the two outer columns. The north and south edges are closed. The unpumped reference supplies drawdown values. Stage 1 fixes the head only in top-layer cells whose centres fall inside or on the outline. Stage 2 replaces this condition with specified pumping rates.",
            "An den äußeren Spalten liegen feste regionale Potenziale an. Nord- und Südrand sind geschlossen. Die Absenkung bezieht sich auf die Referenz ohne Entnahme. In Schritt 1 gilt das Zielpotenzial nur in der obersten Schicht für Zellzentren innerhalb oder auf dem Umriss. In Schritt 2 ersetzen Brunnen mit festen Raten diese Randbedingung.",
        )
    )
    st.caption(
        t(
            "Steady teaching model before excavation. The floor is a reference surface and shoring is hydraulically transparent. No storage, rainfall, seepage face, well loss, uplift or stability calculation.",
            "Stationäres Lehrmodell vor dem Aushub. Die Sohle ist die Bezugsfläche, der Verbau hydraulisch durchlässig. Speicherung, Niederschlag, Sickerfläche, Brunnenverluste, Auftrieb und Standsicherheit werden nicht berechnet.",
        )
    )
