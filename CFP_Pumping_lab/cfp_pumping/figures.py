"""Plot measured model output, with a consistent coordinate system and units."""

from __future__ import annotations

import io

import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from cfp_pumping.model import HEAD
from cfp_pumping.results import COMPONENTS, HEAD_LABELS

NAVY = "#103953"
BLUE = "#1966ac"
TEAL = "#15834e"
COPPER = "#b74b21"
PURPLE = "#7758ab"
INK = "#253e50"
PUMP = "#bf3139"
RUN_COLORS = [BLUE, "#cb620e", "#27874c", "#bf3553", "#7954a6", "#007f85", "#846335"]
OBS_COLORS = [PUMP, BLUE, TEAL]
MARKS = ["D", "o", "s"]
LAM, TURB = "#37824f", "#dc7229"
C_MAP = LinearSegmentedColormap.from_list(
    "aquifer", ["#f5fbfb", "#c6e7ea", "#62bbca", "#2776a6", "#113966"]
)
TIME = {"s": 1, "min": 60, "h": 3600, "d": 86400}


def duration(s):
    d, s = divmod(int(s), 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return (
        " ".join(f"{v} {u}" for v, u in ((d, "d"), (h, "h"), (m, "min"), (s, "s")) if v)
        or "0 min"
    )


def canvas(width=10, height=4.4):
    return Figure(
        figsize=(width, height), dpi=110, layout="constrained", facecolor="white"
    )


def axis(ax, title="", x="", y="", grid=True):
    ax.set(title="", xlabel=x, ylabel=y)
    if title:
        ax.set_title(
            title, loc="left", fontsize=12, color=NAVY, fontweight="bold", pad=10
        )
    ax.set_axisbelow(True)
    if grid:
        ax.grid(True, linewidth=0.65, color="#dfe8ec")
    for s in ax.spines.values():
        s.set_color("#abc1cc")
    ax.tick_params(labelsize=9, colors=INK)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
    ax.margins(x=0.025, y=0.08)


def below(ax, n=3):
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.19),
        ncol=n,
        fontsize=9,
        frameon=False,
        handlelength=2.2,
        handletextpad=0.55,
        columnspacing=1.5,
    )


def coords(c, o):
    return [
        (c.pump_x, 0),
        (c.pump_x + o.dx_pipe, 0),
        (c.pump_x + o.dx_matrix, o.dy_matrix),
    ]


def overlay(ax, c, o, grid=False, labels=False):
    XE, YE, XC = c.grid.xe, c.grid.ye, c.grid.xc
    if grid:
        ax.vlines(
            XE, YE[-1], YE[0], colors="#6a97ae", linewidth=0.35, alpha=0.44, zorder=1.1
        )
        ax.hlines(
            YE, XE[0], XE[-1], colors="#6a97ae", linewidth=0.35, alpha=0.44, zorder=1.1
        )
    for x, x1, x2 in [(XC[0], XE[0], XE[1]), (XC[-1], XE[-2], XE[-1])]:
        ax.axvspan(x1, x2, color="#5f9dd2", alpha=0.9, lw=0)
        if labels:
            ax.text(
                x - np.sign(x) * 0.075 * XC[-1],
                YE[0] * (-0.43 if o.dy_matrix >= 0 else 0.43),
                "Specified head",
                rotation=90,
                color=BLUE,
                ha="center",
                va="center",
                fontsize=9,
                backgroundcolor="#f1f8fb",
            )
    ax.plot(
        c.nodes_x, np.zeros(len(c.cols)), lw=2.0, c=NAVY, marker=".", ms=4, zorder=4
    )
    for side, x in [("left", XC[0]), ("right", XC[-1])]:
        mode = c.mode(side)
        if mode != "None":
            direct = mode == "Direct"
            ax.scatter(
                x,
                0,
                marker="s" if direct else "o",
                s=78,
                facecolor=NAVY if direct else "white",
                edgecolors="white" if direct else NAVY,
                clip_on=False,
                zorder=5,
            )
    pts = coords(c, o)
    ax.plot(
        [c.pump_x, pts[2][0], pts[2][0]],
        [0, 0, o.dy_matrix],
        ls="--",
        lw=1,
        c=TEAL,
        zorder=3,
    )
    for j, (x, y) in enumerate(pts):
        ax.scatter(
            x,
            y,
            marker=MARKS[j],
            s=64 if j == 0 else 56,
            color=OBS_COLORS[j],
            edgecolor="white",
            linewidth=1,
            zorder=8 - j,
            clip_on=False,
        )


def setup(c, o, grid=False):
    XE, YE, XC = c.grid.xe, c.grid.ye, c.grid.xc
    fig = canvas(11, 4.35)
    a, b = fig.subplots(1, 2, width_ratios=[1.05, 1])
    for ax in [a, b]:
        ax.set_facecolor("#f0f7f9")
        overlay(ax, c, o, grid, ax == a)
        axis(
            ax,
            "Aquifer and boundaries" if ax == a else "Observation geometry",
            "x [m]",
            "y [m]" if ax == a else "Offset from conduit [m]",
            False,
        )
        ax.xaxis.set_major_locator(MaxNLocator(6, integer=True))
    a.set(xlim=(XE[0], XE[-1]), ylim=(YE[-1], YE[0]))
    a.set_aspect("equal", adjustable="box")
    a.text(0, 0.87 * YE[0], "No flow", ha="center", fontsize=9, color=INK)
    a.text(0, -0.91 * YE[0], "No flow", ha="center", fontsize=9, color=INK)
    for side in (-1, 1):
        xa, xb = (c.nodes_x[0], XC[0]) if side < 0 else (c.nodes_x[-1], XC[-1])
        gap = abs(xa - xb)
        if gap:
            a.annotate(
                "",
                (xa, 0.57 * YE[0]),
                (xb, 0.57 * YE[0]),
                arrowprops=dict(arrowstyle="<->", color="#476677", lw=1),
            )
            a.text(
                side * min(0.78 * XC[-1], abs((xa + xb) / 2)),
                0.63 * YE[0],
                f"{gap} m",
                fontsize=9,
                color=INK,
                ha="center",
            )
        else:
            a.text(
                XC[-1] * 0.70 * side,
                0.62 * YE[0],
                c.mode("left" if side < 0 else "right"),
                fontsize=9,
                color=NAVY,
                ha="center",
            )
    a.text(
        0,
        YE[0] * (0.26 if o.dy_matrix < 0 else -0.26),
        f"{c.nodes_x[-1] - c.nodes_x[0]} m conduit",
        fontsize=9,
        ha="center",
        color=NAVY,
    )
    pts = coords(c, o)
    xx = [p[0] for p in pts]
    extra = max(35, 0.23 * (max(xx) - min(xx)))
    b.set(
        xlim=(min(xx) - extra, max(xx) + extra),
        ylim=(
            min(0, o.dy_matrix) - max(20, abs(o.dy_matrix) * 0.4),
            max(0, o.dy_matrix) + max(20, abs(o.dy_matrix) * 0.4),
        ),
    )
    for i, pt in enumerate(pts):
        offset = 13 * np.sign(o.dy_matrix) if i == 2 else -18 * np.sign(o.dy_matrix)
        b.annotate(
            ["P", "C", "M"][i],
            pt,
            xytext=(0, offset),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=10,
            color=OBS_COLORS[i],
            weight="bold",
        )
    b.set_xlabel("x [m]  /  local view, axes scaled independently")
    fig.legend(
        handles=[
            Line2D([], [], linestyle="", marker=m, color=co, label=lab, markersize=7)
            for m, co, lab in zip(
                MARKS,
                OBS_COLORS,
                ["P   Pump", "C   Conduit observation", "M   Matrix observation"],
            )
        ],
        loc="outside lower center",
        ncols=3,
        fontsize=9,
        frameon=False,
    )
    return fig


def comparison_key(fig, *, contour=False, previous_time=None):
    """Keep the difference between line styles visible in exported figures."""
    label = "previous_run"
    if previous_time is not None:
        label += "  /  " + duration(previous_time)
    fig.legend(
        handles=[
            Line2D([], [], color=INK, lw=1.8, label="current_run"),
            Line2D(
                [],
                [],
                color=COPPER if contour else INK,
                ls="--",
                lw=1.8,
                alpha=0.60,
                label=label,
            ),
        ],
        loc="outside upper center",
        ncols=2,
        frameon=False,
        fontsize=9,
    )


def signal_axis(ax, r, units="h", log=False, *, previous=None):
    scale = TIME[units]
    t = r.t / scale
    split = t[r.stop]
    if log:
        ax.set_xscale("log")
    lo = t[1] if log else 0
    if log and previous is not None:
        lo = min(lo, previous.t[1] / scale)
    ax.set_xlim(lo, t[-1])
    ax.axvspan(lo, split, color="#f7e9dd", alpha=0.66, zorder=-2, lw=0)
    ax.axvline(split, color=COPPER, ls="--", lw=1)
    ax.set_xlabel(f"Elapsed time [{units}]")


DERIV_LABEL = r"$\mathrm{d}s/\mathrm{d}\ln t$ [m]"


# Blue drawdown and red derivative. Keep the same dark, medium and light
# shades for pump, conduit and matrix, even when a location is deselected.
DRAWDOWN_COLORS = ("#10376D", "#1766AF", "#4096CC")
DERIV_COLORS = ("#84152D", "#CA2836", "#ED5A60")
DERIV_NAMES = ("Pump", "Conduit", "Matrix")
DERIV_WIDTHS = (2.1, 1.8, 2.1)


def derivative_grid(ax):
    ax.set_axisbelow(True)
    ax.grid(which="major", linewidth=0.7, alpha=0.42, color="#b0b0b0")
    ax.grid(which="minor", linewidth=0.4, alpha=0.18, color="#b0b0b0")
    ax.tick_params(colors="black")
    ax.xaxis.label.set_color("black")
    ax.yaxis.label.set_color("black")
    for spine in ax.spines.values():
        spine.set_color("black")


def _diagnostic(r, h, curve, selected, units, previous=None):
    """Show positive samples on their native pumping clocks. Mask all gaps."""
    fig = Figure(figsize=(10, 6.65), dpi=110, facecolor="white")
    ax = fig.subplots()
    low, high, xmin, xmax = np.inf, 0.0, np.inf, 0.0
    runs = [(r, h, curve)]
    if previous is not None:
        runs.append(previous)
    for is_ref, (run, heads, (td, slopes)) in enumerate(runs):
        tx = run.t[1 : run.stop + 1] / TIME[units]
        xmin, xmax = min(xmin, tx[0]), max(xmax, tx[-1])
        for j in selected:
            drawdown = heads[0, j] - heads[1 : run.stop + 1, j]
            for x, values, symbol, style, colors in (
                (tx, drawdown, "s", "--" if is_ref else "-", DRAWDOWN_COLORS),
                (
                    td / TIME[units],
                    slopes[:, j],
                    "d",
                    "-." if is_ref else "--",
                    DERIV_COLORS,
                ),
            ):
                y = np.ma.masked_less_equal(values, 0)
                if y.count():
                    low, high = min(low, float(y.min())), max(high, float(y.max()))
                ax.plot(
                    x,
                    y,
                    color=colors[j],
                    lw=1.6 if is_ref else DERIV_WIDTHS[j],
                    ls=style,
                    alpha=0.56 if is_ref else 1,
                    label="_nolegend_" if is_ref else f"{symbol} {DERIV_NAMES[j]}",
                )
    ax.set_xscale("log")
    ax.set_xlim(xmin, xmax)
    ax.set_ylim((low / 2, high * 2) if high > 0 else (1e-8, 1))
    ax.set_yscale("log")
    if high == 0:
        ax.text(
            0.5,
            0.5,
            "No positive values",
            transform=ax.transAxes,
            ha="center",
            va="center",
            backgroundcolor="white",
        )
    ax.set_ylabel("Drawdown and derivative $s$, $d$ [m]", fontsize=10)
    ax.set_xlabel(f"Time since pumping started [{units}]", fontsize=10)
    derivative_grid(ax)
    ax.tick_params(labelsize=9)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.14),
        ncol=len(selected),
        frameon=False,
        fontsize=9,
    )
    fig.subplots_adjust(left=0.11, right=0.97, top=0.97, bottom=0.22)
    return fig


def plot_derivatives(
    ax, r, curves, selected, units="h", window="Full test", *, reference=False
):
    """Keep the signed slopes on separate segments at shutoff."""
    if not reference:
        ax.axhline(0, color="#5C6974", ls=":", lw=1.2, zorder=0)
    lines = []
    for phase, (times, data) in curves.items():
        if window not in ("Full test", phase):
            continue
        tx = (times - (r.t[r.stop] if window == "Recovery" else 0)) / TIME[units]
        for j in selected:
            (line,) = ax.plot(
                tx,
                data[:, j],
                c=DERIV_COLORS[j],
                lw=DERIV_WIDTHS[j],
                ls="-." if reference else "--",
                alpha=0.56 if reference else 1,
                label="_nolegend_" if reference else f"d {DERIV_NAMES[j]}",
            )
            lines.append(line)
    return lines[: len(selected)]


def response(
    r,
    obs,
    units="h",
    mode="Drawdown",
    log=False,
    selected=(0, 1, 2),
    window="Full test",
    method=None,
    spacing=0.2,
    diagnostic=False,
    *,
    previous=None,
    early=False,
):
    from cfp_pumping.derivatives import series

    if mode != "Drawdown":
        method = None
    h = r.heads(obs)
    if previous is not None:
        ref, receivers = previous
        if method and not ref.case.early_steps:
            previous = None
    if method and window == "Pumping" and diagnostic:
        return _diagnostic(
            r,
            h,
            series(r, obs, method, spacing)["Pumping"],
            selected,
            units,
            None
            if previous is None
            else (
                ref,
                ref.heads(receivers),
                series(ref, receivers, method, spacing)["Pumping"],
            ),
        )
    if method:
        fig = canvas(10, 7.1)
        top, ax, bottom = fig.subplots(3, 1, sharex=True, height_ratios=[1, 3.35, 2.7])
    else:
        fig = canvas(10, 5.25)
        top, ax = fig.subplots(2, 1, sharex=True, height_ratios=[1, 3.8])
        bottom = ax
    t = r.t / TIME[units]
    first = r.stop if window == "Recovery" else 0
    last = r.stop + 1 if window == "Pumping" else len(t)
    t = t - t[first]
    s = slice(first + int(log), last)
    # Keep station symbols visible when a long run is zoomed to its first hour.
    mark_stride = max(1, len(t[s]) // 16)
    if early:
        visible = np.searchsorted(t[s], 3600 / TIME[units], side="right")
        mark_stride = max(1, int(visible) // 8)
    q = -r.rates.Well.to_numpy()
    if window == "Recovery":
        q = q.copy()
        q[r.stop] = 0
    axis(top, "Pumping schedule", y="Q [m³/s]")
    top.step(t[s], q[s], where="pre", c=COPPER, lw=1.9)
    top.set_ylim(0, (q.max() or 0.0005) * 1.35)
    top.yaxis.set_major_locator(MaxNLocator(nbins=3))
    top.tick_params(labelbottom=False)
    axis(ax, "", y="Drawdown [m]" if mode == "Drawdown" else "Hydraulic head [m]")
    for j in selected:
        vals = h[0, j] - h[:, j] if mode == "Drawdown" else h[:, j]
        if method:
            ax.plot(
                t[s],
                vals[s],
                c=DRAWDOWN_COLORS[j],
                lw=DERIV_WIDTHS[j],
                ls="-",
                label=f"s {DERIV_NAMES[j]}",
            )
            continue
        color = OBS_COLORS[j]
        ax.plot(
            t[s],
            vals[s],
            c=color,
            lw=1.85,
            label=HEAD_LABELS[j],
            ls="-",
            markevery=mark_stride,
            marker=MARKS[j],
            ms=3.5,
            mfc="white",
        )
        ax.scatter(
            t[r.stop],
            vals[r.stop],
            marker=MARKS[j],
            c=color,
            s=32,
            edgecolor="white",
            zorder=4,
        )
    if mode == "Drawdown":
        ax.invert_yaxis()
    if method:
        axis(bottom, "", y=DERIV_LABEL)
        for panel in (ax, bottom):
            derivative_grid(panel)
        slopes = plot_derivatives(
            bottom, r, series(r, obs, method, spacing), selected, units, window
        )
    if window == "Full test":
        comparison = previous[0] if previous else None
        signal_axis(ax, r, units, log, previous=comparison)
        if method:
            ax.set_xlabel("")
            signal_axis(bottom, r, units, log, previous=comparison)
    else:
        if log:
            ax.set_xscale("log")
        ax.set_xlim(t[s][0], t[s][-1])
        title = (
            "Time since shutoff" if window == "Recovery" else "Time since pumping began"
        )
        bottom.set_xlabel(f"{title} [{units}]")
    if previous is not None:
        if not method:
            comparison_key(fig)
        # Keep separate model clocks, including recovery's origin at each shutoff.
        at = ref.stop if window == "Recovery" else 0
        end = ref.stop + 1 if window == "Pumping" else len(ref.t)
        span = slice(at + int(log), end)
        xt = (ref.t - ref.t[at]) / TIME[units]
        flow = -ref.rates.Well.to_numpy().copy()
        if window == "Recovery":
            flow[ref.stop] = 0
        top.step(
            xt[span],
            flow[span],
            where="pre",
            color=COPPER,
            ls="--",
            lw=1.65,
            alpha=0.60,
        )
        top.set_ylim(0, (max(q.max(), flow.max()) or 0.0005) * 1.35)
        reference_heads = ref.heads(receivers)
        for j in selected:
            vals = (
                reference_heads[0, j] - reference_heads[:, j]
                if mode == "Drawdown"
                else reference_heads[:, j]
            )
            ax.plot(
                xt[span],
                vals[span],
                c=(DRAWDOWN_COLORS if method else OBS_COLORS)[j],
                lw=1.65,
                ls="--",
                alpha=0.60,
                label="_nolegend_",
            )
        if method:
            plot_derivatives(
                bottom,
                ref,
                series(ref, receivers, method, spacing),
                selected,
                units,
                window,
                reference=True,
            )
        ax.set_xlim(min(t[s][0], xt[span][0]), max(t[s][-1], xt[span][-1]))
    if early:
        left, right = ax.get_xlim()
        if left < 3600 / TIME[units]:
            ax.set_xlim(left, min(right, 3600 / TIME[units]))
    if method:
        drawdowns, _ = ax.get_legend_handles_labels()
        fig.legend(
            handles=[line for pair in zip(drawdowns, slopes) for line in pair],
            ncols=len(selected),
            loc="outside lower center",
            frameon=False,
            fontsize=9,
        )
    else:
        below(ax)
    return fig


def spatial_bounds(r, dd):
    """Range for the whole run, relative to each cell's own steady head."""
    if dd:
        # Reduce over time first to avoid allocating a second head cube.
        peak = float(np.max(r.matrix[0] - np.min(r.matrix, axis=0)))
        return 0.0, max(peak, 1e-6)
    return min(float(r.matrix.min()), HEAD - 1e-6), HEAD


def _drawdown_ticks(peak):
    """Choose a rounded spacing giving about ten intervals over the whole run."""
    if peak <= 0:
        return np.array([0.0])
    decade = 10.0 ** np.floor(np.log10(peak))
    choices = decade * np.array([1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) / 10
    step = choices[np.argmin(np.abs(peak / choices - 10))]
    count = int(np.floor(peak / step + 1e-10))
    ticks = step * np.arange(count + 1)
    # Do not let round-off in a top tick expand the colour axis.
    ticks[-1] = min(ticks[-1], peak)
    return ticks


def drawdown_levels(peak, low, high):
    """Only interior crossings of the run's fixed, rounded contour levels."""
    levels = _drawdown_ticks(peak)[1:]
    eps = 1e-11 * peak
    return levels[(levels > low + eps) & (levels < high - eps)]


def _contour_text(step):
    """Use matching precision for colour ticks and contour labels."""
    rounded = np.format_float_positional(step, precision=2, fractional=False, trim="-")
    digits = len(rounded.partition(".")[2])

    def label(value):
        if step >= 1e4 or (digits > 4 and abs(value) < 1e-3):
            return f"{round(float(value), digits):g}"
        # Preserve small differences even for heads on a high datum.
        return f"{value:.{digits}f}"

    return label


def _label_contours(ax, lines, receivers, formatter, stride):
    """Label one visible branch per level, clear of the pipe and stations."""
    ax.apply_aspect()
    occupied = list(ax.transLimits.transform(receivers))
    pipe_y = occupied[0][1]
    points = []
    for k, path in enumerate(lines.get_paths()[::stride]):
        if not len(path.vertices):
            continue
        x, y = ax.transLimits.transform(path.vertices).T
        ok = (x > 0.07) & (x < 0.93) & (y > 0.05) & (y < 0.95)
        ok &= np.abs(y - pipe_y) > 0.019
        for u, v in occupied:
            ok &= (np.abs(x - u) > 0.105) | (np.abs(y - v) > 0.06)
        if not ok.any():
            continue
        # Alternate sides so the inner levels remain legible on a narrow cone.
        score = (x - (0.32, 0.68, 0.5)[k % 3]) ** 2 + (y - (0.25, 0.75)[k % 2]) ** 2
        index = int(np.argmin(np.where(ok, score, np.inf)))
        points.append(path.vertices[index])
        occupied.append((x[index], y[index]))
    if points:
        labels = ax.clabel(
            lines,
            manual=points,
            fmt=formatter,
            fontsize=8,
            inline=False,
            use_clabeltext=True,
        )
        for label in labels:
            label.set_bbox(dict(fc="white", ec="none", alpha=0.86, pad=0.7))


def spatial(
    r,
    o,
    i,
    mode="Drawdown",
    grid=False,
    stable=True,
    zoom=False,
    contours=True,
    *,
    axes=None,
    color_axis=None,
    bounds=None,
    previous=None,
):
    c = r.case
    XE, YE, XC, YC = c.grid.xe, c.grid.ye, c.grid.xc, c.grid.yc
    dd = mode == "Drawdown"
    data = r.matrix[0] - r.matrix[i] if dd else r.matrix[i]
    if axes is None:
        fig = canvas(9.4, 5.5)
        ax = fig.subplots()
    else:
        fig, ax = axes.figure, axes
    # The colour scale may follow the current frame. The drawdown contour
    # interval always refers to the entire run, including late recovery.
    if bounds is None and (stable or (dd and contours)):
        bounds = spatial_bounds(r, dd)
    if stable:
        low, high = bounds
    else:
        low, high = float(data.min()), float(data.max())
        if high - low < 1e-7:
            low, high = low - 1e-6, high + 1e-6
    m = ax.pcolormesh(
        XE,
        YE,
        data,
        cmap=C_MAP if dd else C_MAP.reversed(),
        vmin=low,
        vmax=high,
        rasterized=True,
    )
    lines = None
    if contours:
        if dd:
            ticks = _drawdown_ticks(bounds[1])
            formatter = _contour_text(ticks[1] if len(ticks) > 1 else 1.0)
            v = drawdown_levels(bounds[1], float(data.min()), float(data.max()))
        else:
            ticks = MaxNLocator(nbins=7).tick_values(
                float(data.min()), float(data.max())
            )
            formatter = _contour_text(ticks[1] - ticks[0])
            v = ticks[
                (ticks > data.min() + 1e-7)
                & (ticks < data.max() - 1e-7)
                & (np.abs(ticks) > 1e-6)
            ]
        if len(v) and float(np.ptp(data)) > 1e-6:
            lines = ax.contour(
                XC,
                YC,
                data,
                levels=v,
                colors="#38566c",
                linewidths=0.7,
                linestyles="solid",
            )
        if previous is not None:
            other, _, k = previous
            ref = other.matrix[0] - other.matrix[k] if dd else other.matrix[k]
            grid_ref = other.case.grid
            # Use the same physical levels on the reference run's own grid.
            levels = (
                drawdown_levels(bounds[1], float(ref.min()), float(ref.max()))
                if dd
                else v[(v > ref.min()) & (v < ref.max())]
            )
            if len(levels) and float(np.ptp(ref)) > 1e-6:
                comparison_key(
                    fig,
                    contour=True,
                    previous_time=other.t[k] if other.t[k] != r.t[i] else None,
                )
                ax.contour(
                    grid_ref.xc,
                    grid_ref.yc,
                    ref,
                    levels=levels,
                    colors=COPPER,
                    linestyles="dashed",
                    linewidths=1.05,
                    alpha=0.62,
                )
    overlay(ax, c, o, grid)
    ax.axhline(0, color="#486778", lw=0.8, ls=":", alpha=0.7)
    ax.axvline(c.pump_x + o.dx_matrix, color=TEAL, lw=1, ls=":")
    axis(ax, f"Matrix {mode.lower()}  /  {duration(r.t[i])}", "x [m]", "y [m]", False)
    ax.set(xlim=(XE[0], XE[-1]), ylim=(YE[-1], YE[0]))
    if zoom:
        xs = [v[0] for v in coords(c, o)]
        x1, x2 = min(xs) - 100, max(xs) + 100
        ax.set(
            xlim=(max(XE[0], x1), min(XE[-1], x2)),
            ylim=(
                max(YE[-1], min(0, o.dy_matrix) - 80),
                min(YE[0], max(0, o.dy_matrix) + 80),
            ),
        )
    ax.set_aspect("equal", adjustable="box")
    cb = fig.colorbar(m, ax=ax, cax=color_axis, pad=0.025, shrink=0.86)
    cb.set_label(mode + " [m]")
    cb.ax.tick_params(labelsize=9)
    if dd and contours and stable and high > 1e-6:
        cb.set_ticks(ticks, labels=[formatter(value) for value in ticks])
    if lines is not None:
        every = 2 if dd and not zoom else 1
        _label_contours(ax, lines, coords(c, o), formatter, every)
    return fig


def _section_range(*fields, dd):
    """Use only the series shown on this transect, including the pipe."""
    lo, hi = np.inf, -np.inf
    for field in fields:
        lower, upper = field.min(axis=0), field.max(axis=0)
        if dd:
            lower, upper = field[0] - upper, field[0] - lower
        lo, hi = min(lo, lower.min()), max(hi, upper.max())
    pad = max(0.06 * (hi - lo), 1e-6)
    return lo - pad, hi + pad


def sections(r, o, i, dd=True, *, stable=True, compact=False, previous=None):
    """Plot the two transects at the exact same saved output as the map."""
    c = r.case
    XC, YC, MID = c.grid.xc, c.grid.yc, c.grid.mid
    j, row, col = o.locate(c)
    if compact:
        fig = canvas(12.8, 3.8)
        a, b = fig.subplots(1, 2)
    else:
        fig = canvas(10, 6.7)
        a, b = fig.subplots(2, 1)
    # The animation already has one time stamp for the entire frame.
    stamp = "" if compact else f"  /  $t$ = {duration(r.t[i])}"
    m = r.matrix[0] - r.matrix[i] if dd else r.matrix[i]
    p = r.h[0] - r.h[i] if dd else r.h[i]
    lab = "Drawdown [m]" if dd else "Head [m]"
    axis(a, "Longitudinal section along the conduit" + stamp, "x [m]", lab)
    a.plot(XC, m[MID], color=INK, lw=1.5, label="Matrix")
    a.plot(c.nodes_x, p, color=BLUE, lw=1.8, marker=".", ms=5, label="Conduit")
    a.scatter(
        [c.pump_x], [p[c.well - 1]], c=PUMP, marker="D", s=46, zorder=5, label="Pump"
    )
    a.scatter(
        [c.nodes_x[j]], [p[j]], c=BLUE, s=45, zorder=6, edgecolor="white", label="C"
    )
    a.axvline(XC[col], color=TEAL, ls=":", lw=1.3)
    cross = f"Perpendicular section at x = {XC[col]} m"
    b.plot(YC, m[:, col], color=INK, lw=1.5, label="Matrix")
    b.scatter(
        0, p[c.cols.index(col)], color=BLUE, marker="o", label="Conduit", s=40, zorder=5
    )
    b.scatter(
        YC[row],
        m[row, col],
        c=TEAL,
        s=46,
        marker="s",
        label="M",
        zorder=5,
        edgecolor="white",
    )
    longitudinal = [r.matrix[:, MID, :], r.h]
    perpendicular = [r.matrix[:, :, col], r.h[:, c.cols.index(col)]]
    if previous is not None:
        other, observation, k = previous
        comparison_key(fig, previous_time=other.t[k] if other.t[k] != r.t[i] else None)
        ref = other.case
        g = ref.grid
        _, row_ref, col_ref = observation.locate(ref)
        node = ref.cols.index(col_ref)
        if XC[col] != g.xc[col_ref]:
            cross += f" / {g.xc[col_ref]} m"
        # A previous run can have a different grid, reach and initial field.
        matrix = other.matrix[0] - other.matrix[k] if dd else other.matrix[k]
        pipe = other.h[0] - other.h[k] if dd else other.h[k]
        style = dict(ls="--", alpha=0.60, lw=1.6)
        a.plot(g.xc, matrix[g.mid], color=INK, **style)
        a.plot(ref.nodes_x, pipe, color=BLUE, **style)
        b.plot(g.yc, matrix[:, col_ref], color=INK, **style)
        for y, value, color, marker in [
            (0, pipe[node], BLUE, "o"),
            (g.yc[row_ref], matrix[row_ref, col_ref], TEAL, "s"),
        ]:
            b.scatter(
                y,
                value,
                marker=marker,
                edgecolor=color,
                facecolor="none",
                alpha=0.60,
                linewidths=1.5,
                s=48,
                zorder=4,
            )
        longitudinal.extend([other.matrix[:, g.mid, :], other.h])
        perpendicular.extend([other.matrix[:, :, col_ref], other.h[:, node]])
    axis(b, cross + stamp, "y [m]", lab)
    if stable:
        a.set_ylim(_section_range(*longitudinal, dd=dd))
        b.set_ylim(_section_range(*perpendicular, dd=dd))
    for ax in (a, b):
        if dd:
            ax.invert_yaxis()
        below(ax, 4)
    return fig


def hydraulic(r, i, j, u, temporal=False, units="h", log=False):
    fig = canvas(10, 5.6)
    a, b = fig.subplots(2, 1, sharex=True)
    if temporal:
        x = r.t / TIME[units]
        mask = x > 0 if log else slice(None)
        xq = xe = x[mask]
        q, e = r.tubes[mask, u], r.exchange[mask, j]
        tq = f"Tube {u + 1}  /  positive to the right"
        te = f"Node {j + 1}  /  positive from conduit to matrix"
    else:
        xe = np.array(r.case.nodes_x)
        xq = np.asarray(r.case.midpoints)
        q, e = r.tubes[i], r.exchange[i]
        tq = "Tube discharge  /  positive to the right"
        te = "Exchange at nodes  /  positive from conduit to matrix"
    axis(a, tq, y="Q [m³/s]")
    axis(b, te, x="x [m]", y="Exchange [m³/s]")
    for ax, x, values, marker, col, k in [
        (a, xq, q, "s", BLUE, u),
        (b, xe, e, "o", TEAL, j),
    ]:
        ax.axhline(0, color="#708893", lw=0.85)
        ax.plot(x, values, c=col, lw=1.7, marker=None if temporal else marker, ms=4)
        if temporal:
            signal_axis(ax, r, units, log)
            if ax == a:
                ax.set_xlabel("")
        else:
            ax.axvline(r.case.pump_x, c=PUMP, ls="--", lw=1.1)
            ax.scatter(
                x[k],
                values[k],
                marker=marker,
                s=62,
                color=col,
                edgecolor="white",
                zorder=5,
            )
    return fig


def regimes(r, i, u, temporal=False, units="h", log=False):
    fig = canvas(10, 4.5)
    ax = fig.subplots()
    if temporal:
        x = r.t / TIME[units]
        mask = x > 0 if log else slice(None)
        x, vals, flag = x[mask], r.reynolds[mask, u], r.turbulent[mask, u]
        title = f"Flow regime in tube {u + 1}"
    else:
        x = np.asarray(r.case.midpoints)
        vals, flag = r.reynolds[i], r.turbulent[i]
        title = "Flow regime along the conduit"
    axis(ax, title, "Tube midpoint x [m]", "Reynolds number [–]")
    ax.plot(x, vals, lw=1.3, c="#63869e")
    if temporal:
        signal_axis(ax, r, units, log)
    else:
        ax.axvline(r.case.pump_x, c=PUMP, lw=1, ls="--")
    for mask, col, sym, lab in [
        (~flag, LAM, "o", "Laminar"),
        (flag, TURB, "s", "Turbulent"),
    ]:
        ax.scatter(
            x[mask],
            vals[mask],
            c=col,
            marker=sym,
            s=24,
            edgecolor="white",
            linewidth=0.35,
            label=lab,
            zorder=4,
        )
    if not r.case.laminar_only:
        for threshold, ls, label in [
            (r.case.reynolds_low, ":", "Lower threshold"),
            (r.case.reynolds_high, "--", "Upper threshold"),
        ]:
            ax.axhline(threshold, ls=ls, c=NAVY, lw=1, label=label)
    ax.set_ylim(bottom=0)
    below(ax, 4)
    return fig


def budget(entries, cut="Shutoff"):
    fig = canvas(10, 4.5)
    ax = fig.subplots()
    axis(ax, "Cumulative net volumes  /  " + cut.lower(), y="Volume [m³]")
    x = np.arange(len(COMPONENTS))
    w = 0.76 / len(entries)
    for j, (name, r, col) in enumerate(entries):
        values = r.volumes(r.stop if cut == "Shutoff" else None)[
            list(COMPONENTS)
        ].to_numpy()
        if len(entries) == 1:
            col = [TEAL if v >= 0 else PUMP for v in values]
        bars = ax.bar(
            x + (j - 0.5 * (len(entries) - 1)) * w, values, w, color=col, label=name
        )
        if len(entries) == 1:
            ax.bar_label(bars, fmt="%.3g", padding=3, fontsize=8)
    ax.axhline(0, color=INK, lw=1)
    ax.set_xticks(x, list(COMPONENTS.values()), fontsize=8.5)
    ax.margins(y=0.16)
    if len(entries) > 1:
        below(ax, 3)
    return fig


def picture(fig, fmt, dpi=180, *, tight=True):
    f = io.BytesIO()
    fig.savefig(
        f,
        format=fmt,
        dpi=dpi,
        bbox_inches="tight" if tight else None,
        facecolor="white",
    )
    return f.getvalue()


def compare(
    entries,
    what,
    units="h",
    log=False,
    when="Shutoff",
    place=0,
    side=1,
    mark=True,
    *,
    early=False,
):
    """Each run keeps its own time grid, spatial extent and saved receivers."""
    fig = canvas(10, 4.7)
    ax = fig.subplots()
    spatial_view = what.endswith("profile")
    tube_view = "Tube" in what or "Reynolds" in what
    if "Reynolds" in what:
        unit = r"$\mathrm{Re}$ [–]"
    elif "head" in what:
        unit = r"$h_{\mathrm{c}}$ [m]"
    elif what == "CADS volume":
        unit = "$V$ [m³]"
    elif what == "Drawdown":
        unit = "$s$ [m]"
    elif "Exchange" in what:
        unit = "$-Q_x$ [m³/s]"
    else:
        unit = "$Q$ [m³/s]"
    xlab = (
        ("Tube midpoint x [m]" if tube_view else "Node x [m]")
        if spatial_view
        else f"Elapsed time [{units}]"
    )
    title = what + "  /  " + HEAD_LABELS[place] if what == "Drawdown" else what
    axis(ax, title, xlab, unit)
    for index, (name, r, o, color) in enumerate(entries):
        style = {"ls": "--", "alpha": 0.60} if index else {}
        x = np.array(r.case.nodes_x)
        if "head" in what:
            v = r.h
        elif "Tube" in what or "Reynolds" in what:
            v = r.tubes if "Tube" in what else r.reynolds
            x = np.asarray(r.case.midpoints)
        elif "Exchange" in what:
            v = r.exchange
        elif what in ("CADS rate", "CADS volume"):
            v = r.rates.CADS.to_numpy()
            if what == "CADS volume":
                v = np.cumsum(v * r.dt)
        elif what == "Extraction":
            v = -r.rates.Well.to_numpy()
        else:
            h = r.heads(o)
            v = h[0, place] - h[:, place]
        if spatial_view:
            i = r.stop if when == "Shutoff" else -1
            ax.plot(
                x,
                v[i],
                lw=1.6,
                c=color,
                label=name,
                marker="s" if tube_view else "o",
                ms=3,
                **style,
            )
        else:
            if v.ndim == 2:
                j = r.case.well - 1
                if tube_view:
                    j = j - 1 if side < 0 else j
                if j < 0 or j >= len(x):
                    raise ValueError(
                        f"{name} has no tube on the selected side of the pump."
                    )
                v = v[:, j]
            end = int(np.searchsorted(r.t, 3600, side="right")) if early else len(r.t)
            sl = slice(int(log), end)
            xt = r.t[sl] / TIME[units]
            if what in ("Extraction", "CADS rate"):
                ax.step(xt, v[sl], where="pre", c=color, lw=1.7, label=name, **style)
            else:
                ax.plot(xt, v[sl], lw=1.7, c=color, label=name)
            if mark and r.stop < end:
                ax.scatter(
                    r.t[r.stop] / TIME[units],
                    v[r.stop],
                    s=38,
                    alpha=0.6 if index else 1.0,
                    c=color,
                    edgecolor="white",
                    zorder=4,
                )
    if log and not spatial_view:
        ax.set_xscale("log")
    if "Drawdown" in what:
        ax.invert_yaxis()
    below(ax, 3)
    return fig


def node_response(r, j, units="h", log=False, dd=True, *, previous=None):
    """Compare head at one conduit node with its colocated matrix cell."""
    fig = canvas(10, 4.6)
    ax = fig.subplots()
    axis(
        ax,
        f"Node {j + 1} and host cell  /  $x$ = {r.case.nodes_x[j]} m",
        y="Drawdown [m]" if dd else "Head [m]",
    )
    idx = slice(1, None) if log else slice(None)
    x = r.case.nodes_x[j]
    runs = [r]
    if previous is not None and x in previous.case.nodes_x:
        runs.append(previous)
    for k, run in enumerate(runs):
        node = run.case.nodes_x.index(x)
        t = run.t[idx] / TIME[units]
        for v, color, label in [
            (run.h[:, node], BLUE, "Conduit"),
            (run.matrix[:, run.case.grid.mid, run.case.cols[node]], INK, "Host cell"),
        ]:
            vals = v[0] - v if dd else v
            ax.plot(
                t,
                vals[idx],
                label=None if k else label,
                c=color,
                lw=1.8,
                ls="--" if k else "-",
                alpha=0.60 if k else 1.0,
            )
    if dd:
        ax.invert_yaxis()
    signal_axis(ax, r, units, log)
    if len(runs) == 2:
        comparison_key(fig)
        start = min(run.t[int(log)] for run in runs) / TIME[units]
        end = max(run.t[-1] for run in runs) / TIME[units]
        if log and start < r.t[1] / TIME[units]:
            ax.axvspan(
                start,
                r.t[1] / TIME[units],
                color="#f7e9dd",
                alpha=0.66,
                zorder=-2,
                lw=0,
            )
        ax.set_xlim(start, end)
    below(ax, 2)
    return fig


def catchment():
    """Plan view of an illustrative pumping test, independent of the live setup."""
    from matplotlib.patches import Rectangle

    fig = Figure(figsize=(7.6, 3.05), dpi=110, facecolor="white")
    ax = fig.add_axes([0.01, 0.025, 0.98, 0.95])
    ax.set(xlim=(0, 100), ylim=(0, 40))
    ax.axis("off")

    def label(x, y, text, color=NAVY, **kwargs):
        ax.text(x, y, text, ha="center", va="center", color=color, size=12, **kwargs)

    def arrow(x, y, dx, dy, color, width=1.6):
        ax.annotate(
            "",
            (x + dx, y + dy),
            (x, y),
            arrowprops=dict(
                arrowstyle="-|>",
                color=color,
                lw=width,
                shrinkA=0,
                shrinkB=0,
                mutation_scale=13,
            ),
            zorder=4,
        )

    ax.add_patch(Rectangle((0, 0), 100, 40, fc="#ebf5f6", ec="#87aabb", lw=1.8))
    for x in (0, 95):
        ax.add_patch(Rectangle((x, 0), 5, 40, fc="#367eb3", ec="none"))
        label(x + 2.5, 20, "$h_0$", "white")
    label(18, 33, "Matrix", weight="bold")
    ax.plot([18, 82], [19, 19], color=NAVY, lw=10, solid_capstyle="round")
    label(26, 6, "Conduit", weight="bold")
    ax.plot([26, 29], [8, 18], color=NAVY, lw=0.9)
    for x, distance in ((27, 12), (61, -7), (77, -9)):
        arrow(x, 19, distance, 0, "#ccedf9")
    for x in (21, 37, 79):
        for side in (-1, 1):
            arrow(x, 19 + 9 * side, 0, -6.5 * side, "#33877c", 1.35)
    arrow(50, 21, 0, 15, PUMP, 2.3)
    label(53.5, 34, "$Q$", PUMP)
    for j, (x, y, dx, dy) in enumerate(
        [(50, 19, 0, -4.5), (64, 19, 0, -4.5), (64, 30, 3.4, 0)]
    ):
        ax.scatter(
            x,
            y,
            marker=MARKS[j],
            s=104,
            color=OBS_COLORS[j],
            edgecolor="white",
            lw=1.4,
            zorder=5,
        )
        label(x + dx, y + dy, "PCM"[j], OBS_COLORS[j], weight="bold")
    return fig


def concept():
    """Dimensioned schematic of an example, separate from the live model preview."""
    from matplotlib.patches import Circle, Rectangle

    f = Figure(figsize=(10.4, 3.55), dpi=110, facecolor="white")
    a = f.add_axes([0.005, 0.02, 0.99, 0.96])
    a.set(xlim=(0, 104), ylim=(0, 34))
    a.set_aspect("equal")
    a.axis("off")

    def label(x, y, s, c=INK, size=11, **kw):
        a.text(x, y, s, ha="center", va="center", fontsize=size, color=c, **kw)

    def line(x1, y1, x2, y2, c=NAVY, lw=1, ls="-"):
        a.plot([x1, x2], [y1, y2], color=c, lw=lw, ls=ls, solid_capstyle="round")

    def arrow(x, y, u, v, c=INK, double=False):
        a.annotate(
            "",
            (u, v),
            (x, y),
            arrowprops=dict(
                arrowstyle="<->" if double else "-|>",
                color=c,
                lw=1.35,
                shrinkA=0,
                shrinkB=0,
                mutation_scale=12,
            ),
        )

    a.add_patch(Rectangle((1, 1), 66, 32, fc="#eaf4f6", ec="#a7c7d2"))
    for x in (1, 65):
        a.add_patch(Rectangle((x, 1), 2, 32, fc="#629fcb", ec="none"))
        label(x + 1, 17, "$h_0$", "white", 11, weight="bold", rotation=90)
    label(14, 29.3, "Matrix", NAVY, 12, weight="bold")
    label(14, 26.2, "$K$, $S_y$, $S_s$", INK, 11)
    line(34, 4, 34, 22, "#82a5b2", 0.9, "--")
    line(13, 15, 56, 15, NAVY, 5)
    for x in (13, 56):
        line(x, 5, x, 13.7, "#82a5b2", 0.9, ":")
    for x, sub in [(13, "1"), (56, "2")]:
        arrow(x, 6.7, 34, 6.7, double=True)
        label((x + 34) / 2, 4.4, "$L_" + sub + "$", NAVY)
    label(34, 2.7, "$x$ = 0", INK, 9)
    arrow(19, 15, 26.7, 15, "#a8defa")
    arrow(43, 15, 31, 15, "#a8defa")
    arrow(29, 17, 29, 30, PUMP)
    label(31.3, 28.6, "$Q$", PUMP, 12, weight="bold")
    line(50, 15, 50, 26, TEAL, 1, ":")
    arrow(51.5, 15, 51.5, 26, TEAL, True)
    label(56, 20.5, r"$\Delta y_\mathrm{M}$", TEAL)
    arrow(29, 10.6, 45, 10.6, BLUE, True)
    label(37, 12.5, r"$\Delta x_\mathrm{C}$", BLUE, 10)
    arrow(29, 22, 50, 22, TEAL, True)
    label(39.5, 24, r"$\Delta x_\mathrm{M}$", TEAL, 10)
    for j, (x, y, dx, dy) in enumerate(
        [(29, 15, -0.3, -2.8), (45, 15, 0, -2.8), (50, 26, -2.6, 0.1)]
    ):
        a.scatter(
            x,
            y,
            s=85,
            marker=MARKS[j],
            color=OBS_COLORS[j],
            edgecolor="white",
            zorder=5,
        )
        label(x + dx, y + dy, "PCM"[j], OBS_COLORS[j], 11, weight="bold")
    a.add_patch(Rectangle((69, 1), 34, 32, fc="#f4f7fa", ec="#c0d0dd"))
    label(86, 29.3, "Conduit", NAVY, 12, weight="bold")
    a.add_patch(Circle((86, 17.8), 7.2, fc="#c0e1f4", ec=NAVY, lw=2.8))
    arrow(86, 10.6, 86, 25, NAVY, True)
    label(88.1, 17.8, "$D$", NAVY, 14)
    # Each transfer arrow traverses the wall. Positive transfer is inward.
    for start, end in [(72.0, 82.5), (100, 89.5)]:
        arrow(start, 17.8, end, 17.8, TEAL, True)
    label(86, 7.15, "Water transfer", TEAL, 11, weight="bold")
    label(86, 3.8, r"$Q_x=C_{\mathrm{wall}}\,(h_\mathrm{m}-h_\mathrm{c})$", INK, 12)
    return f


def timing(c):
    """Use exactly the intervals passed to DIS and CRCH, including partial steps."""
    from matplotlib.ticker import FixedLocator, FuncFormatter

    from cfp_pumping.results import schedule

    _, _, dt, time, q = schedule(c)
    end = c.pump_min * 60
    split = int(np.searchsorted(time, end))
    units = "min" if time[-1] <= 7200 else "h" if time[-1] <= 604800 else "d"
    x = time / TIME[units]
    fig = canvas(10, 4.7)
    gs = fig.add_gridspec(2, 2, hspace=0.12, wspace=0.07)
    top = fig.add_subplot(gs[0, :])
    axis(top, "Pumping schedule", f"Elapsed time [{units}]", "Q [m³/s]")
    top.axvspan(0, x[split], facecolor="#fbf0e2")
    top.step(x, -q, where="pre", color=COPPER, lw=1.5)
    top.axvline(x[split], color=COPPER, ls="--", lw=1.0)
    top.set_ylim(-0.12 * (c.q_m3s or 0.0005), 1.25 * (c.q_m3s or 0.0005))
    top.yaxis.set_major_locator(MaxNLocator(4))
    for j, (i, k, color, xlabel) in enumerate(
        [
            (0, split, COPPER, "Time since pumping began"),
            (split, len(dt) - 1, BLUE, "Time since shutoff"),
        ]
    ):
        sel = slice(i + 1, k + 1)
        top.scatter(x[sel], -q[sel], s=9, c=color, zorder=3)
        ax = fig.add_subplot(gs[1, j])
        axis(
            ax,
            ("Pumping" if j == 0 else "Recovery") + f"  /  $n$ = {k - i}",
            xlabel + " [min]",
            r"$\Delta t$ [s]",
        )
        elapsed = (time[sel] - time[i]) / 60
        d = dt[sel]
        ax.set_xscale("log")
        ax.step(elapsed, d, where="pre", color=color, lw=1)
        ax.scatter(elapsed, d, s=10, c=color)
        ticks = np.unique(d)
        if len(ticks) > 1 and ticks[-1] / ticks[0] >= 6:
            ax.set_yscale("log")
            ax.set_ylim(ticks[0] * 0.63, ticks[-1] * 1.55)
        else:
            ax.set_ylim(0, ticks[-1] * 1.25)
        if len(ticks) <= 6 and (
            len(ticks) < 2 or np.min(ticks[1:] / ticks[:-1]) >= 1.55
        ):
            ax.yaxis.set_major_locator(FixedLocator(ticks))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda val, _: f"{val:g}"))
        ticks = [
            v * 10.0**p
            for p in range(-2, 6)
            for v in (1, 2, 5)
            if elapsed[0] <= v * 10.0**p <= elapsed[-1]
        ]
        ax.xaxis.set_major_locator(
            FixedLocator(ticks[:: max(1, int(np.ceil(len(ticks) / 5)))])
        )
        ax.xaxis.set_major_formatter(FuncFormatter(lambda val, _: f"{val:g}"))
        ax.minorticks_off()
    return fig
