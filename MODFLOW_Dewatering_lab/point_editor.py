"""Offline, bilingual plan editors for a Streamlit dewatering model."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from shapely.geometry import Point, Polygon, box

_editor = components.declare_component(
    "dewatering_layout", path=str(Path(__file__).resolve().with_name("editor"))
)


def _rows(values, n):
    rows = [list(map(float, p)) for p in values]
    if any(len(p) != n or not all(map(math.isfinite, p)) for p in rows):
        raise ValueError
    return rows


def _open_ring(vertices):
    """The closing segment is implicit in both the editor and the model."""
    rows = _rows(vertices, 2)
    if len(rows) > 1 and rows[-1] == rows[0]:
        rows.pop()
    return rows


def _domain(lx, ly):
    lx, ly = float(lx), float(ly)
    if not all(math.isfinite(v) and v > 200.0 for v in (lx, ly)):
        raise ValueError
    return lx, ly


def _pit(vertices, mode, lx=2000.0, ly=1500.0):
    lx, ly = _domain(lx, ly)
    if not 3 <= len(vertices) <= 32:
        raise ValueError
    if len({tuple(p) for p in vertices}) != len(vertices):
        raise ValueError
    if any(abs(x) > lx / 2 - 100 or abs(y) > ly / 2 - 100 for x, y in vertices):
        raise ValueError
    polygon = Polygon(vertices)
    if not polygon.is_valid or polygon.area <= 0:
        raise ValueError
    if mode == "rectangle" and (len(vertices) != 4 or not polygon.equals(box(*polygon.bounds))):
        raise ValueError
    return polygon


def _validate_event(payload, args):
    # The iframe is a client. Independently validate the returned geometry here.
    if not isinstance(payload, list) or not 1 <= len(payload) <= 40:
        raise ValueError
    lx, ly = _domain(args.get("lx", 2000.0), args.get("ly", 1500.0))
    if args["mode"] != "wells":
        vertices = _open_ring(payload)
        _pit(vertices, args["mode"], lx, ly)
        return vertices
    rows = _rows(payload, 3)
    pit = _pit(args["vertices"], "polygon", lx, ly)
    north = pit.bounds[3]
    seen = set()
    for x, y, w in rows:
        if (
            w < 0
            or abs(x) > lx / 2 - 50
            or abs(y) > ly / 2 - 50
            or pit.covers(Point(x, y))
            or (args["restricted"] and y >= north)
            or (x, y) in seen
        ):
            raise ValueError
        seen.add((x, y))
    if not any(w > 0 for x, y, w in rows):
        raise ValueError
    return rows


def _render(args, lang, key):
    # A language change or unrelated rerun should preserve unsaved edits.
    generation = hashlib.sha256(json.dumps([str(key), args]).encode()).hexdigest()[:20]
    event = _editor(**args, generation=generation, lang=lang, key=str(key), default=None)
    if not isinstance(event, dict) or event.get("generation") != generation:
        return None
    token = event.get("token")
    if not isinstance(token, str) or not 1 <= len(token) <= 96:
        return None
    # Streamlit replays the last component value on unrelated widget changes.
    memory_key = "_dewatering_editor_events"
    previous = st.session_state.get(memory_key, {})
    if previous.get(str(key)) == token:
        return None
    previous[str(key)] = token
    st.session_state[memory_key] = dict(list(previous.items())[-64:])
    try:
        return _validate_event(event.get("points"), args)
    except (TypeError, ValueError, OverflowError):
        st.error(
            "Ungültige Eingabe. Bitte Geometrie und Koordinaten prüfen."
            if lang == "de"
            else "Invalid input. Check the geometry and coordinates."
        )
        return None


def edit_pit(vertices, mode, lang, key, lx=2000.0, ly=1500.0):
    """Return perimeter-ordered [x, y] vertices once per Apply, else None.

    Supply [] for a new drawing. Rectangle seeds may be two opposite corners
    or a perimeter. The rectangle editor returns all four corners. A polygon
    has 3–32 sequential vertices. Neither return value repeats its first vertex.
    Coordinates are in metres relative to the model centre, with +y north.
    The pit must stay at least 100 m from all edges of the lx by ly aquifer.
    """
    if mode not in ("rectangle", "polygon"):
        raise ValueError("Expected rectangle or polygon")
    try:
        lx, ly = _domain(lx, ly)
        draft = _open_ring(vertices)
        if mode == "rectangle" and len(draft) > 2:
            x, y = zip(*draft)
            draft = [[min(x), min(y)], [max(x), max(y)]]
    except (TypeError, ValueError, OverflowError):
        st.error(
            "Bitte Modellgröße und Eckpunkte prüfen." if lang == "de" else "Check the model size and vertices."
        )
        return None
    args = {"mode": mode, "vertices": [], "points": draft, "restricted": False, "lx": lx, "ly": ly}
    return _render(args, lang, key)


def edit_wells(vertices, points, lang, key, restricted=False, lx=2000.0, ly=1500.0):
    """Return [x, y, weight] rows once per Apply, else None.

    A zero weight denotes an inactive well. New wells start at weight 1.
    Existing coordinates and weights retain full precision until edited.
    Locations on the polygon boundary are excluded. When restricted, the
    entire strip at and north of the northernmost pit vertex is unavailable.
    Wells must stay at least 50 m from each model edge, regardless of zoom.
    """
    try:
        lx, ly = _domain(lx, ly)
        ring = _open_ring(vertices)
        _pit(ring, "polygon", lx, ly)
        rows = _rows(points, 3)
    except (TypeError, ValueError, OverflowError):
        st.error("Bitte Baugrube und Brunnendaten prüfen." if lang == "de" else "Check the pit and well data.")
        return None
    args = {
        "mode": "wells",
        "vertices": ring,
        "points": rows,
        "restricted": bool(restricted),
        "lx": lx,
        "ly": ly,
    }
    return _render(args, lang, key)
