"""Offline geometry editor for a one-layer, square MODFLOW grid.

The v2 component keeps draft changes in the browser until Apply. The parent
owns the committed model state. Store the returned points and rerun after Apply.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image
from streamlit.components.v2 import component

_ASSETS = Path(__file__).with_name("editor_assets")
_MAP = component(
    "pumping_lab_geometry",
    html=(_ASSETS / "map.html").read_text(encoding="utf-8"),
    css=(_ASSETS / "map.css").read_text(encoding="utf-8"),
    js=(_ASSETS / "map.js").read_text(encoding="utf-8"),
)


def _background(hk, n):
    """Render a cell-centred, north-up K raster. Input is in m/day."""
    if hk is None:
        return None
    a = np.asarray(hk, dtype=float)
    if a.shape != (n, n) or not np.isfinite(a).all() or a.min() <= 0:
        return None
    low, high = float(a.min()), float(a.max())
    if high <= low:
        return None
    f = (np.log(a) - np.log(low)) / (np.log(high) - np.log(low))
    start = np.array([249, 242, 216])
    end = np.array([125, 185, 164])
    rgb = np.rint(start + f[..., None] * (end - start)).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return dict(
        png=base64.b64encode(buf.getvalue()).decode("ascii"),
        low=f"{low / 86400:.4g}",
        high=f"{high / 86400:.4g}",
    )


def _point(pair, size):
    x, y = map(float, pair)
    if not (0 <= x <= size and 0 <= y <= size):
        raise ValueError("A map coordinate is outside the domain.")
    return x, y


def _line(vertices, size):
    if not isinstance(vertices, (tuple, list)) or not 2 <= len(vertices) <= 200:
        raise ValueError("Use 2 to 200 vertices per line.")
    points = [_point(p, size) for p in vertices]
    if any(math.dist(a, b) <= 1e-8 for a, b in zip(points, points[1:])):
        raise ValueError("Consecutive vertices must have distinct coordinates.")
    return points


def editor(size_m, n, wells, river, hk=None, key="drawing", mode="well", selected=0):
    """Return None, or a dict with all requested wells and the river polyline.

    Wells are a tuple of up to five (east, north) pairs in metres relative to
    the lower left. Supply river=None to disable river editing. The optional K
    raster uses row 0 at the top. Only the point on each siting line enters
    the model. The selected well index starts at zero.

    Switching keys discards unapplied drafts. Committed siting lines are
    retained per key while the corresponding well coordinates stay unchanged.
    """
    size_m, n = float(size_m), int(n)
    wells = tuple(tuple(map(float, p)) for p in wells)
    if len(wells) > 5 or mode not in ("well", "river"):
        raise ValueError("Check the well count and the map tool.")
    if not wells and river is None:
        st.info("Enable a well or a river to edit its position on the map.")
        return None
    selected = max(0, min(int(selected), len(wells) - 1))
    slot = f"_pumping_siting_{key}"
    saved = st.session_state.get(slot, {})
    # Invalidate a siting line if its well was moved by numeric input.
    sites = {}
    if saved.get("size") == size_m:
        for i, site in saved.get("sites", {}).items():
            if i < len(wells) and math.dist(site["well"], wells[i]) <= 1e-6:
                sites[i] = site
    if saved and not sites:
        st.session_state.pop(slot, None)
    elif sites:
        st.session_state[slot] = dict(size=size_m, sites=sites)
    data = dict(
        size=size_m,
        n=n,
        wells=wells,
        selected=selected,
        mode=mode,
        river=None if river is None else [tuple(map(float, p)) for p in river],
        lines=[sites.get(i, {}).get("line", []) for i in range(len(wells))],
        percents=[sites.get(i, {}).get("percent", 50.0) for i in range(len(wells))],
    )
    # Reject a delayed click from a different domain or committed geometry.
    data["revision"] = hashlib.sha256(json.dumps(data).encode()).hexdigest()[:20]
    data["background"] = _background(hk, n)
    event = _MAP(data=data, key=key, on_apply_change=lambda: None).apply
    if not isinstance(event, dict) or event.get("revision") != data["revision"]:
        return None
    try:
        if any(len(event[k]) != len(wells) for k in ("wells", "lines", "percents")):
            raise ValueError("The number of wells changed. Check the map before applying.")
        wells_new = tuple(_point(p, size_m) for p in event["wells"])
        river_new = None if river is None else _line(event["river"], size_m)
        sites = {}
        for i, vertices in enumerate(event["lines"]):
            if vertices:
                line = _line(vertices, size_m)
                percent = float(event["percents"][i])
                if not 0 <= percent <= 100:
                    raise ValueError("The well must be between 0 and 100% of the siting line.")
                sites[i] = dict(line=line, percent=percent, well=wells_new[i])
        if sites:
            st.session_state[slot] = dict(size=size_m, sites=sites)
        else:
            st.session_state.pop(slot, None)
    except (TypeError, KeyError, ValueError, OverflowError):
        st.error("Invalid map edit. Reset the draft and check all vertices.")
        return None
    return {"wells": wells_new, "river": river_new}
