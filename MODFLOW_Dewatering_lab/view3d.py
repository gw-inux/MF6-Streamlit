"""Interactive upper water table and positive-down drawdown from a completed WEL run."""

import itertools

import numpy as np
import plotly.graph_objects as go

from .exports import well_frame
from .figures import _extent
from .model import diagnostics

INK = "#13344f"
ACTIVE = "#e16b16"
OFF = "#657986"
CRITICAL = "#ae1648"
WATER = ["#122f63", "#114e8a", "#147a9c", "#24a4b0", "#69cbc5", "#b3e4da", "#e3f5e9"]


def _axis_indices(indices, keep, size=228):
    """Thin a long axis for display only. Preserve wells, extrema and their neighbours."""
    if len(indices) <= size:
        return indices
    low, high = indices[0], indices[-1]
    near = np.clip(np.asarray(keep)[:, None] + [-1, 0, 1], low, high)
    fixed = np.unique(np.r_[low, high, near.ravel()])
    regular = np.rint(np.linspace(low, high, max(2, size - len(fixed) + 2))).astype(int)
    return np.union1d(regular, fixed)


def _window(c, g, points, cells, critical, h, s, zoom):
    if zoom not in ("site", "full", "pit"):
        raise ValueError("Invalid 3D extent")
    (x0, x1), (y0, y1) = _extent(c, g, points, zoom)
    i = np.flatnonzero((g.y >= y0) & (g.y <= y1))
    j = np.flatnonzero((g.x >= x0) & (g.x <= x1))
    # Include the grid centres that actually receive pumping, even for
    # asymmetric coarsening beyond the last excavation cell.
    keep = [critical]
    for r, col in cells:
        if zoom != "pit" or (x0 <= g.x[col] <= x1 and y0 <= g.y[r] <= y1):
            keep.append((r, col))
    i = np.arange(min([i[0]] + [r for r, _ in keep]), max([i[-1]] + [r for r, _ in keep]) + 1)
    j = np.arange(min([j[0]] + [col for _, col in keep]), max([j[-1]] + [col for _, col in keep]) + 1)
    for field in (h, s):
        rect = field[i[0] : i[-1] + 1, j[0] : j[-1] + 1]
        for extreme in [np.argmin(rect), np.argmax(rect)]:
            k, l = np.unravel_index(extreme, rect.shape)
            keep.append((i[k], j[l]))
    ri, cj = zip(*keep)
    rows = _axis_indices(i, ri)[::-1]  # DIS rows run north to south.
    cols = _axis_indices(j, cj)
    return rows, cols, len(rows) < len(i) or len(cols) < len(j)


def _ring(c, g, reference):
    """Exact perimeter in plan, sampled for the unpumped head in drawdown coordinates."""
    parts = []
    poly = np.asarray(g.poly.exterior.coords)
    for a, b in itertools.pairwise(poly):
        n = int(np.clip(np.ceil(np.linalg.norm(b - a) / c.dx), 1, 400))
        parts.append(np.linspace(a, b, n, endpoint=False))
    ring = np.vstack([*parts, poly[:1]])
    x, y = ring.T
    # Bilinear interpolation applies only to the outline between cell centres.
    j = np.clip(np.searchsorted(g.x, x), 1, len(g.x) - 1)
    i = np.clip(np.searchsorted(-g.y, -y), 1, len(g.y) - 1)
    fx = (x - g.x[j - 1]) / (g.x[j] - g.x[j - 1])
    fy = (y - g.y[i - 1]) / (g.y[i] - g.y[i - 1])

    def at(k):
        return (1 - fx) * reference[k, j - 1] + fx * reference[k, j]

    return x, y, (1 - fy) * at(i - 1) + fy * at(i)


def scene(
    c, g, points, base, run, lang="en", field="head", zoom="site", exaggeration="auto", target=True, labels=True
):
    """Return a Plotly figure without running, altering or regridding the flow model."""
    if field not in ("head", "drawdown") or run.kind != "wells" or base.kind != "base":
        raise ValueError("Expected upper-layer heads from the reference and the well run")

    def t(en, de):
        return de if lang == "de" else en

    head = field == "head"
    h = run.heads[0]
    s = base.heads[0] - h
    z = h if head else s
    info = diagnostics(c, g, run, base)
    critical = g.cell(*info["critical"])
    cells = g.wells(c, points)
    wf = well_frame(c, g, points, run)
    rows, cols, thinned = _window(c, g, points, cells, critical, h, s, zoom)
    x, y = g.x[cols], g.y[rows]
    ix = np.ix_(rows, cols)
    visible = z[ix]
    lo, hi = float(visible.min()), float(visible.max())
    rx, ry, ref = _ring(c, g, base.heads[0])

    def level(value):
        return np.full_like(rx, value) if head else ref - value

    floor, goal = level(c.floor), level(c.target)
    outlines = [floor] + ([goal] if target else [])
    v0 = min([lo] + [float(a.min()) for a in outlines])
    v1 = max([hi] + [float(a.max()) for a in outlines])
    span = max(v1 - v0, 0.01)
    dx, dy = float(np.ptp(x)), float(np.ptp(y))
    longest = max(dx, dy)
    ve = (
        float(np.clip(round(0.30 * longest / span, 1), 1, 200))
        if exaggeration == "auto"
        else float(exaggeration)
    )
    if not np.isfinite(ve) or ve <= 0:
        raise ValueError("Vertical exaggeration must be positive")
    # Keep a sensible display space for the well labels. All ticks remain in metres.
    top = v1 + 0.14 * span if head else v0 - 0.14 * span
    zrange = [v0 - 0.045 * span, v1 + 0.25 * span] if head else [v1 + 0.045 * span, v0 - 0.25 * span]
    if v1 - v0 < 0.01:
        zrange[1] += 0.01 if head else -0.01
    dz = abs(zrange[1] - zrange[0]) * ve
    scale = 1.74 / max(longest, dz * 1.25)
    # Leave space for the front ticks, particularly on near-square domains.
    distance = 1.11 + 0.10 * float(np.clip((min(dx, dy) / longest - 0.48) / 0.27, 0, 1.7))
    distance += 0.10 * float(np.clip((dz / longest - 0.4) / 0.4, 0, 1))
    title = t("Water table", "Grundwasserstand") if head else t("Drawdown", "Absenkung")
    key = "h" if head else "s"
    hover_xy = "x = %{x:.2f} m · y = %{y:.2f} m"
    hover_hs = (
        "h = %{z:.3f} m<br>s = %{customdata:.3f} m" if head else "s = %{z:.3f} m<br>h = %{customdata:.3f} m"
    )
    fig = go.Figure()
    fig.add_trace(
        go.Surface(
            x=x,
            y=y,
            z=visible,
            customdata=(s if head else h)[ix],
            meta="surface",
            name=title,
            hovertemplate="<b>" + title + "</b><br>" + hover_xy + "<br>" + hover_hs + "<extra></extra>",
            colorscale=WATER if head else WATER[::-1],
            cmin=lo,
            cmax=max(hi, lo + 1e-8),
            lighting={"ambient": 0.82, "diffuse": 0.63, "specular": 0.09, "roughness": 0.92, "fresnel": 0.06},
            lightposition={"x": -230, "y": -120, "z": 640},
            colorbar={
                "title": {"text": key + " [m]", "side": "top"},
                "len": 0.69,
                "x": 0.965,
                "xanchor": "left",
                "thickness": 15,
                "outlinewidth": 0,
                "nticks": 7,
                "tickfont": {"size": 11},
            },
            showscale=True,
            showlegend=False,
        )
    )
    for label, ident, a, color in [
        (t("Pit floor", "Baugrubensohle"), "floor", floor, INK),
        (t("Target", "Absenkungsziel"), "target", goal, "#c44557"),
    ]:
        if ident == "target" and not target:
            continue
        level_value = c.target if ident == "target" else c.floor
        fig.add_trace(
            go.Scatter3d(
                x=rx,
                y=ry,
                z=a,
                mode="lines",
                line={"color": color, "width": 5 if ident == "target" else 4},
                name=label,
                meta=ident,
                hovertemplate="<b>"
                + label
                + f" · {level_value:.2f} m</b><br>"
                + hover_xy
                + ("<br>s = %{z:.3f} m" if not head else "")
                + "<extra></extra>",
            )
        )
    # Well callouts terminate on the computed, unsmoothed upper-layer surface.
    # The free ends are graphical label anchors, not screen elevations.
    inside = wf.cell_x_m.between(x[0], x[-1]) & wf.cell_y_m.between(y[0], y[-1])
    for active, ident, color, label in [
        (True, "active", ACTIVE, t("Pumping well", "Förderbrunnen")),
        (False, "inactive", OFF, t("Off", "Außer Betrieb")),
    ]:
        group = wf[inside & ((wf.Q_L_s > 0) == active)]
        if group.empty:
            continue
        i, j = np.array([cells[k] for k in group.index], dtype=int).T
        xx, yy, zz = g.x[j], g.y[i], z[i, j]
        data = np.column_stack([group.Q_L_s, h[i, j], s[i, j]])
        hover = (
            "<b>%{text} · %{customdata[0]:.4f} L/s</b><br>"
            + hover_xy
            + "<br>h = %{customdata[1]:.3f} m<br>s = %{customdata[2]:.3f} m<extra></extra>"
        )
        fig.add_trace(
            go.Scatter3d(
                x=xx,
                y=yy,
                z=zz,
                mode="markers",
                meta=ident,
                name=label,
                customdata=data,
                marker={"color": color, "size": 4.5, "line": {"color": "white", "width": 1.1}},
                text=group.ID.tolist(),
                hovertemplate=hover,
            )
        )

        def pieces(a, b):
            return np.column_stack((a, b, np.full(len(a), np.nan))).ravel()

        zz_top = np.full_like(zz, top)
        fig.add_trace(
            go.Scatter3d(
                x=pieces(xx, xx),
                y=pieces(yy, yy),
                z=pieces(zz, zz_top),
                mode="lines",
                line={"color": color, "width": 4},
                showlegend=False,
                hoverinfo="skip",
                meta=ident + "_stems",
            )
        )
        fig.add_trace(
            go.Scatter3d(
                x=xx,
                y=yy,
                z=zz_top,
                mode="markers+text" if labels else "markers",
                meta=ident + "_tips",
                showlegend=False,
                customdata=data,
                marker={"color": color, "size": 4, "line": {"color": INK, "width": 0.65}},
                text=group.ID.tolist(),
                textposition="top center",
                textfont={"color": INK, "size": 12},
                hovertemplate=hover,
            )
        )
    i, j = critical
    name = t("Critical cell", "Kritische Zelle")
    fig.add_trace(
        go.Scatter3d(
            x=[g.x[j]],
            y=[g.y[i]],
            z=[z[i, j]],
            mode="markers",
            meta="critical",
            name=name,
            marker={
                "color": CRITICAL,
                "size": 6,
                "symbol": "diamond",
                "line": {"color": "white", "width": 1.5},
            },
            hovertemplate="<b>"
            + name
            + "</b><br>"
            + hover_xy
            + f"<br>h = {h[i, j]:.3f} m<br>s = {s[i, j]:.3f} m<br>"
            + t("Target margin", "Reserve")
            + f" = {info['minimum']:.4f} m<extra></extra>",
        )
    )

    def axis(name, limits, nticks):
        return {
            "title": {"text": name, "font": {"color": INK, "size": 12}},
            "showbackground": True,
            "backgroundcolor": "#f1f6f8",
            "gridcolor": "#c5d6e0",
            "zeroline": False,
            "showspikes": False,
            "tickfont": {"size": 11, "color": "#3c596a"},
            "nticks": nticks,
            "range": limits,
        }

    fig.update_layout(
        template="none",
        height=565,
        margin={"l": 12, "t": 8, "b": 5, "r": 45},
        paper_bgcolor="#ffffff",
        font={"color": INK, "family": "Arial, sans-serif", "size": 12},
        hoverlabel={"bgcolor": "white", "font": {"size": 13, "color": INK}},
        legend={
            "orientation": "h",
            "y": 0,
            "x": 0.48,
            "xanchor": "center",
            "yanchor": "bottom",
            "itemsizing": "constant",
            "itemclick": False,
            "itemdoubleclick": False,
        },
        meta={
            "vertical_exaggeration": ve,
            "thinned": bool(thinned),
            "field": field,
            "shown_wells": int(inside.sum()),
        },
        scene={
            "uirevision": zoom,
            "dragmode": "orbit",
            "domain": {"x": [0, 0.963], "y": [0.09, 1]},
            "xaxis": axis("x [m]", [x[0], x[-1]], 7),
            "yaxis": axis("y [m]", [y[0], y[-1]], 6),
            "zaxis": axis(title + " [m]", zrange, 6),
            "aspectmode": "manual",
            "aspectratio": {"x": dx * scale, "y": dy * scale, "z": dz * scale},
            "camera": {
                "eye": {"x": 1.05 * distance, "y": -1.52 * distance, "z": 1.03 * distance},
                "center": {"x": 0, "y": 0, "z": -0.065},
                "up": {"x": 0, "y": 0, "z": 1},
            },
        },
    )
    return fig


def standalone(fig, title, note, tip, options, lang):
    """Self-contained HTML with the original camera and no external script loads."""
    from html import escape

    chart = fig.to_html(full_html=False, include_plotlyjs=True, config=options, div_id="dewatering")
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(title)}</title>"
        "<style>body{color:#13344f;font:15px/1.5 system-ui,sans-serif;"
        "max-width:1100px;margin:auto;padding:16px}h1{font-size:23px;margin:12px 0}"
        "p{margin:5px 0}</style></head>"
        f"<body><h1>{escape(title)}</h1><p>{escape(note)}</p>{chart}<p>{escape(tip)}</p></body></html>"
    ).encode()
