"""Plan views and sections in local model coordinates, with elevation positive up.

Use the actual DIS edges for cell colours. Contours interpolate between centres
only. Depth is relative to terrain outside the pit and to the design floor inside.
The 'top' field instead uses the original model top throughout.
"""

import numpy as np
from matplotlib import patheffects as pe
from matplotlib.collections import LineCollection
from matplotlib.colors import (
    LinearSegmentedColormap,
    ListedColormap,
    LogNorm,
    Normalize,
    SymLogNorm,
)
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon
from matplotlib.path import Path
from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator

INK = "#17364c"
MUTED = "#506a7c"
BLUE = "#0068a8"
RED = "#b53531"
BOUNDARY = "#158696"
CELL = "#815b18"
ORANGE = "#d66900"
PIT = "#213144"
HALO = [pe.withStroke(linewidth=2.8, foreground="white", alpha=0.96)]
WASH = LinearSegmentedColormap.from_list("hydro", ["#f5fbfb", "#9bded7", "#279eae", "#276397", "#112d56"])
DIVERGE = LinearSegmentedColormap.from_list(
    "deviation",
    ["#9f232d", "#de543b", "#f7ac7a", "#fff0d0", "#f8f8f5", "#e1f1f8", "#81c5da", "#3479ac", "#174573"],
    N=257,
)


def _line(color, **kwargs):
    return Line2D([], [], color=color, **kwargs)


def elevation_profile(c, lang):
    """Local reference elevations, with room for labels even at coincident levels.

    The vertical schematic blends relative heights and ranks. This preserves
    ordering and ties while keeping very small clearances visible. The numeric
    column reports the actual elevations in the selected model datum.
    """
    de = lang == "de"
    fig = Figure(figsize=(8.5, 2.0), dpi=140, facecolor="white")
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 1), ylim=(0, 1))
    ax.set_axis_off()
    labels = (
        ("Modelloberkante", "Ausgangsstand (Schätzung)", "Baugrubensohle", "Absenkungsziel", "Modellbasis")
        if de
        else ("Model top", "Initial head (estimate)", "Excavation floor", "Target head", "Model base")
    )
    # Subtracting depths from the datum may introduce round-off at tied levels.
    levels = np.round([c.ground, c.h0, c.floor, c.target, c.pit_base], decimals=9)
    colors = (INK, BLUE, CELL, RED, MUTED)
    unique, rank = np.unique(levels, return_inverse=True)
    rel = (levels - unique[0]) / max(np.ptp(levels), 1e-12)
    y = 0.17 + 0.73 * (0.44 * rel + 0.56 * rank / max(1, len(unique) - 1))
    top, initial, floor, target, base = y
    left, west, east, right = 0.012, 0.115, 0.355, 0.455
    x = [left, west, west, east, east, right]
    surface = np.array([top, top, floor, floor, top, top])

    # Excavation geometry and the pre-pumping reference level are distinct.
    ax.fill_between(x, base, surface, color="#eddfc5", lw=0)
    ax.fill_between(x, base, np.minimum(initial, surface), color="#cce4ee", lw=0)
    ax.fill_between([left, right], base - 0.045, base, color="#bbc5ca", lw=0)
    ax.plot(x, surface, color=INK, lw=1.6)
    ax.plot([left, right], [base, base], color=MUTED, lw=2)
    ax.plot([west, east], [floor, floor], color=CELL, lw=2.3)
    ax.plot([east, right], [floor, floor], color=CELL, lw=1, ls=":")
    ax.plot([left, right], [initial, initial], color=BLUE, lw=1.9, ls=(0, (5, 2)))
    ax.plot([west, right], [target, target], color=RED, lw=1.9, ls=(0, (3, 1.8)))
    ax.text(
        (left + right) / 2,
        0.052,
        "Baugrubenschwerpunkt · ohne Maßstab" if de else "Pit centroid · schematic, not to scale",
        color=MUTED,
        ha="center",
        va="center",
        fontsize=9.0,
    )
    decimals = 2
    while decimals < 6 and len(np.unique(np.round(unique, decimals))) < len(unique):
        decimals += 1
    for row, i in enumerate(np.argsort(-levels, kind="stable")):
        line_y = 0.90 - row * 0.183
        color = colors[i]
        ax.plot([right, 0.507, 0.526], [y[i], line_y, line_y], color=color, lw=1.05)
        ax.plot(0.526, line_y, "o", ms=3.4, color=color)
        ax.text(0.541, line_y, labels[i], ha="left", va="center", color=color, fontsize=10.4)
        text = f"{levels[i]:.{decimals}f}"
        if de:
            text = text.replace(".", ",")
        ax.text(
            0.99,
            line_y,
            text.replace("-", "−") + " m",
            ha="right",
            va="center",
            color=color,
            fontsize=10.8,
            weight="bold",
        )
    return fig


def _paper(height, legend_rows, colorbar=False, header=False):
    """Fixed margins in inches keep labels and legend clear on tall domains."""
    w = 9.5
    left, right = 0.85, 1.35 if colorbar else 0.40
    bottom = 0.86 + 0.285 * legend_rows
    h = height + bottom + 0.62 + (0.36 if header else 0)
    fig = Figure(figsize=(w, h), dpi=120, facecolor="white")
    ax = fig.add_axes((left / w, bottom / h, 1 - (left + right) / w, height / h))
    ax.set_facecolor("#f6f9fa")
    for s in ax.spines.values():
        s.set_edgecolor("#a9bac5")
        s.set_linewidth(0.8)
    ax.tick_params(colors=MUTED, labelsize=10, length=3.5)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=8, min_n_ticks=3))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6, min_n_ticks=3))
    return fig, ax


def _legend(fig, labels, cols=4):
    fig.legend(
        [x[0] for x in labels],
        [x[1] for x in labels],
        bbox_to_anchor=(0.5, 0.012),
        loc="lower center",
        frameon=False,
        ncol=cols,
        labelcolor=INK,
        fontsize=9.8,
        handlelength=1.65,
        handletextpad=0.5,
        columnspacing=1.25,
        borderaxespad=0,
        labelspacing=0.75,
    )


def _extent(c, g, points, zoom):
    """Limits in world coordinates, including pits away from the origin."""
    domain = ((g.xe[0], g.xe[-1]), (g.ye[-1], g.ye[0]))
    if zoom == "full":
        return domain
    vertices = np.asarray(c.vertices, dtype=float)
    a, b = vertices.min(axis=0), vertices.max(axis=0)
    # Include the actual cell footprint even when a coarse grid overhangs the polygon.
    rows, cols = np.nonzero(g.pit)
    if rows.size:
        a = np.minimum(a, (g.xe[cols.min()], g.ye[rows.max() + 1]))
        b = np.maximum(b, (g.xe[cols.max() + 1], g.ye[rows.min()]))
    span = b - a
    if zoom == "pit":
        pad = max(4.5, 0.075 * max(span))
        a, b = a - pad, b + pad
    else:
        pad = np.maximum(7.0, 0.27 * span)
        a, b = a - pad, b + pad
        if len(points):
            wells = np.asarray(points, dtype=float)[:, :2]
            margin = max(5.0, 0.075 * max(span))
            a = np.minimum(a, wells.min(axis=0) - margin)
            b = np.maximum(b, wells.max(axis=0) + margin)
        if getattr(c, "observe", False):
            obs = np.array([c.obs_x, c.obs_y])
            if np.all(np.abs(obs - (a + b) / 2) < 1.15 * (b - a)):
                a, b = np.minimum(a, obs - 5), np.maximum(b, obs + 5)
    # Avoid overly narrow axes for linear excavations.
    centre = (a + b) / 2
    size = np.maximum(b - a, [(b[1] - a[1]) * 0.60, (b[0] - a[0]) * 0.39])
    return tuple((max(lo, m - s / 2), min(hi, m + s / 2)) for (lo, hi), m, s in zip(domain, centre, size))


def _scale(data, field):
    """Choose values from the visible region. Signed fields always include zero."""
    good = data[np.isfinite(data)]
    if not good.size:
        return WASH, Normalize(0, 1), []
    lo, hi = float(good.min()), float(good.max())
    if field == "depth" or (field == "top" and lo < 0):
        # A linear ±0.5 m interval keeps near-floor clearances readable
        # beside much greater depths outside the excavation.
        limit = max(abs(lo), abs(hi), 0.5)
        ticks = [a for a in [0.5, 2.0, 10.0, 50.0, 200.0] if a <= limit]
        if len(ticks) < 3 and limit >= 1.8 * ticks[-1]:
            ticks.append(min(float(f"{limit:.2g}"), limit))
        ticks = np.r_[-np.array(ticks)[::-1], 0.0, ticks]
        return DIVERGE, SymLogNorm(0.5, vmin=-limit, vmax=limit), ticks
    if field == "margin":
        if max(abs(lo), abs(hi)) < 1e-9:
            return ListedColormap([DIVERGE(0.5)]), Normalize(-1.0, 1.0), [0.0]
        limit = max(abs(lo), abs(hi), 1.0e-5)
        ticks = MaxNLocator(nbins=6, symmetric=True).tick_values(-limit, limit)
        return DIVERGE, Normalize(ticks[0], ticks[-1]), ticks
    if field == "k" and 0 < lo < hi:
        return "viridis", LogNorm(lo, hi), np.geomspace(lo, hi, 5)
    if hi - lo < (1e-8 if field == "head" else 1.0e-7 * max(abs(hi), 1e-5)):
        pad = max(abs(lo) * 0.02, 1e-6)
        return ListedColormap(["#278c94"]), Normalize(lo - pad, hi + pad), [lo]
    ticks = MaxNLocator(nbins=6).tick_values(lo, hi)
    return WASH, Normalize(ticks[0], ticks[-1]), ticks


def _fmt(v, pos=None):
    if abs(v) < 1e-12:
        return "0"
    if abs(v) < 0.001:
        return f"{v:.2g}"
    if abs(v) >= 1.0:
        # Significant-digit rounding can collapse nearby heads at nonzero datums.
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return f"{v:.4g}"


def _contours(ax, g, values, field, visible, ticks, avoid, scale):
    """Use cell-centre interpolation only in continuous regions."""
    if field in ("k", "depth"):
        return
    z = values[visible & np.isfinite(values)]
    if not z.size or np.ptp(z) <= 1e-5:
        return
    lo, hi = z.min(), z.max()
    levels = [v for v in ticks if lo < v < hi and (field != "margin" or abs(v) > 1e-10)]
    if levels:
        cs = ax.contour(
            g.x,
            g.y,
            values,
            levels=levels,
            colors=INK,
            linewidths=0.7,
            linestyles="solid",
            alpha=0.64,
            zorder=2,
        )
        # One unobstructed label per long contour, limited to visible segments.
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        occupied = np.asarray(avoid, dtype=float).reshape(-1, 2)
        for level, paths in zip(cs.levels, cs.allsegs):
            pos = None
            best = 0.0
            number = _fmt(level)
            if "." not in number and "e" not in number:
                number += ".0"  # Distinguish an integer head from a well identifier.
            guard = max(16, 2.8 * len(number) + 4)
            for path in paths:
                if len(path) < 4:
                    continue
                x, y = path.T
                edge = np.minimum.reduce([x - x0, x1 - x, y - y0, y1 - y]) * scale
                if (
                    np.sum(np.linalg.norm(np.diff(path, axis=0), axis=1)[(edge[1:] > 0) & (edge[:-1] > 0)])
                    * scale
                    < 70
                ):
                    continue
                possible = path[edge > guard]
                if not len(possible):
                    continue
                possible = possible[:: max(1, len(possible) // 100)]
                if len(occupied):
                    distances = (
                        np.min(np.linalg.norm(possible[:, None, :] - occupied[None, :, :], axis=2), axis=1)
                        * scale
                    )
                else:
                    distances = np.full(len(possible), 100.0)
                i = int(np.argmax(distances))
                if distances[i] > max(26.0, guard + 10, best):
                    best, pos = distances[i], possible[i]
            if pos is not None:
                occupied = np.vstack([occupied, pos])
                ax.text(
                    *pos,
                    number,
                    fontsize=8.2,
                    color=INK,
                    ha="center",
                    va="center",
                    path_effects=HALO,
                    zorder=2.95,
                    clip_on=True,
                )
    if field == "margin" and lo < 0 < hi:
        cs = ax.contour(
            g.x, g.y, values, levels=[0], colors=INK, linewidths=1.55, linestyles="solid", zorder=2.1
        )
        cs.set_path_effects([pe.withStroke(linewidth=3, foreground="white")])


def _cell_lines(ax, g, mask, *, outline=False, **kwargs):
    """Only paint active edges. A shared cell face is drawn once."""
    m = np.pad(mask, 1)
    op = np.logical_xor if outline else np.logical_or
    i, j = np.nonzero(op(m[1:-1, :-1], m[1:-1, 1:]))
    vert = np.stack([np.column_stack([g.xe[j], g.ye[i + d]]) for d in (0, 1)], axis=1)
    i, j = np.nonzero(op(m[:-1, 1:-1], m[1:, 1:-1]))
    horiz = np.stack([np.column_stack([g.xe[j + d], g.ye[i]]) for d in (0, 1)], axis=1)
    ax.add_collection(LineCollection(np.concatenate([vert, horiz]), **kwargs))


def _boundaries(ax, c, g, tr, header=False):
    """Specified heads apply at the outer column centres, not the domain faces."""
    if header:
        # Keep the pit, even an off-centre one, free of regional annotations.
        fig = ax.figure
        fy = 1 - 0.68 / fig.get_figheight()
        for x, col, align, side in ((0.09, 0, "left", "West"), (0.955, -1, "right", tr("East", "Ost"))):
            head = g.bhead[len(g.y) // 2, col]
            fig.text(x, fy, f"{side}  ·  CHD   h = {head:.3f} m", ha=align, va="center", fontsize=10, color=INK)
        arrow = "→" if c.gradient > 0 else "←" if c.gradient < 0 else ""
        fig.text(
            0.522,
            fy,
            f"$i_x$ = {c.gradient:g}   {arrow}",
            ha="center",
            va="center",
            fontsize=11,
            weight="bold",
            color=BLUE,
        )
        for y in (0, 1):
            ax.plot([0, 1], [y, y], color=INK, lw=2.0, ls=(0, (5, 2)), transform=ax.transAxes, zorder=4)
        return
    for x, col, align in ((0.055, 0, "left"), (0.945, -1, "right")):
        head = g.bhead[len(g.y) // 2, col]
        ax.text(
            x,
            0.50,
            f"CHD\nh = {head:.3f} m",
            transform=ax.transAxes,
            va="center",
            ha=align,
            color=INK,
            weight="bold",
            fontsize=10.4,
            bbox={"fc": "white", "ec": BOUNDARY, "boxstyle": "round,pad=.5", "alpha": 0.97},
            zorder=6,
        )
    for y, text_y in ((0.0, 0.045), (1.0, 0.955)):
        ax.plot([0, 1], [y, y], color=INK, lw=2.0, ls=(0, (5, 2)), transform=ax.transAxes, zorder=4)
        ax.text(
            0.5,
            text_y,
            tr("No flow", "Undurchlässig"),
            transform=ax.transAxes,
            color=INK,
            fontsize=10,
            ha="center",
            va="center",
            path_effects=HALO,
            zorder=5,
        )
    gradient = tr("Initial gradient", "Ausgangsgefälle")
    ax.text(
        0.5,
        0.795,
        f"{gradient}    $i_x$ = {c.gradient:g}",
        transform=ax.transAxes,
        ha="center",
        va="center",
        color=INK,
        fontsize=10.5,
        path_effects=HALO,
        zorder=6,
    )
    if c.gradient:
        sign = np.sign(c.gradient)
        for y in (0.735, 0.265):
            ax.annotate(
                "",
                xy=(0.5 + 0.18 * sign, y),
                xytext=(0.5 - 0.18 * sign, y),
                xycoords="axes fraction",
                arrowprops={
                    "arrowstyle": "-|>",
                    "color": BLUE,
                    "lw": 2.0,
                    "mutation_scale": 17,
                    "path_effects": HALO,
                },
                zorder=5,
            )


def _place_labels(ax, vertices, wells, occupied, scale):
    """Try outward label positions first and skip numbers obstructing other wells."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    centre = (vertices.min(axis=0) + vertices.max(axis=0)) / 2
    footprint = Path(vertices)
    segments = np.roll(vertices, -1, axis=0) - vertices
    mag2 = np.maximum(np.sum(segments**2, axis=1), 1e-14)
    vectors = np.array(
        [[1, 0], [0, 1], [-1, 0], [0, -1], [0.71, 0.71], [-0.71, 0.71], [-0.71, -0.71], [0.71, -0.71]]
    )
    for i, x, y, _ in wells:
        ray = [x, y] - centre
        scores = vectors @ (ray / np.maximum(np.ptp(vertices, axis=0), 1)) - 0.18 * (np.arange(8) // 4)
        gap = 12 if i < 10 else 15
        for direction in vectors[np.argsort(-scores)]:
            ox, oy = direction * gap
            lx, ly = x + ox / scale, y + oy / scale
            if min(lx - x0, x1 - lx) * scale < 7 or min(ly - y0, y1 - ly) * scale < 6:
                continue
            if footprint.contains_point((lx, ly)):
                continue
            q = np.array([lx, ly]) - vertices
            fraction = np.clip(np.sum(q * segments, axis=1) / mag2, 0.0, 1.0)
            if np.min(np.linalg.norm(q - fraction[:, None] * segments, axis=1)) * scale < 6:
                continue
            if any(abs(lx - a) * scale < gap - 0.5 and abs(ly - b) * scale < 9.5 for a, b in occupied):
                continue
            occupied.append((lx, ly))
            ax.annotate(
                str(i),
                (x, y),
                (ox, oy),
                textcoords="offset points",
                ha="center",
                va="center",
                color=INK,
                fontsize=9,
                fontweight="bold",
                zorder=5.1,
                path_effects=HALO,
            )
            break


def plan(
    c,
    g,
    points,
    lang,
    field="geometry",
    values=None,
    zoom="site",
    grid=False,
    critical=None,
    layer=0,
    stage="setup",
):
    """Return a map of 2-D model quantities on the DIS grid.

    "top" takes model top minus water table, "depth" takes the terrain/floor
    elevation minus water table, and "margin" takes target minus water table.
    The polygon is the design outline. Cell fill follows the discretized pit.
    """
    tr = lambda en, de: de if lang == "de" else en
    fields = {
        "geometry": tr("Model geometry", "Modellgeometrie"),
        "head": tr("Hydraulic head", "Hydraulische Höhe"),
        "drawdown": tr("Drawdown", "Absenkung"),
        "top": tr("Model top − water table", "Modelloberkante − Grundwasserstand"),
        "depth": tr("Terrain or floor − water table", "Gelände bzw. Sohle − Grundwasserstand"),
        "margin": tr("Target head − water table", "Zielwasserstand − Grundwasserstand"),
        "k": tr("Hydraulic conductivity", "Hydraulische Leitfähigkeit"),
    }
    vertices = np.asarray(c.vertices, dtype=float)
    (x0, x1), (y0, y1) = _extent(c, g, points, zoom)
    dx, dy = (x1 - x0) / 2, (y1 - y0) / 2
    visible = (
        (g.x[None, :] >= x0) & (g.x[None, :] <= x1) & (g.y[:, None] >= y0) & (g.y[:, None] <= y1) & g.active
    )
    is_map = field != "geometry"
    show_outer = bool(np.any(g.outer & visible))
    show_obs = getattr(c, "observe", False) and x0 <= c.obs_x <= x1 and y0 <= c.obs_y <= y1
    wells = [(i, *p) for i, p in enumerate(points, 1) if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
    footprints = [*vertices, *((x, y) for _, x, y, _ in wells)]
    if show_obs:
        footprints.append((c.obs_x, c.obs_y))
    spread = np.ptp(vertices, axis=0) / [2 * dx, 2 * dy]
    header = (
        not is_map
        and zoom == "full"
        and (dx / dy < 0.85 or dx / dy > 2.5 or np.max(np.abs(footprints) / [dx, dy]) > 0.38)
    )
    close_view = zoom != "full" or np.max(spread) > 0.25
    blocked = field == "geometry" and c.restricted
    pit_chd = stage == "pit"
    labels = [(_line(PIT, lw=1.9), tr("Pit outline", "Baugrubenumriss"))]
    if not is_map:
        pit_color = "#7ecdc4" if pit_chd else "#ecd8ad"
        labels.append(
            (
                Patch(facecolor=pit_color, edgecolor=CELL),
                tr("Pit CHD", "Baugruben-CHD") if pit_chd else tr("Pit cells", "Baugrubenzellen"),
            )
        )
    elif pit_chd or grid:
        labels.append(
            (
                _line(CELL, lw=1.4),
                tr("Pit CHD", "Baugruben-CHD") if pit_chd else tr("Pit cells", "Baugrubenzellen"),
            )
        )
    if any(w > 0 for _, _, _, w in wells):
        name = tr("Proposed well", "Geplanter Brunnen") if pit_chd else tr("Well", "Brunnen")
        labels.append((_line("white", marker="o", mec=INK, mfc=ORANGE, ms=7, ls="none"), name))
    if any(w == 0 for _, _, _, w in wells):
        labels.append((_line(MUTED, marker="X", ms=7, ls="none"), tr("Off", "Inaktiv")))
    if show_obs:
        labels.append((_line(INK, marker="^", mfc="#ffdd75", ms=8, ls="none"), tr("Observation", "Messstelle")))
    if show_outer:
        labels.append(
            (_line(BOUNDARY, lw=2) if is_map else Patch(color=BOUNDARY), tr("Boundary CHD", "CHD am Rand"))
        )
    if header:
        labels.append((_line(INK, lw=1.6, ls="--"), tr("No flow", "Undurchlässig")))
    if blocked:
        labels.append(
            (Patch(facecolor="#fff1e0", edgecolor="#bb7635", hatch="///"), tr("No wells", "Sperrfläche"))
        )
    if critical is not None:
        labels.append((_line(INK, marker="+", ms=12, mew=2, ls="none"), tr("Critical cell", "Kritische Zelle")))
    if field == "margin":
        labels += [
            (Patch(color="#cd4839"), tr("Shortfall", "Defizit")),
            (Patch(color="#3479ac"), tr("Reserve", "Reserve")),
        ]
        z = values[g.pit & np.isfinite(values)]
        if z.size and z.min() < 0 < z.max():
            labels.append((_line(INK, lw=1.6), tr("Target (0 m)", "Ziel (0 m)")))
    cols = 3 if len(labels) in (5, 6) else min(len(labels), 4)
    plot_width = 7.30 if is_map else 8.25
    height = np.clip(plot_width * dy / dx, 3.2, 8.3)
    fig, ax = _paper(height, (len(labels) + cols - 1) // cols, is_map, header)
    ax.set_aspect("equal", adjustable="box")
    ax.set(xlim=(x0, x1), ylim=(y0, y1))
    inches_per_m = 0.5 * min(plot_width / dx, height / dy)
    map_width, map_height = 2 * dx * inches_per_m, 2 * dy * inches_per_m
    ax.xaxis.set_major_locator(MaxNLocator(nbins=max(2, min(8, int(map_width / 0.62)))))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=max(2, min(7, int(map_height / 0.43)))))
    ax.set_xlabel("x [m]", color=INK, fontsize=11)
    ax.set_ylabel("y [m]", color=INK, fontsize=11)
    layer_name = f"  ·  {tr('layer', 'Schicht')} {layer + 1}" if field in ("head", "drawdown", "k") else ""
    stage_text = {
        "setup": "",
        "pit": tr("Stage 1  ·  Pit CHD", "Stufe 1  ·  Baugruben-CHD"),
        "wells": tr("Stage 2  ·  Wells", "Stufe 2  ·  Brunnen"),
    }[stage]
    title = fields[field] + layer_name + ("    |    " + stage_text if stage_text else "")
    occupied = [(x, y) for _, x, y, _ in wells]
    if show_obs:
        occupied.append((c.obs_x, c.obs_y))
    if critical is not None:
        occupied.append(critical)
    # Figure-level title keeps narrow views from cropping their headings.
    fig.text(
        0.5,
        1 - 0.30 / fig.get_figheight(),
        title,
        color=INK,
        fontsize=12.0 if len(title) > 55 else 13.5,
        fontweight="bold",
        ha="center",
        va="center",
    )
    if is_map:
        v = np.where(g.pit if field == "margin" else g.active, values, np.nan)
        cmap, norm, ticks = _scale(v[visible], field)
        artist = ax.pcolormesh(g.xe, g.ye, v, cmap=cmap, norm=norm, shading="flat", rasterized=True, zorder=1)
        # Exclude the pit outline and markers when choosing contour label positions.
        samples = np.linspace(0, 1, 16, endpoint=False)[None, :, None]
        boundary = vertices[:, None, :] + samples * (np.roll(vertices, -1, axis=0) - vertices)[:, None, :]
        avoid = occupied + boundary.reshape(-1, 2).tolist()
        _contours(ax, g, v, field, visible, ticks, avoid, inches_per_m * 72)
        bar_h = 0.25 if len(ticks) == 1 else max(2.5, 0.93 * map_height)
        cax = ax.inset_axes(
            [1 + 0.23 / map_width, 0.5 - 0.5 * bar_h / map_height, 0.20 / map_width, bar_h / map_height]
        )
        cb = fig.colorbar(artist, cax=cax)
        cb.outline.set_visible(False)
        cb.ax.set_title("[m/s]" if field == "k" else "[m]", fontsize=10, color=INK, pad=9)
        cb.ax.tick_params(colors=MUTED, labelsize=9.4, length=3)
        cb.ax.minorticks_off()
        cb.locator = FixedLocator(ticks)
        cb.formatter = FuncFormatter(_fmt)
        cb.update_ticks()
        if not len(ticks):
            ax.text(
                0.5,
                0.5,
                tr("No valid cells", "Keine gültigen Zellen"),
                transform=ax.transAxes,
                ha="center",
                va="center",
                color=INK,
                bbox={"fc": "white", "ec": "none"},
            )
    else:
        z = np.where(g.active, np.where(g.pit, 1.0, 0.0), np.nan)
        ax.pcolormesh(
            g.xe,
            g.ye,
            z,
            cmap=ListedColormap(["#e4f0f3", pit_color]),
            vmin=0,
            vmax=1,
            shading="flat",
            rasterized=True,
        )
        if blocked:
            ax.axhspan(
                float(vertices[:, 1].max()),
                y1,
                facecolor="#ffebd4",
                edgecolor="#ba7530",
                alpha=0.55,
                hatch="///",
                lw=0.3,
                zorder=1.6,
            )
    if show_outer:
        if is_map:
            _cell_lines(ax, g, g.outer, outline=True, colors=BOUNDARY, linewidths=0.9, zorder=2.3)
        else:
            ax.pcolormesh(
                g.xe,
                g.ye,
                np.where(g.outer, 1.0, np.nan),
                shading="flat",
                cmap=ListedColormap([BOUNDARY]),
                rasterized=True,
                zorder=2.3,
            )
            if zoom == "full":
                _boundaries(ax, c, g, tr, header)
    if grid:
        # All cells are active. A single line per face avoids overplotting shared edges.
        kw = {
            "colors": INK,
            "alpha": 0.25 if zoom == "full" else 0.42,
            "linewidths": 0.45,
            "rasterized": True,
            "zorder": 2.5,
        }
        ax.vlines(g.xe[(g.xe >= x0) & (g.xe <= x1)], y0, y1, **kw)
        ax.hlines(g.ye[(g.ye >= y0) & (g.ye <= y1)], x0, x1, **kw)
    if not is_map or pit_chd or grid:
        # A wider CHD stroke remains visible where cell edges match the polygon.
        _cell_lines(
            ax,
            g,
            g.pit,
            outline=True,
            colors=CELL,
            linewidths=3.4 if is_map and pit_chd and zoom != "full" else 1.25,
            zorder=2.8,
        )
    edge = Polygon(vertices, closed=True, fill=False, lw=1.65, edgecolor=PIT, zorder=3)
    if is_map and not (grid or pit_chd):
        edge.set_path_effects([pe.withStroke(linewidth=3.0, foreground="white")])
    ax.add_patch(edge)
    if show_obs:
        ax.plot(c.obs_x, c.obs_y, marker="^", ms=9, mec=INK, mfc="#ffdd75", mew=1.2, zorder=5)
    for _, x, y, w in wells:
        size = 7 if close_view else 2.8
        (ball,) = ax.plot(
            x,
            y,
            "o" if w > 0 else "X",
            ms=size,
            mew=0.8,
            mec=INK,
            mfc=ORANGE if w > 0 else "#d8e0e5",
            zorder=5,
        )
        if close_view:
            ball.set_path_effects(HALO)
    if close_view and len(wells) <= 16:
        _place_labels(ax, vertices, wells, occupied, inches_per_m * 72)
    if critical is not None:
        (marker,) = ax.plot(*critical, marker="+", color=INK, ms=14, mew=2.1, zorder=6)
        marker.set_path_effects([pe.withStroke(linewidth=4.5, foreground="white")])
    _legend(fig, labels, cols)
    return fig


def section(c, g, points, lang, heads, baseline, along="x", at=0.0, zoom="site"):
    """Vertical view along a real model row or column nearest the requested line.

    Draw only wells in cells intersected by that section. The blue curve is
    the uppermost valid head. Other layer heads are piezometric, never surfaces.
    """
    tr = lambda en, de: de if lang == "de" else en
    horizontal = along == "x"
    coord, edges, normal = (g.x, g.xe, g.y) if horizontal else (g.y, g.ye, g.x)

    def intersected(value):
        bounds = -g.ye if horizontal else g.xe
        val = -value if horizontal else value
        return int(np.clip(np.searchsorted(bounds, val, side="right") - 1, 0, len(normal) - 1))

    idx = intersected(at)
    pos = normal[idx]
    cut = lambda a: a[..., idx, :] if horizontal else a[..., :, idx]
    ok = cut(g.active)
    beds = np.where(ok, cut(g.bot), np.nan)
    in_pit = cut(g.pit)
    lo, hi = _extent(c, g, points, zoom)[0 if horizontal else 1]
    fig, ax = _paper(4.05, 2)
    if max(abs(c.ground), np.nanmax(abs(beds))) >= 100:
        ax.set_position((1.13 / 9.5, ax.get_position().y0, (9.5 - 1.13 - 0.4) / 9.5, ax.get_position().height))
        ax.yaxis.set_major_formatter(FuncFormatter(_fmt))
    ax.set_xlim(lo, hi)
    ax.set_xlabel(f"{along} [m]", color=INK, fontsize=11)
    ax.set_ylabel(tr("Elevation / head [m]", "Höhe / hydraulische Höhe [m]"), color=INK, fontsize=11)
    perp = "y" if horizontal else "x"
    ax.set_title(
        f"{tr('Section', 'Schnitt')}  ·  {perp} = {pos:.2f} m"
        f"   ·   {tr('exaggerated vertical scale', 'vertikal überhöht')}",
        fontsize=13,
        fontweight="bold",
        color=INK,
        pad=13,
    )
    floor = np.where(in_pit, c.floor, c.ground)
    surface = np.where(ok, floor, np.nan)
    labels = [(_line(INK, lw=2.0), tr("Terrain / floor", "Gelände / Sohle"))]
    # Fill as steps over the true DIS edges to avoid falsely sloping pit walls.
    top = surface.copy()
    palette = ["#e8dbc1", "#d2dde0", "#e4c49e", "#c5d5dd"]
    for i, bot in enumerate(beds):
        ax.fill_between(
            edges,
            np.r_[bot, bot[-1]],
            np.r_[top, top[-1]],
            step="post",
            color=palette[i % len(palette)],
            lw=0.0,
            zorder=1,
        )
        ax.stairs(bot, edges, baseline=None, color=MUTED, lw=0.95 if i < c.nlay - 1 else 1.65, zorder=2)
        top = bot
    ax.stairs(surface, edges, baseline=None, color=INK, lw=2.0, zorder=3.0)
    if in_pit.any():
        # Multiple disjoint intervals are possible for a concave excavation.
        changes = np.diff(np.pad(in_pit.astype(int), 1))
        starts, ends = edges[np.flatnonzero(changes == 1)], edges[np.flatnonzero(changes == -1)]
        ax.hlines(np.full(len(starts), c.target), starts, ends, colors=RED, linestyles="--", lw=2.0, zorder=4)
        labels.append((_line(RED, ls="--", lw=2), tr("Target", "Absenkungsziel")))

    def water_table(a):
        h = cut(g.bhead if a is None else a)
        if h.ndim == 1:
            return np.where(ok, h, np.nan)
        wt = np.full_like(surface, np.nan, dtype=float)
        for layer in h[::-1]:
            wt = np.where(ok & np.isfinite(layer), layer, wt)
        return wt

    h0 = water_table(baseline)
    ax.plot(coord, h0, color="#4c7380", ls=(0, (6, 3)), lw=1.6, zorder=3.3)
    labels.append((_line("#4c7380", ls="--", lw=1.6), tr("Initial head", "Ausgangsstand")))
    if heads is not None:
        wt = water_table(heads)
        ax.fill_between(coord, beds[-1], wt, color="#69c1ee", alpha=0.23, lw=0, zorder=1.6)
        if c.nlay > 1:
            for h in cut(heads)[1:]:
                ax.plot(
                    coord,
                    np.where(ok, h, np.nan),
                    color="#6b418f",
                    linestyle=(0, (2, 1.8)),
                    lw=1.4,
                    zorder=3.4,
                )
            labels.append((_line("#6b418f", ls=":", lw=1.9), tr("Deeper heads", "Tiefere Druckhöhen")))
        (line,) = ax.plot(coord, wt, color=BLUE, lw=2.3, zorder=3.6)
        line.set_path_effects([pe.withStroke(linewidth=3.8, foreground="white")])
        labels.append((_line(BLUE, lw=2.3), tr("Water table", "Grundwasserstand")))
    labels.append((_line(MUTED, lw=1.6), tr("Layer base", "Schichtunterkante")))
    in_section = []
    for x, y, w in points:
        a, b = (x, y) if horizontal else (y, x)
        if intersected(b) == idx and lo <= a <= hi:
            in_section.append((a, w))
    for a, w in in_section:
        ax.plot(
            a,
            c.ground,
            marker="o" if w > 0 else "X",
            ms=7,
            mec=INK,
            mew=1,
            mfc=ORANGE if w > 0 else "#d8e0e5",
            zorder=5,
        )
    if in_section:
        labels.append(
            (_line(INK, marker="o", mfc=ORANGE, ms=7, ls="none"), tr("Well location", "Brunnenposition"))
        )
    ax.grid(axis="y", color=MUTED, alpha=0.19, linewidth=0.7, zorder=2.7)
    ax.margins(y=0.10)
    _legend(fig, labels, 4)
    return fig
