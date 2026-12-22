"""Synchronized map, sections, drawdown and optional derivative at saved steps."""

from io import BytesIO

import numpy as np
from matplotlib.figure import Figure
from PIL import Image

from cfp_pumping import figures as g
from cfp_pumping.content import image_bytes
from cfp_pumping.derivatives import series


def sample_steps(r, selected, maximum, through=False):
    """Sample by solver index, reserving switch, neighbour and selected times."""
    last = selected if through else len(r.t) - 1
    if not 0 <= selected < len(r.t) or maximum < 8:
        raise ValueError("Check the selected step and frame budget.")
    if last + 1 <= maximum:
        return list(range(last + 1))
    keep = {
        i
        for i in (0, 1, selected, r.stop - 1, r.stop, r.stop + 1, last)
        if 0 <= i <= last
    }
    # Repeatedly bisect the largest remaining index gap.
    while len(keep) < maximum:
        a = np.array(sorted(keep))
        j = np.argmax(np.diff(a))
        keep.add(int((a[j] + a[j + 1]) // 2))
    return sorted(keep)


def marker_time(td, values, t):
    """Interpolate the visible polyline solely for a cursor, never extrapolate."""
    if len(td) and td[0] <= t <= td[-1]:
        return float(np.interp(t, td, values))
    return None


class Sequence:
    def __init__(self, r, o, mode, grid, zoom, contours, stations, method, spacing):
        self.r, self.o = r, o
        self.mode, self.grid, self.zoom, self.contours = mode, grid, zoom, contours
        self.stations = tuple(stations)
        self.method = method
        self.spacing = spacing
        self.curves = series(r, o, method, spacing) if method else None
        h = r.heads(o)
        self.s = h[0] - h
        self.units = "min" if r.t[-1] <= 7200 else "h" if r.t[-1] <= 604800 else "d"
        self.scale = g.TIME[self.units]
        self.x = r.t / self.scale
        # A constant scale over the full solution avoids misleading colour changes.
        self.bounds = g.spatial_bounds(r, mode == "Drawdown")

    def figure(self, i):
        r = self.r
        fig = Figure(figsize=(12.8, 5.8), dpi=100, facecolor="white")
        a = fig.add_axes([0.062, 0.15, 0.321, 0.724])
        bar = fig.add_axes([0.403, 0.205, 0.012, 0.615])
        g.spatial(
            r,
            self.o,
            i,
            self.mode,
            self.grid,
            True,
            self.zoom,
            self.contours,
            axes=a,
            color_axis=bar,
            bounds=self.bounds,
        )
        a.set_title("Matrix " + self.mode.lower(), loc="left", pad=10)
        fig.text(
            0.055,
            0.949,
            f"$t$ = {g.duration(r.t[i])}    /    {i} / {len(r.t) - 1}",
            size=13,
            weight="bold",
            color=g.NAVY,
        )
        # Standard runs use the full height for drawdown. Their movie never
        # estimates derivatives, even if an earlier run displayed them.
        dual = self.curves is not None
        rect = [0.567, 0.573, 0.412, 0.30] if dual else [0.567, 0.15, 0.412, 0.724]
        b = fig.add_axes(rect)
        g.axis(b, "Drawdown", y=r"$s$ [m]")
        g.derivative_grid(b)
        if dual:
            d = fig.add_axes([0.567, 0.187, 0.412, 0.30])
            g.axis(d, "", y=g.DERIV_LABEL)
            g.derivative_grid(d)
            slopes = g.plot_derivatives(d, r, self.curves, self.stations, self.units)
            phase = "Pumping" if i <= r.stop else "Recovery"
            td, data = self.curves[phase]
        time = self.x[i]
        for j in self.stations:
            b.plot(
                self.x,
                self.s[:, j],
                lw=g.DERIV_WIDTHS[j],
                color=g.DRAWDOWN_COLORS[j],
                ls="-",
                label="PCM"[j],
            )
            points = [(b, self.s[i, j], g.DRAWDOWN_COLORS[j])]
            if dual:
                cursor = marker_time(td, data[:, j], r.t[i])
                points.append((d, cursor, g.DERIV_COLORS[j]))
            for ax, val, color in points:
                if val is not None:
                    ax.scatter(
                        [time],
                        [val],
                        marker=g.MARKS[j],
                        s=64,
                        color=color,
                        edgecolor="white",
                        lw=1.2,
                        zorder=9,
                        clip_on=False,
                    )
        b.invert_yaxis()
        for ax in (b, d) if dual else (b,):
            g.signal_axis(ax, r, self.units, False)
            ax.axvline(time, lw=1.4, color=g.NAVY, zorder=5)
        legend = dict(
            loc="lower right",
            ncol=3,
            fontsize=9,
            borderaxespad=0,
            frameon=False,
            handlelength=1.55,
        )
        if dual:
            b.set_xlabel("")
            b.tick_params(labelbottom=False)
            fig.text(
                0.567, 0.024, "Derivative" + "  /  " + self.method, size=10, color=g.INK
            )
            d.legend(
                slopes,
                ["PCM"[j] for j in self.stations],
                bbox_to_anchor=(0.979, 0.008),
                bbox_transform=fig.transFigure,
                **legend,
            )
        b.legend(bbox_to_anchor=(1.0, 1.02), **legend)
        return fig

    def gif(self, t, frames, fps, progress=None, *, include_sections=False):
        """One frame per selected output. Display speed is independent of model time."""
        if len(frames) < 2 or fps <= 0:
            raise ValueError(
                "A movie needs at least two frames and a positive frame rate."
            )
        images = []
        for k, i in enumerate(frames):
            # Encode the sections and the map in one frame. Separate browser
            # animations could drift, and a static profile would be misleading.
            plots = [self.figure(i)]
            if include_sections:
                plots.append(
                    g.sections(self.r, self.o, i, self.mode == "Drawdown", compact=True)
                )
            panels = []
            for fig in plots:
                data = image_bytes(fig, t, dpi=100, tight=False)
                with Image.open(BytesIO(data)) as im:
                    panels.append(im.convert("RGB"))
                fig.clear()
            frame = panels[0]
            if include_sections:
                frame = Image.new(
                    "RGB",
                    (max(p.width for p in panels), sum(p.height for p in panels)),
                    "white",
                )
                frame.paste(panels[0])
                frame.paste(panels[1], (0, panels[0].height))
            images.append(
                frame.quantize(
                    colors=256,
                    method=Image.Quantize.FASTOCTREE,
                    dither=Image.Dither.NONE,
                )
            )
            if progress:
                progress(k + 1, len(frames))
        out = BytesIO()
        images[0].save(
            out,
            "GIF",
            save_all=True,
            append_images=images[1:],
            loop=0,
            duration=int(round(100 / fps)) * 10,
            disposal=2,
            optimize=False,
        )
        return out.getvalue()
