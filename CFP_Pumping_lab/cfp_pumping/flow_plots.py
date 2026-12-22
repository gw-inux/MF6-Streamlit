"""Conduit and balance plots, with one optional comparison on its native grid."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
from matplotlib.ticker import MaxNLocator

from cfp_pumping import figures as g
from cfp_pumping.results import COMPONENTS

_REFERENCE = {"ls": "--", "alpha": 0.60, "lw": 1.8}
_COLORS = {
    "Left": g.BLUE,
    "Right": "#b27119",
    "Fixed": g.PURPLE,
    "Storage": g.TEAL,
    "CADS": "#008b9e",
    "Well": g.PUMP,
}


def aligned_index(r, i, previous):
    """Last saved reference state at or before the selected time, never extrapolated."""
    if previous is None or not previous.t[0] <= r.t[i] <= previous.t[-1]:
        return None
    return int(np.searchsorted(previous.t, r.t[i], side="right") - 1)


def _index(values, value):
    try:
        return values.index(value)
    except ValueError:
        return None


def _matched_tube(r, u, previous):
    a, b = r.case.nodes_x[u : u + 2]
    return _index(tuple(pairwise(previous.case.nodes_x)), (a, b))


def matched_locations(r, j, u, previous):
    """Match the node by x and the tube by both endpoints, independent of numbering."""
    if previous is None:
        return None, None
    node = _index(tuple(previous.case.nodes_x), r.case.nodes_x[j])
    return node, _matched_tube(r, u, previous)


def _span(ax, r, previous, units, log):
    """Keep the original pumping shading but show complete, independent clocks."""
    if previous is not None:
        lo = min(r.t[int(log)], previous.t[int(log)]) / g.TIME[units]
        hi = max(r.t[-1], previous.t[-1]) / g.TIME[units]
        # A fine reference may start before this run's first positive sample.
        # Pumping still began at t=0 and shading must cover that interval.
        if log and previous.t[1] < r.t[1]:
            for panel in ax.get_shared_x_axes().get_siblings(ax):
                panel.axvspan(
                    lo,
                    r.t[1] / g.TIME[units],
                    color="#f7e9dd",
                    alpha=0.66,
                    zorder=-2,
                    lw=0,
                )
        ax.set_xlim(lo, hi)


def _cursor(ax, r, i, units, log, value, color, marker):
    if i == 0 and log:
        return  # zero time is outside a logarithmic axis
    t = r.t[i] / g.TIME[units]
    if i != r.stop:
        ax.axvline(t, color=g.INK, ls=":", lw=1.0, zorder=2)
    ax.scatter(
        t,
        value,
        marker=marker,
        s=60,
        color=color,
        edgecolor="white",
        linewidth=0.9,
        zorder=6,
        clip_on=False,
    )


def hydraulic(r, i, j, u, temporal=False, units="h", log=False, *, previous=None):
    """Tube discharge and exchange at nodes. Retain the native exchange sign."""
    fig = g.hydraulic(r, i, j, u, temporal, units, log)
    node, tube = matched_locations(r, j, u, previous)
    k = aligned_index(r, i, previous)
    for ax, field, coord, active, match, color, marker in (
        (fig.axes[0], "tubes", "midpoints", u, tube, g.BLUE, "s"),
        (fig.axes[1], "exchange", "nodes_x", j, node, g.TEAL, "o"),
    ):
        if temporal:
            value = getattr(r, field)[i, active]
            _cursor(ax, r, i, units, log, value, color, marker)
            if match is None:
                continue
            sl = slice(int(log), None)
            x = previous.t[sl] / g.TIME[units]
            values = getattr(previous, field)[sl, match]
        else:
            if k is None:
                continue
            x = getattr(previous.case, coord)
            values = getattr(previous, field)[k]
        ax.plot(x, values, color=color, **_REFERENCE)
    if temporal and (node is not None or tube is not None):
        g.comparison_key(fig)
        _span(fig.axes[1], r, previous, units, log)
    elif not temporal and k is not None:
        g.comparison_key(
            fig, previous_time=previous.t[k] if previous.t[k] != r.t[i] else None
        )
    return fig


def regimes(r, i, u, temporal=False, units="h", log=False, *, previous=None):
    """Actual flow-state flags, with current thresholds and hollow reference symbols."""
    fig = g.regimes(r, i, u, temporal, units, log)
    ax = fig.axes[0]
    if temporal:
        turbulent = r.turbulent[i, u]
        _cursor(
            ax,
            r,
            i,
            units,
            log,
            r.reynolds[i, u],
            g.TURB if turbulent else g.LAM,
            "s" if turbulent else "o",
        )
        tube = None if previous is None else _matched_tube(r, u, previous)
        if tube is None:
            return fig
        sl = slice(int(log), None)
        x = previous.t[sl] / g.TIME[units]
        values = previous.reynolds[sl, tube]
        flags = previous.turbulent[sl, tube]
        _span(ax, r, previous, units, log)
    else:
        k = aligned_index(r, i, previous)
        if k is None:
            return fig
        x = np.asarray(previous.case.midpoints)
        values = previous.reynolds[k]
        flags = previous.turbulent[k]
    g.comparison_key(
        fig,
        previous_time=previous.t[k]
        if not temporal and previous.t[k] != r.t[i]
        else None,
    )
    ax.plot(x, values, color="#63869e", **_REFERENCE)
    for mask, color, marker in ((~flags, g.LAM, "o"), (flags, g.TURB, "s")):
        ax.scatter(
            x[mask],
            values[mask],
            facecolors="none",
            edgecolors=color,
            linewidth=0.8,
            marker=marker,
            alpha=_REFERENCE["alpha"],
            s=40,
            zorder=3,
        )
    # The original plot fixes its y limits before adding the second run.
    ax.set_ylim(0, max(ax.get_ylim()[1], 1.08 * float(values.max())))
    return fig


def budget(entries, cut="Shutoff"):
    """Cumulative volume bars at each run's own shutoff or end of recovery."""
    fig = g.budget(entries, cut)
    if len(entries) == 2:
        ax = fig.axes[0]
        for bar in ax.containers[1]:
            bar.set_edgecolor(g.NAVY)
            bar.set_linestyle("--")
            bar.set_linewidth(1.05)
            bar.set_alpha(_REFERENCE["alpha"])
            bar.set_hatch("//")
        g.below(ax, 2)
    return fig


def budget_time(r, units="h", log=False, *, cumulative=False, previous=None):
    """Signed external and storage terms. Internal transfer cancels in this balance."""
    fig = g.canvas(10, 6.5)
    main, residual = fig.subplots(2, 1, sharex=True, height_ratios=(3, 1))
    title = "Cumulative net volumes" if cumulative else "Water balance"
    ylabel = "Volume [m³]" if cumulative else "Q [m³/s]"
    g.axis(main, title, y=ylabel)
    g.axis(residual, "Combined residual", y=ylabel)
    residual.yaxis.set_major_locator(MaxNLocator(nbins=3))
    for ax in (main, residual):
        ax.axhline(0, color="#708893", lw=0.8)
        g.signal_axis(ax, r, units, log)
    main.set_xlabel("")
    _span(residual, r, previous, units, log)

    if previous is not None:
        g.comparison_key(fig)
    runs = [r] if previous is None else [r, previous]
    # Skip a structural zero only when neither run uses the corresponding term.
    terms = [
        key
        for key in COMPONENTS
        if key not in ("Fixed", "CADS") or any(np.any(a.rates[key]) for a in runs)
    ]
    sl = slice(int(log), None)
    for n, run in enumerate(runs):
        t = run.t[sl] / g.TIME[units]
        for key in terms + ["Residual"]:
            values = run.rates[key].to_numpy()
            if cumulative:
                # The steady sample has dt = 0. Each transient value applies over
                # (t[i-1], t[i]], including both schedule switches.
                values = np.cumsum(values * run.dt)
            ax = residual if key == "Residual" else main
            # The two boundaries can have exactly equal rates. Offset marker
            # positions along the curves so both remain identifiable.
            style = _REFERENCE if n else {"lw": 1.7}
            if not n and key in ("Left", "Right"):
                left = key == "Left"
                style.update(
                    marker="o" if left else "s",
                    ms=3.8,
                    zorder=3,
                    markevery=(0.045 if left else 0.125, 0.16),
                )
            ax.plot(
                t,
                values[sl],
                color=_COLORS.get(key, g.NAVY),
                drawstyle="default" if cumulative else "steps-pre",
                label=None if n else COMPONENTS.get(key),
                **style,
            )
    # Keep one label per component, independent of the number of compared runs.
    handles, labels = main.get_legend_handles_labels()
    residual.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.47),
        ncol=3 if len(terms) > 4 else 2,
        fontsize=9,
        frameon=False,
        handlelength=2.2,
        handletextpad=0.55,
        columnspacing=1.5,
    )
    return fig
