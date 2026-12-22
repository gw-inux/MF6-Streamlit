"""MT3D-style UTF-8 Markdown catalog. Model identifiers never depend on display text."""

import re
from functools import lru_cache
from io import BytesIO, StringIO
from math import cos, radians, sin
from pathlib import Path
from threading import RLock

import matplotlib as mpl
import numpy as np
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg, RendererAgg
from matplotlib.text import Text
from PIL import Image, ImageFont, features

ASSETS = Path(__file__).resolve().parents[1] / "assets"
LANGUAGES = {
    "en": "🇬🇧 English",
    "de": "🇩🇪 Deutsch",
    "fr": "🇫🇷 Français",
    "es": "🇪🇸 Español",
    "it": "🇮🇹 Italiano",
    "hi": "🇮🇳 हिन्दी",
    "ar": "🇪🇬 العربية",
    "zh": "🇨🇳 简体中文",
    "pt": "🇵🇹 Português",
    "bn": "🇧🇩 বাংলা (Bengali)",
    "fa": "🇮🇷 فارسی",
}
FONT_FILES = {
    "hi": "NotoSansDevanagari-Regular.ttf",
    "ar": "NotoSansArabic-Regular.ttf",
    "zh": "NotoSansCJKsc-Regular.otf",
    "bn": "NotoSansBengali-Regular.ttf",
}
SCRIPTS = {
    k: re.compile(p)
    for k, p in {
        "hi": r"[\u0900-\u097f]",
        "ar": r"[\u0600-\u06ff]",
        "bn": r"[\u0980-\u09ff]",
        "zh": r"[\u3000-\u9fff\uff00-\uffef]",
    }.items()
}
_LOCK = RLock()


def parse_blocks(data):
    parts = re.split(r"^<!-- key: (.+?) -->[ \t]*$", data, flags=re.M)
    return {k: v.strip() for k, v in zip(parts[1::2], parts[2::2])}


def available_languages():
    extra = sorted(
        {p.stem[10:] for p in (ASSETS / "md").glob("interface_??.md")}
        - LANGUAGES.keys()
    )
    return {**LANGUAGES, **{c: c.upper() for c in extra if re.fullmatch("[a-z]{2}", c)}}


class Catalog:
    def __init__(self, language="en", root=ASSETS / "md"):
        self.lang = language if re.fullmatch("[a-z]{2}", language) else "en"
        self.root = Path(root)
        self.english = parse_blocks(self.document("interface", "en"))
        raw = parse_blocks(self.document("interface"))
        self.entries = {**self.english, **{k: v for k, v in raw.items() if v}}

    def document(self, name, language=None):
        p = self.root / f"{name}_{language or self.lang}.md"
        value = p.read_text(encoding="utf-8").strip() if p.exists() else ""
        return (
            value or (self.root / f"{name}_en.md").read_text(encoding="utf-8").strip()
        )

    def __call__(self, key, **values):
        value = self.entries.get(key, key)
        return value.format(**values) if values else value

    def hint(self, name):
        return self.entries["help_" + name]

    def ltr(self, value):
        """Isolate a scientific expression in Persian prose (never in model data)."""
        return f"\u2066{value}\u2069" if self.lang == "fa" else value

    def label(self, s):
        """Use the original plot strings as lookup keys, separating units, IDs and data."""
        if s.startswith("$"):
            return s
        if s in self.entries:
            return self(s)
        if s.startswith(("s ", "d ")) and s[2:] in ("Pump", "Conduit", "Matrix"):
            return s[:2] + self(s[2:])
        if s == "Drawdown and derivative $s$, $d$ [m]":
            return self("Drawdown and derivative") + " $s$, $d$ [m]"
        if "  /  " in s:
            return "  /  ".join(self.label(a.strip()) for a in s.split("  /  "))
        if s.startswith(("P   ", "C   ", "M   ")):
            return s[:4] + self.label(s[4:])
        if m := re.fullmatch(r"(.+?)( \[.+\])", s):
            symbol = {
                "x": "$x$",
                "y": "$y$",
                "Q": "$Q$",
                "Drawdown": self("Drawdown") + " $s$",
                "Head": self("Head") + " $h$",
                "Hydraulic head": self("Hydraulic head") + " $h$",
                "Exchange": self("Exchange") + r" $-Q_x$",
                "Reynolds number": self("Reynolds number") + r" $\mathrm{Re}$",
                "Time since pumping began": self("Time since pumping began") + " $t$",
                "Time since shutoff": self("Time since shutoff") + r" $t_\mathrm{r}$",
                "Volume": self("Volume") + " $V$",
                "Elapsed time": self("Elapsed time") + " $t$",
                "Node x": self("Node") + " $x$",
                "Tube midpoint x": self("Tube midpoint x").removesuffix(" x") + " $x$",
                "Offset from conduit": self("Offset from conduit") + " $y$",
            }.get(m[1], self(m[1]))
            return symbol + m[2]
        if m := re.fullmatch(r"(Node|Tube|Flow regime in tube) (\d+)", s):
            return self(m[1]) + " " + m[2]
        if m := re.fullmatch(r"Node (\d+) and host cell", s):
            return self("Node") + " " + m[1] + " + " + self("Host cell")
        if m := re.fullmatch(r"([\d,]+) m conduit", s):
            if self.lang == "fa":
                # Keep the length and SI unit together in mixed-direction figures.
                return m[1] + " m / " + self("Conduit")
            return self("Conduit") + " / " + m[1] + " m"
        if s.startswith("Perpendicular section at x = "):
            return self("Perpendicular section") + " / $x$ = " + s.split(" = ")[1]
        if s in ("Matrix head", "Matrix drawdown"):
            return self("Matrix") + " / " + self(s[7:].title())
        if s in ("shutoff", "end of recovery"):
            return self(s.capitalize())
        if s.endswith(" profile"):
            return self(s[:-8]) + " / " + self("Profile")
        return s


@lru_cache(maxsize=4)
def font_file(lang):
    path = ASSETS / "fonts" / FONT_FILES[lang]
    font_manager.fontManager.addfont(str(path))
    return str(path), font_manager.FontProperties(fname=path).get_name()


def _axis_symbol(match):
    """Keep SI units in the text font on mixed-script SVG axes.

    These short identifiers are set as SVG spans so the adjacent label can
    be shaped in one run. Standalone equations use Matplotlib's math engine.
    """
    token = match[1]
    if token == r"\mathrm{Re}":
        return "Re"
    if token == r"t_\mathrm{r}":
        return '<tspan font-style="italic">t</tspan><tspan baseline-shift="sub" font-size="70%">r</tspan>'
    if token == "-Q_x":
        return '−<tspan font-style="italic">Q</tspan><tspan font-style="italic" baseline-shift="sub" font-size="70%">x</tspan>'
    return '<tspan font-style="italic">' + token + "</tspan>"


def _font_spans(match):
    start, text, end = match.groups()
    if not any(pattern.search(text) for pattern in SCRIPTS.values()):
        return match[0]
    for code, rx in SCRIPTS.items():
        if rx.search(text):
            start = re.sub(r"font-family:[^;]+", "font-family: 'DejaVu Sans'", start)
            break
    for code, rx in SCRIPTS.items():
        if rx.search(text):
            family = font_file(code)[1]
            pattern = f"(?:{rx.pattern}[\u200c\u200d]*)+"
            text = re.sub(
                pattern,
                lambda m, family=family: (
                    f'<tspan font-family="{family}">{m[0]}</tspan>'
                ),
                text,
            )
    text = re.sub(r"\$([^$]+)\$", _axis_symbol, text)
    return start + text + end


def _prepare(fig, t):
    """Translate a figure once so repeated high-resolution exports stay identical."""
    if hasattr(fig, "_cfp_scripts"):
        if fig._cfp_language != t.lang:
            raise ValueError("Create a new figure to change language.")
        return fig._cfp_scripts

    with _LOCK:
        from cfp_pumping.results import COMPONENTS

        # A FixedLocator rebuilds budget labels during every canvas draw.
        for ax in fig.axes:
            if [x.get_text() for x in ax.get_xticklabels()] == list(
                COMPONENTS.values()
            ):
                ax.set_xticks(
                    ax.get_xticks(), [t(k) for k in COMPONENTS.values()], fontsize=8.5
                )
        scripts = set()
        for item in fig.findobj(match=Text):
            value = item.get_text()
            if not value:
                continue
            localized = t.label(value)
            item.set_text(localized)
            used = [k for k, rx in SCRIPTS.items() if rx.search(localized)]
            if used:
                scripts.update(used)
                if "$" in localized:
                    # Mathtext otherwise emits one tspan per native glyph,
                    # losing Indic ligatures and substituting the SI units.
                    item.set_parse_math(False)
                item.set_fontfamily([font_file(k)[1] for k in used] + ["DejaVu Sans"])
        fig._cfp_scripts = scripts
        fig._cfp_language = t.lang
        return scripts


def _svg_engine():
    """The numerical model and standard plots can run without this extension."""
    try:
        import resvg_py
    except (ImportError, OSError):
        # Also handle a missing shared library in a partially installed wheel.
        return None
    return resvg_py


def uses_english_figures(lang):
    """Report a last resort for nonstandard builds lacking both text shapers."""
    return (
        lang in ("ar", "fa", "hi", "bn")
        and _svg_engine() is None
        and not features.check_feature("raqm")
    )


def _svg_png(resvg_py, fig, scripts, dpi, tight):
    # The SVG text runs keep Indic conjunctions and RTL shaping intact.
    buf = StringIO()
    with mpl.rc_context({"svg.fonttype": "none"}):
        fig.savefig(
            buf,
            format="svg",
            bbox_inches="tight" if tight else None,
            facecolor="white",
            dpi=dpi,
        )
    # Select fonts per text run. In particular, Indic fonts need explicit
    # Latin spans for SI units and the P/C/M identifiers in resvg.
    svg = re.sub(r"(<text [^>]+>)([^<]+)(</text>)", _font_spans, buf.getvalue())
    paths = [font_file(k)[0] for k in scripts]
    for weight, style in (
        ("regular", "normal"),
        ("regular", "oblique"),
        ("bold", "normal"),
        ("bold", "oblique"),
    ):
        paths.append(
            font_manager.findfont(
                font_manager.FontProperties(
                    family="DejaVu Sans", weight=weight, style=style
                )
            )
        )
    return resvg_py.svg_to_bytes(
        svg_string=svg,
        font_files=paths,
        skip_system_fonts=True,
        dpi=dpi,
        background="#ffffff",
    )


# The fallback keeps each script phrase together for contextual shaping.
# Explicitly separate SI units, math and station IDs. Several of the bundled
# Noto fonts do not contain Latin letters. Include Indic combining marks,
# joining controls and spaces within the same run (Arabic word order).
_RUNS = re.compile(
    r"(\$[^$]+\$|"
    + "|".join(
        rf"{rx.pattern}(?:[ \u200c\u200d]*{rx.pattern})*" for rx in SCRIPTS.values()
    )
    + ")"
)


@lru_cache(maxsize=48)
def _pillow_font(code, size):
    return ImageFont.truetype(font_file(code)[0], size)


class _ShapedRenderer(RendererAgg):
    """Render complex text via Pillow and keep the original mathtext engine."""

    def _runs(self, text, prop):
        for run in _RUNS.split(text):
            if not run:
                continue
            code = next((k for k, rx in SCRIPTS.items() if rx.match(run)), None)
            if code:
                font = _pillow_font(
                    code, self.points_to_pixels(prop.get_size_in_points())
                )
                core, (left, top) = font.getmask2(run, mode="L", anchor="ls")
                width, height = core.size
                mask = np.asarray(core, dtype=np.uint8).reshape(height, width)
                yield font.getlength(run), height, height + top, left, mask, run
            else:
                w, h, d = super().get_text_width_height_descent(
                    run,
                    prop,
                    run.startswith("$") and run.endswith("$") and len(run) > 1,
                )
                yield w, h, d, 0, None, run

    def get_text_width_height_descent(self, s, prop, ismath):
        if ismath or not any(rx.search(s) for rx in SCRIPTS.values()):
            return super().get_text_width_height_descent(s, prop, ismath)
        width = ascent = depth = 0.0
        for w, h, d, *_ in self._runs(s, prop):
            width += w
            ascent = max(ascent, h - d)
            depth = max(depth, d)
        return width, ascent + depth, depth

    def draw_text(self, gc, x, y, s, prop, angle, ismath=False, mtext=None):
        if ismath or not any(rx.search(s) for rx in SCRIPTS.values()):
            return super().draw_text(gc, x, y, s, prop, angle, ismath, mtext)
        cosine, sine = cos(radians(angle)), sin(radians(angle))
        for width, _, depth, left, mask, run in self._runs(s, prop):
            if mask is None:
                math = run.startswith("$") and run.endswith("$") and len(run) > 1
                super().draw_text(gc, x, y, run, prop, angle, math, mtext)
            elif mask.size:
                # Match Agg's baseline convention for horizontal and rotated
                # text. The same renderer handles clipping, opacity and colour.
                self._renderer.draw_text_image(
                    mask,
                    round(x + left * cosine + depth * sine),
                    round(y - left * sine + depth * cosine) + 1,
                    angle,
                    gc,
                )
            x += width * cosine
            y -= width * sine


class _ShapedCanvas(FigureCanvasAgg):
    """Per-figure renderer. Do not patch global Matplotlib drawing methods."""

    def get_renderer(self):
        key = (*self.figure.bbox.size, self.figure.dpi)
        if self._lastKey != key:
            self.renderer = _ShapedRenderer(*key)
            self._lastKey = key
        return self.renderer


def _pillow_png(fig, dpi, tight):
    from cfp_pumping import figures

    # FigureCanvasAgg attaches itself to the figure. Restore the original
    # canvas so deferred high-resolution exports and subsequent redraws work.
    previous = fig.canvas
    try:
        _ShapedCanvas(fig)
        return figures.picture(fig, "png", dpi=dpi, tight=tight)
    finally:
        fig.set_canvas(previous)


def image_bytes(fig, t, fmt="png", dpi=150, *, tight=True):
    """Render translated labels, including when the SVG extension is missing."""
    from cfp_pumping import figures

    if fmt not in ("pdf", "png"):
        raise ValueError("Unsupported figure format.")
    with _LOCK:
        labels = Catalog("en", t.root) if uses_english_figures(t.lang) else t
        scripts = _prepare(fig, labels)
        if not scripts:
            return figures.picture(fig, fmt, dpi=dpi, tight=tight)
        svg_engine = _svg_engine()
        if svg_engine is None:
            png = _pillow_png(fig, dpi, tight)
        else:
            png = _svg_png(svg_engine, fig, scripts, dpi, tight)
        if fmt == "png" and svg_engine is None:
            return png
        out = BytesIO()
        with Image.open(BytesIO(png)) as im:
            if fmt == "png":
                im.save(out, "PNG", dpi=(dpi, dpi))
            else:
                im.convert("RGB").save(
                    out, "PDF", resolution=dpi, quality=98, subsampling=0
                )
        return out.getvalue()


def render(fig, t):
    """Legacy two-format renderer used by the review scripts."""
    return image_bytes(fig, t, "png", 180), image_bytes(fig, t, "pdf", 300)
