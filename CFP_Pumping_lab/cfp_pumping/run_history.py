"""One session's saved CFP solutions and the subset visible in comparisons."""

import re

MAX_RUNS = 7

# Widget settings kept by controls.bind when their panel is hidden.
_RUN_VIEW = re.compile(
    r"(?:pair|movie_step|pick_map|pick_flows|pick_re|node_flows|node_re|tube_flows|tube_re)_(\d+)(?:_\d+)?"
)
_OLD_PICKER = re.compile(r"compare_\d+(?:_\d+)*")


def _commit(state, rows):
    """Update history and prune dependent state on deletion, clear and rollover."""
    before = [row["id"] for row in state["runs"]]
    live = [row["id"] for row in rows]
    views = state["_views"]
    # v0.4.0 saved a separate selection for every combination of run IDs.
    # Only the current combination can describe a session during a live upgrade.
    previous = "compare_" + "_".join(map(str, before))
    chosen = views.get("compare_runs", views.get(previous, before))
    state["runs"] = rows
    views["compare_runs"] = [uid for uid in live if uid in chosen or uid not in before]
    # Do not silently substitute a different reference when its row is removed.
    if len(live) < 2 or ("previous_run" in views and views["previous_run"] not in live):
        views.pop("previous_run", None)
        views.pop("compare_previous", None)
    for key in list(views):
        match = _RUN_VIEW.fullmatch(key)
        if _OLD_PICKER.fullmatch(key) or (match and int(match[1]) not in live):
            del views[key]
    if state.get("active_id") not in live:
        state["active_id"] = None
    if state.get("export_id") not in live:
        for key in ("export_id", "export_obs", "zip_bytes"):
            state.pop(key, None)
    if state.get("_movie_key", (None,))[0] not in live:
        state.pop("_movie_key", None)
        state.pop("_movie", None)
    if state.get("_movie_selection", (None,))[0] not in live:
        state.pop("_movie_selection", None)


def remove(state, uid):
    """Remove only the matching run, even if a stale button is clicked twice."""
    _commit(state, [d for d in state["runs"] if d["id"] != uid])


def clear(state):
    """Clear the session's history without reusing run numbers."""
    _commit(state, [])


def save(state, result, obs, label, colors):
    """Only a successful simulation gets a new ID and a comparison colour."""
    uid = state["counter"] + 1
    retained = state["runs"][-(MAX_RUNS - 1) :]
    color = next(c for c in colors if all(d["color"] != c for d in retained))
    row = {"id": uid, "name": label, "run": result, "obs": obs, "color": color}
    state["counter"] = uid
    _commit(state, [*retained, row])
    state["active_id"] = uid
