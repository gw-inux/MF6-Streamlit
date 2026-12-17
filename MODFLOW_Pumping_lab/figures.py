"""Plan views, axonometric model sketch and water budgets for the Pumping Lab."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import numpy as np
from matplotlib import patheffects as pe
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon, Rectangle
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .config import K_TYPES, SECONDS, river_intersections
from .experiment import difference, extremal_paths, reference, stagnation

NAVY = "#213952"
BLUE = "#2563a6"
DARK = "#10376a"
RIV = "#008baf"
WELL = "#c84c1f"
REF = "#8b2864"
ISO = ["#c54114", "#007456", "#6a3e98", "#997200", "#0055ab"]
HEAD = LinearSegmentedColormap.from_list(
    "head", ["#80b7da", "#c9e6ef", "#eff2ed", "#f9e3b2", "#e9ac69"]
)
MATERIAL = LinearSegmentedColormap.from_list("K", ["#efd195", "#f9f4dc", "#93c9b2", "#277c79"])
HALO = [pe.Stroke(linewidth=3.4, foreground="white", alpha=0.92), pe.Normal()]


def render(fig, fmt="png", dpi=155):
    file = BytesIO()
    fig.savefig(file, format=fmt, dpi=dpi, bbox_inches="tight", pad_inches=0.14, facecolor="white")
    return file.getvalue()


def _axes(ax):
    ax.tick_params(labelsize=8, colors=NAVY, direction="out", length=3)
    for s in ax.spines.values():
        s.set_color("#6b8296")
        s.set_linewidth(0.75)
    ax.set_xlabel("x (m)", fontsize=9, color=NAVY)
    ax.set_ylabel("y (m)", fontsize=9, color=NAVY)
    ax.set_aspect("equal")
    ax.xaxis.set_major_locator(MaxNLocator(7))
    ax.yaxis.set_major_locator(MaxNLocator(6))


def _grid(ax, c):
    e = np.linspace(0, c.size, c.n + 1)
    ax.vlines(e, 0, c.size, lw=0.38, color="#506b80", alpha=0.29, zorder=1.5)
    ax.hlines(e, 0, c.size, lw=0.38, color="#506b80", alpha=0.29, zorder=1.5)


def _well_labels(ax, labels):
    """Keep short well IDs clear of nearby markers and of one another."""
    if not labels:
        return
    lim = np.array([ax.get_xlim(), ax.get_ylim()])
    size = ax.get_position().size * ax.figure.get_size_inches() * 72
    points = np.array([xy for xy, _, _ in labels])
    positions = (points - lim[:, 0]) / np.ptp(lim, axis=1) * size
    used = []
    for (xy, label, colour), centre in zip(labels, positions):
        half = np.array([len(label) * 2.9 + 1, 5.5])
        options = []
        for i in (0, 1, 2):
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1), (0, 1), (0, -1), (1, 0), (-1, 0)):
                offset = (half + 6 + 9 * i) * [dx, dy]
                loc = centre + offset
                penalty = int(np.any((loc < half) | (loc > size - half))) * 100
                penalty += sum(np.all(np.abs(loc - prev) < half + wh + 1) for prev, wh in used) * 4
                penalty += ((np.abs(positions - loc) < half + 5).all(axis=1)).sum()
                options.append((penalty + 0.1 * i, offset))
        _, offset = min(options, key=lambda x: x[0])
        used.append((centre + offset, half))
        leader = None
        if np.any(np.abs(offset) > half + 7):
            leader = {"arrowstyle": "-", "lw": 0.65, "color": colour, "shrinkB": 4, "shrinkA": 1}
        ax.annotate(
            label,
            xy,
            xytext=offset,
            textcoords="offset points",
            color=colour,
            ha="center",
            va="center",
            fontsize=8,
            weight="bold",
            zorder=12,
            arrowprops=leader,
            path_effects=HALO,
        )


def _boundary(ax, c, well_cell=False, selected=None):
    for x in (c.dx * 0.5, c.size - 0.5 * c.dx):
        ax.plot([x, x], [0, c.size], color=BLUE, lw=2.2, zorder=3)
    if c.river:
        for i, j, length in river_intersections(c):
            ax.add_patch(
                Rectangle(
                    (j * c.dx, c.size - (i + 1) * c.dx),
                    c.dx,
                    c.dx,
                    lw=0,
                    fc=RIV,
                    alpha=0.27,
                    zorder=3,
                )
            )
        ax.plot(*np.array(c.river).T, color=RIV, lw=2.0, zorder=4)
    labels = []
    for index, (x, y) in enumerate(c.centres):
        if not (
            ax.get_xlim()[0] <= x <= ax.get_xlim()[1] and ax.get_ylim()[0] <= y <= ax.get_ylim()[1]
        ):
            continue
        active = selected is None or index == selected
        if well_cell:
            ax.add_patch(
                Rectangle(
                    (x - c.dx / 2, y - c.dx / 2),
                    c.dx,
                    c.dx,
                    lw=1.2,
                    ec=WELL,
                    fc="#fdd1ab" if active else "none",
                    zorder=6,
                )
            )
        ax.scatter(
            x,
            y,
            fc=WELL if active else "white",
            s=62,
            ec="white" if active else WELL,
            lw=1.3,
            zorder=10,
        )
        if active:
            ax.scatter(x, y, c="white", s=6, lw=0, zorder=11)
        if len(c.wells) > 1:
            labels.append(((x, y), f"W{index + 1}", NAVY if active else "#546678"))
    _well_labels(ax, labels)


def _material(ax, c, hk, fig, preview=False):
    k = hk / SECONDS
    if np.isclose(k.max(), k.min(), atol=0.0):
        ax.set_facecolor("#f6fafc")
        if not preview:
            ax.text(
                0.02,
                0.975,
                f"K = {k.min():.3g} m/s",
                ha="left",
                va="top",
                fontsize=9,
                transform=ax.transAxes,
                zorder=10,
                color=NAVY,
                path_effects=HALO,
            )
        return
    norm = LogNorm(vmin=k.min(), vmax=k.max())
    im = ax.imshow(
        k,
        extent=[0, c.size, 0, c.size],
        origin="upper",
        cmap=MATERIAL,
        interpolation="nearest",
        norm=norm,
        alpha=0.88 if preview else 0.76,
    )
    if not preview:
        _colorbar(fig, ax, im, "Hydraulic conductivity (m/s)", True)


def _colorbar(fig, ax, im, title, log=False):
    cb = fig.colorbar(im, ax=ax, shrink=0.82, fraction=0.036, pad=0.025, aspect=28)
    cb.set_label(title, fontsize=9, color=NAVY, labelpad=9)
    cb.ax.tick_params(labelsize=8)
    cb.outline.set_linewidth(0.5)
    if log:
        vmin, vmax = im.get_clim()
        cb.set_ticks(np.geomspace(vmin, vmax, 5))
        cb.minorticks_off()
        # A ±1% cell field needs more significant digits than the block presets.
        digits = 4 if vmax < 1.15 * vmin else 3
        cb.ax.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:.{digits}g}"))


def _block(ax, c):
    # Oblique parallel projection. The centreline is a fully penetrating screen.
    def xy(x, y, z):
        return np.array([0.055 + 0.665 * x + 0.22 * y, 0.205 - 0.105 * x + 0.30 * y + 0.26 * z])

    def face(points, colour):
        ax.add_patch(Polygon([xy(*v) for v in points], fc=colour, ec="#476680", lw=0.9))

    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    face([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], "#d8e6e9")
    face([(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)], "#88bce5")
    face([(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)], "#ecf4f7")
    for x in (0, 1):
        ax.plot(*np.array([xy(x, 0, 1), xy(x, 1, 1)]).T, color=BLUE, lw=3)
    if c.unconfined:
        f = np.linspace(0.0, 1.0, 60)
        h = np.sqrt((1 - f) * c.h_left**2 + f * c.h_right**2) / c.top
        pts = [xy(x, 0, z) for x, z in zip(f, h)]
        ax.add_patch(Polygon([xy(0, 0, 0), xy(1, 0, 0)] + pts[::-1], fc="#a5d2e6", ec="none"))
        ax.plot(*np.array(pts).T, color=BLUE, lw=1.4)
    if c.river:
        ax.plot(*np.array([xy(x / c.size, y / c.size, 1) for x, y in c.river]).T, lw=2.5, color=RIV)
    count = len(c.wells)
    for x, y in c.centres:
        start, end = [xy(x / c.size, y / c.size, z) for z in (0, 1)]
        ax.plot(*np.array([start, end]).T, lw=3, ls=(0, (1.6, 0.9)), color=WELL)
        ax.scatter(*end, s=40, fc=WELL, ec="white", zorder=5)
        ax.annotate(
            "",
            xy=(end[0], min(end[1] + 0.17, 0.89) if count > 1 else 0.91),
            xytext=end,
            arrowprops={"arrowstyle": "-|>", "color": WELL, "lw": 1.8},
        )
    if count:
        rate = f"Q = {c.q:g} m³/d" if count == 1 else f"{count} wells  ·  {c.q:g} m³/d each"
        ax.text(
            np.clip(end[0], 0.15, 0.85) if count == 1 else 0.5,
            0.95,
            rate,
            ha="center",
            fontsize=9,
            weight="bold",
            color=WELL,
        )
    else:
        ax.text(
            0.5,
            0.95,
            "Regional flow without pumping",
            ha="center",
            fontsize=9,
            weight="bold",
            color=NAVY,
        )
    note = (
        "Schematic water table  ·  vertical scale exaggerated"
        if c.unconfined
        else "One layer  ·  vertical scale exaggerated"
    )
    ax.text(0.5, -0.012, note, ha="center", fontsize=8, color="#526c82")


def preview(c, hk, grid=False):
    fig = Figure(figsize=(10.1, 5.25), facecolor="white")
    ax = fig.add_axes([0.066, 0.146, 0.414, 0.796])
    _axes(ax)
    _material(ax, c, hk, fig, True)
    if grid:
        _grid(ax, c)
    ax.set(xlim=(0, c.size), ylim=(0, c.size))
    _boundary(ax, c, True)
    for x, h in [(0, c.h_left), (1, c.h_right)]:
        ax.text(
            x,
            1.035,
            f"h = {h:.3f} m",
            transform=ax.transAxes,
            ha="left" if x == 0 else "right",
            fontsize=9,
            weight="bold",
            color=BLUE,
        )
    ax.text(0.5, 1.035, "No flow", transform=ax.transAxes, ha="center", color="#526c82", fontsize=8)
    if (
        c.field == "homogeneous"
        and not c.river
        and not any(0.24 < x / c.size < 0.76 and 0.67 < y / c.size < 0.9 for x, y in c.centres)
    ):
        ax.annotate(
            "",
            xy=(0.68, 0.78),
            xytext=(0.32, 0.78),
            xycoords="axes fraction",
            arrowprops={"arrowstyle": "-|>", "color": BLUE, "lw": 1.5},
        )
        ax.text(
            0.5, 0.805, "Regional flow", ha="center", fontsize=9, color=BLUE, transform=ax.transAxes
        )
    if hk.max() > hk.min():
        key = ax.inset_axes([0.21, -0.19, 0.58, 0.023])
        key.imshow(np.linspace(0, 1, 100)[None, :], cmap=MATERIAL, aspect="auto")
        key.axis("off")
        for pos, val in [(0.19, hk.min()), (0.81, hk.max())]:
            ax.text(
                pos,
                -0.178,
                f"{val / SECONDS:.3g}",
                ha="right" if pos < 0.5 else "left",
                va="center",
                fontsize=8,
                color=NAVY,
                transform=ax.transAxes,
            )
    else:
        ax.text(
            0.5,
            -0.18,
            "Specified heads at the left and right cell centres",
            ha="center",
            fontsize=8.2,
            color=BLUE,
            transform=ax.transAxes,
        )
    _block(fig.add_axes([0.548, 0.493, 0.425, 0.472]), c)
    info = fig.add_axes([0.549, 0.031, 0.416, 0.396])
    info.axis("off")
    info.set(xlim=(0, 1), ylim=(0, 1))
    info.text(0, 0.965, c.aquifer + " aquifer", color=NAVY, fontsize=12, weight="bold")
    info.axhline(0.91, color="#aabfce", lw=0.9)
    kval = f"{hk.min() / SECONDS:.3g}" + (
        f" – {hk.max() / SECONDS:.3g}" if hk.max() > hk.min() else ""
    )
    items = [
        ("Grid", f"{c.n} × {c.n}   ·   Δx = Δy = {c.dx:.2f} m"),
        ("Head gradient", f"{c.gradient:.4f}   ·   nₑ = {c.porosity:.2f}"),
        ("K   ·   " + K_TYPES[c.field], kval + " m/s"),
        ("River stage", f"{c.river_stage:.2f} m" if c.river else "No river"),
    ]
    if c.wells:
        if len(c.wells) == 1:
            x, y = c.centres[0]
            items.insert(1, ("Well centre", f"({x:.1f}, {y:.1f}) m"))
        else:
            items.insert(1, ("Total abstraction", f"{c.total_q:g} m³/d"))
        items.append(("Travel times", ", ".join(f"{d:g}" for d in c.days) + " d"))
    else:
        items.insert(1, ("Side boundaries", "Specified heads"))
        items.append(("Flow model", "Steady state"))
    for j, (label, val) in enumerate(items):
        y = 0.775 - j * 0.145
        info.text(0, y, label, fontsize=8.8, color="#455f74")
        info.text(1, y, val, ha="right", fontsize=9, color=NAVY, weight="normal")
    return fig


@dataclass
class View:
    extent: str = "Capture zone"
    fill: str = "Head"
    contours: bool = True
    intervals: int = 12
    grid: bool = False
    paths: bool = True
    traces: int = 48
    fronts: bool = True
    dots: bool = False
    divide: bool = True
    analytical: bool = False
    analytical_times: bool = True
    analytical_divide: bool = True
    times: tuple | None = None
    elapsed: int | None = None
    well_index: int | None = None


def bounds(runs, extent, well_index=None):
    size = max(r.c.size for r in runs)
    if extent == "Whole domain" or any(not r.c.wells for r in runs):
        return (0, size), (0, size)
    sets = []
    for r in runs:
        c = r.c
        focused = well_index is not None and extent in ("Travel times", "Well cell")
        tracks = (r.tracks[well_index],) if focused else r.tracks
        locations = (c.centres[well_index],) if focused else c.centres
        if extent == "Capture zone":
            for p in tracks:
                # Only extrema are needed. Avoid stacking several million path points.
                for path in p.paths:
                    sets.append(np.array([path[:, :2].min(axis=0), path[:, :2].max(axis=0)]))
        elif extent != "Well cell":
            sets.extend(p.points(t) for p in tracks for t in c.days)
        margin = 6 if extent == "Well cell" else 2
        for centre in locations:
            sets.append(np.array(centre) + np.array([[-1, -1], [1, 1]]) * margin * c.dx)
    pts = np.vstack(sets)
    lo, hi = np.nanmin(pts, axis=0), np.nanmax(pts, axis=0)
    mid = (lo + hi) / 2
    delta = (hi - lo) * 0.62
    delta[1] = max(delta[1], delta[0] * 0.52)
    delta[0] = max(delta[0], delta[1] * 1.12)
    return tuple((max(0.0, a), min(size, b)) for a, b in zip(mid - delta, mid + delta))


def _heads(fig, ax, r, opt, lim, scale=None):
    c = r.c
    if opt.fill == "Head":
        kw = {} if scale is None else {"vmin": scale[0], "vmax": scale[1]}
        im = ax.imshow(
            r.heads,
            extent=(0, c.size, 0, c.size),
            origin="upper",
            cmap=HEAD,
            interpolation="nearest",
            **kw,
        )
        _colorbar(fig, ax, im, "Hydraulic head (m)")
    if opt.fill == "Conductivity":
        _material(ax, c, r.hk, fig)
    if opt.contours:
        # Select a legible interval using the actual visible head range.
        ix = (c.x >= lim[0][0]) & (c.x <= lim[0][1])
        iy = (c.y >= lim[1][0]) & (c.y <= lim[1][1])
        local = r.heads[np.ix_(iy, ix)]
        if local.size < 2 or np.ptp(local) <= 1.0e-10:
            return
        lev = MaxNLocator(opt.intervals, steps=[1, 2, 2.5, 5, 10]).tick_values(
            local.min(), local.max()
        )
        cs = ax.contour(
            c.x, c.y, r.heads, levels=lev, colors="#42586b", linewidths=0.65, alpha=0.84, zorder=2
        )
        fmt = "%.2f" if lev[1] - lev[0] >= 0.01 else "%.4f"
        # Automatic labels would be distributed across the whole model, even
        # on a small zoom. Place them within visible margins, away from WEL.
        pos, placed = [], []
        origin = np.array([lim[0][0], lim[1][0]])
        span = np.array([np.ptp(v) for v in lim])
        for i, path in enumerate(cs.get_paths()):
            v = path.vertices
            u = (v - origin) / span
            ok = ((u > 0.09) & (u < 0.91)).all(axis=1)
            for centre in c.centres:
                ok &= np.linalg.norm((v - centre) / span, axis=1) > 0.115
            if placed:
                for prior in placed:
                    ok &= np.linalg.norm(u - prior, axis=1) > 0.105
            if not ok.any():
                continue
            target = np.array([0.5, 0.15 if i % 2 else 0.85])
            index = np.argmin(np.sum((u[ok] - target) ** 2, axis=1))
            placed.append(u[ok][index])
            pos.append(v[ok][index])
        if pos:
            for label in ax.clabel(
                cs, fmt=fmt, inline=True, fontsize=7.6, inline_spacing=3, manual=pos
            ):
                label.set_zorder(5.5)
                label.set_path_effects(
                    [pe.withStroke(linewidth=2.1, foreground="white", alpha=0.85)]
                )


def _line(color, text, **kw):
    return Line2D([], [], label=text, color=color, **kw)


def _legend(ax, handles, ncol=4):
    if not handles:
        return
    ax.legend(
        handles=handles,
        ncol=ncol,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.05),
        borderaxespad=2.45,
        fontsize=8.4,
        frameon=False,
        labelcolor=NAVY,
        columnspacing=1.3,
        handlelength=2.4,
        handletextpad=0.6,
    )


def _tracks(ax, r, opt, handles):
    """Draw each release group independently. Time colours are shared by all wells."""
    c = r.c
    selected = tuple(p for i, p in enumerate(r.tracks) if opt.well_index in (None, i))
    if not selected:
        return
    edge = extremal_paths(r) if c.simple else ()
    paths_enabled = opt.paths and opt.traces > 0
    for p in selected:
        now = p.points(opt.elapsed) if opt.elapsed is not None else None
        if paths_enabled:
            every = max(1, int(np.ceil(len(p.paths) / opt.traces)))
            traces = []
            for j in range(0, len(p.paths), every):
                path = p.paths[j]
                if now is None:
                    traces.append(path[:, :2])
                else:
                    part = path[path[:, 2] <= opt.elapsed, :2]
                    if np.isfinite(now[j]).all():
                        part = np.vstack([part, now[j]])
                    traces.append(part)
            lc = LineCollection(
                traces, colors=DARK, linewidths=0.72, alpha=0.63 if every > 1 else 0.35, zorder=4.5
            )
            ax.add_collection(lc, autolim=False)
        if now is not None:
            ax.scatter(*now.T, zorder=9, c=DARK, s=12, ec="white", lw=0.4)
    if paths_enabled:
        handles.append(_line(DARK, "Backward paths", lw=1))
    if opt.elapsed is not None:
        handles.append(_line(DARK, f"At {opt.elapsed:g} d", marker="o", ms=5, ls=""))
    if opt.divide and edge and opt.elapsed is None:
        for path in edge:
            ax.plot(*path[:, :2].T, color=DARK, lw=1.65, zorder=5, path_effects=HALO)
        handles.append(_line(DARK, "Outer paths", lw=2))
    if c.simple and opt.divide and (a := stagnation(r)) is not None:
        ax.scatter(c.wx + a, c.wy, s=39, marker="D", fc=DARK, ec="white", lw=0.9, zorder=9)
        handles.append(_line(DARK, "Head saddle", marker="D", ms=5, ls=""))
    analytical = opt.analytical and c.simple
    if analytical and opt.analytical_divide:
        ref = reference(c)
        x, y = ref.envelope(c.wx)
        ax.plot(x + c.wx, y + c.wy, color=REF, lw=1.6, ls=(0, (5, 3)), path_effects=HALO, zorder=6)
        ax.scatter(
            c.wx + ref.stagnation, c.wy, s=66, marker="o", fc="none", ec=REF, lw=1.5, zorder=9
        )
        handles.append(_line(REF, "Grubb divide", ls="--", marker="o", mfc="none", ms=6, lw=1.6))
    if opt.fronts or opt.dots or (analytical and opt.analytical_times):
        for i, t in enumerate(c.days):
            if opt.times is not None and t not in opt.times:
                continue
            color = ISO[i]
            for p in selected:
                if opt.fronts:
                    xy = p.isochrone(t)
                    ax.plot(*xy.T, color=color, lw=2.1, path_effects=HALO, zorder=7)
                if opt.dots:
                    ax.scatter(*p.points(t).T, s=8, c=color, lw=0, zorder=8.2)
            if analytical and opt.analytical_times:
                try:
                    x, y = reference(c).isochrone(t)
                    ax.plot(
                        x + c.wx,
                        y + c.wy,
                        color=NAVY,
                        ls=(0, (3, 3)),
                        lw=1.25,
                        zorder=8,
                        path_effects=[pe.withStroke(linewidth=3, foreground="white")],
                    )
                except ValueError:
                    continue  # The app shows why this reference is unavailable.
            if opt.fronts or opt.dots:
                handles.append(_line(color, f"{t:g} d", lw=2.2))
            elif analytical and opt.analytical_times:
                ax.annotate(
                    f"{t:g} d",
                    (x.min() + c.wx, c.wy),
                    xytext=(0, 5),
                    textcoords="offset points",
                    fontsize=7.5,
                    color=NAVY,
                    clip_on=True,
                    path_effects=HALO,
                )
        if analytical and opt.analytical_times and opt.times != ():
            handles.append(
                _line(NAVY, "Dupuit time" if c.unconfined else "Bear & Jacobs", ls="--", lw=1.4)
            )


def plan(r, opt, title, lim=None, scale=None):
    c = r.c
    lim = bounds([r], opt.extent, opt.well_index) if lim is None else lim
    fig = Figure(figsize=(9.0, 7.15))
    ax = fig.subplots()
    _axes(ax)
    ax.set(xlim=lim[0], ylim=lim[1])
    _heads(fig, ax, r, opt, lim, scale)
    if opt.grid:
        _grid(ax, c)
    _boundary(ax, c, opt.extent in ["Well cell", "Travel times"], opt.well_index)
    handles = []
    if c.wells:
        if len(c.wells) > 1 and opt.well_index is not None:
            handles.append(_line(WELL, f"Selected W{opt.well_index + 1}", marker="o", ms=6, ls=""))
            if any(
                j != opt.well_index and lim[0][0] <= x <= lim[0][1] and lim[1][0] <= y <= lim[1][1]
                for j, (x, y) in enumerate(c.centres)
            ):
                handles.append(_line(WELL, "Other wells", marker="o", mfc="white", ms=6, ls=""))
        else:
            handles.append(
                _line(WELL, "Well" if len(c.wells) == 1 else "Wells", marker="o", ms=6, ls="")
            )
    if c.river:
        handles.append(_line(RIV, "River", lw=2.3))
    _tracks(ax, r, opt, handles)
    ax.set_title(title, pad=11, fontsize=11.4, weight="bold", color=NAVY)
    _legend(ax, handles, 4)
    return fig


def budget_plot(runs):
    # Split bars plot magnitudes. Outflows are displayed below the zero line.
    fig = Figure(figsize=(8.0, 3.8))
    ax = fig.subplots()
    terms, labels = ["CHD"], ["Specified heads"]
    wells = max(len(run.c.wells) for run in runs)
    if wells:
        terms.append("WEL")
        labels.append("Pumping well" if wells == 1 else "Pumping wells (total)")
    if any(run.c.river for run in runs):
        terms.append("RIV")
        labels.append("River")
    x = np.arange(len(terms))
    width = 0.30 if len(runs) > 1 else 0.42
    handles = []
    maxrate = max(v for run in runs for pair in run.budget.values() for v in pair)
    for i, run in enumerate(runs):
        offset = (i - (len(runs) - 1) / 2) * (width + 0.025)
        for j, term in enumerate(["IN", "OUT"]):
            color = (["#216fa1", "#c46728"], ["#77b6da", "#f2aa66"])[i][j]
            y = np.array([run.budget.get(k, (0.0, 0.0))[j] for k in terms]) * (1 - 2 * j)
            bars = ax.bar(x + offset, y, width=width, color=color, zorder=3)
            for bar, val in zip(bars, y):
                if val:
                    ax.text(
                        bar.get_x() + width / 2,
                        val + np.sign(val) * maxrate * 0.035,
                        f"{abs(val):,.1f}",
                        ha="center",
                        va="bottom" if val > 0 else "top",
                        color=NAVY,
                        fontsize=8,
                    )
            prefix = ["A · ", "B · "][i] if len(runs) == 2 else ""
            handles.append(Patch(fc=color, label=prefix + term))
    ax.set_xticks(x, labels)
    ax.set_ylim(-1.25 * maxrate, 1.25 * maxrate)
    ax.set_ylabel("Flow rate (m³/d)", color=NAVY, fontsize=9)
    ax.tick_params(labelsize=9, colors=NAVY)
    ax.spines[["top", "right"]].set_visible(False)
    ax.axhline(0, color=NAVY, lw=0.9)
    ax.grid(axis="y", lw=0.6, alpha=0.27)
    ax.set_title("Groundwater budget", weight="bold", fontsize=11.4, color=NAVY, pad=10)
    _legend(ax, handles)
    return fig


def _comparison_wells(ax, a, b, palette):
    """Share one ID for equal, collocated wells. Identify moved wells by run."""
    multiple = max(len(a.c.wells), len(b.c.wells)) > 1
    labels = []
    for r, name, marker, colour in zip((a, b), "AB", ("o", "+"), palette):
        for j, centre in enumerate(r.c.centres):
            ax.scatter(
                *centre,
                marker=marker,
                s=66,
                linewidths=1.6,
                color=colour,
                path_effects=HALO,
                zorder=10 if name == "A" else 11,
            )
            if multiple:
                same = j < min(len(a.c.centres), len(b.c.centres)) and np.allclose(
                    a.c.centres[j], b.c.centres[j], rtol=0.0, atol=1e-8
                )
                if not same or name == "A":
                    text = f"W{j + 1}" if same else f"{name} W{j + 1}"
                    labels.append((centre, text, NAVY if same else colour))
    _well_labels(ax, labels)


def head_difference(a, b, extent):
    fig = Figure(figsize=(8.5, 6.6))
    ax = fig.subplots()
    c = a.c
    delta = difference(a, b)
    peak = max(float(np.nanmax(abs(delta))), 1.0e-10)
    im = ax.imshow(
        delta,
        extent=(0, c.size, 0, c.size),
        origin="upper",
        cmap="RdBu_r",
        interpolation="nearest",
        vmin=-peak,
        vmax=peak,
    )
    lim = bounds([a, b], extent)
    ax.set(xlim=lim[0], ylim=lim[1])
    _axes(ax)
    _colorbar(fig, ax, im, "Head difference  B − A  (m)")
    _comparison_wells(ax, a, b, (NAVY, WELL))
    ax.set_title(
        "Hydraulic head difference   ·   B − A", fontsize=11.4, color=NAVY, weight="bold", pad=11
    )
    handles = []
    for r, name, marker, colour in ((a, "A", "o", NAVY), (b, "B", "+", WELL)):
        if r.c.wells:
            label = name + (" well" if len(r.c.wells) == 1 else " wells")
            handles.append(_line(colour, label, marker=marker, ls="", mew=1.5))
    _legend(ax, handles)
    return fig


def compare_tracks(a, b, extent, path_count=24):
    fig = Figure(figsize=(8.7, 6.6))
    ax = fig.subplots()
    _axes(ax)
    lim = bounds([a, b], extent)
    ax.set(xlim=lim[0], ylim=lim[1])
    ax.grid(alpha=0.22, lw=0.7)
    handles = []
    days_a = set(a.c.days) if a.tracks else set()
    days_b = set(b.c.days) if b.tracks else set()
    days = sorted(days_a | days_b)
    colors = ISO + ["#98641e", "#2e7fb4", "#80355b", "#614229", "#007a95"]
    for r, name, ls, shade in [(a, "A", "-", DARK), (b, "B", "--", REF)]:
        c = r.c
        for p in r.tracks:
            if path_count:
                step = max(1, int(np.ceil(len(p.paths) / path_count)))
                ax.add_collection(
                    LineCollection(
                        [path[:, :2] for path in p.paths[::step]],
                        colors=shade,
                        linewidths=0.65,
                        alpha=0.4,
                        linestyles=ls,
                    ),
                    autolim=False,
                )
            for t in c.days:
                ax.plot(
                    *p.isochrone(t).T,
                    color=colors[days.index(t)],
                    ls=ls,
                    lw=1.95,
                    path_effects=HALO,
                    zorder=5 if name == "A" else 6,
                )
        if path_count and c.simple:
            for edge in extremal_paths(r):
                ax.plot(*edge[:, :2].T, color=shade, lw=1.45, ls=ls, zorder=4)
        if c.river:
            ax.plot(*np.array(c.river).T, color=RIV, ls=ls, lw=2.2, zorder=3)
        if not (a.tracks and b.tracks):
            for x in (c.dx / 2, c.size - c.dx / 2):
                ax.plot([x, x], [0, c.size], color=shade, ls=ls, lw=1.3, zorder=2)
        marker = ("o" if name == "A" else "+") if c.wells else ""
        label = "A · Reference" if name == "A" else "B · Comparison"
        if not c.wells:
            label += " (flow only)"
        handles.append(_line(shade, label, ls=ls, marker=marker, lw=1.5))
    _comparison_wells(ax, a, b, (DARK, REF))
    for j, t in enumerate(days):
        tag = "" if t in days_a and t in days_b else (" · A" if t in days_a else " · B")
        handles.append(_line(colors[j], f"{t:g} d" + tag, lw=2))
    if a.c.river or b.c.river:
        handles.append(_line(RIV, "River", lw=2.2))
    title = "Backward tracking" if (a.tracks or b.tracks) else "Flow boundaries"
    ax.set_title(title + "   ·   A and B", fontsize=11.4, color=NAVY, weight="bold", pad=11)
    _legend(ax, handles)
    return fig
