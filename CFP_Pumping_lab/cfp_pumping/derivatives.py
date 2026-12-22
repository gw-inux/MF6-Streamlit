"""Signed drawdown derivatives, following Pumping Test Derivatives v1.2.

All time arguments are in seconds. The midpoints of finite-difference
intervals are part of the output. A derivative is never assigned to t=0.
"""

import numpy as np
import pandas as pd

METHODS = ("Midpoint", "Bourdet")
COLUMNS = ("pump", "obs_conduit", "obs_matrix")


def differentiate(time, values, method="Midpoint", spacing=0.2):
    """d s / d ln(t) for one or more channels on a common positive clock.

    The Bourdet spacing is measured in log10 cycles on EACH side, as in
    compute_log_derivative in applied_derivative_utils.py. Edge brackets
    use the available first/last measurements, excluding the estimate itself.
    """
    t = np.asarray(time, dtype=float)
    s = np.asarray(values, dtype=float)
    if t.ndim != 1 or s.ndim not in (1, 2) or s.shape[0] != len(t):
        raise ValueError("Provide one drawdown row per time.")
    if (
        not np.all(np.isfinite(t))
        or not np.all(np.isfinite(s))
        or np.any(np.diff(t) <= 0)
        or np.any(t < 0)
    ):
        raise ValueError("Times must be increasing and all data finite.")
    if len(t) and t[0] == 0:
        t, s = t[1:], s[1:]

    def col(x):
        return x[:, None] if s.ndim == 2 else x

    if method == "Midpoint":
        td = (t[:-1] + t[1:]) * 0.5
        return td, np.diff(s, axis=0) / col(np.diff(t)) * col(td)
    if method != "Bourdet" or not np.isfinite(spacing) or spacing <= 0:
        raise ValueError("Choose Midpoint or Bourdet and a positive spacing.")
    if len(t) < 3:
        return t[:0], s[:0]
    x = np.log10(t)
    i = np.arange(1, len(t) - 1)
    left = np.maximum(np.searchsorted(x, x[i] - spacing, side="right") - 1, 0)
    right = np.minimum(np.searchsorted(x, x[i] + spacing), len(t) - 1)
    u = np.log(t)
    dl, dr = col(u[i] - u[left]), col(u[right] - u[i])
    vl, vr = (s[i] - s[left]) / dl, (s[right] - s[i]) / dr
    return t[i], (dr * vl + dl * vr) / (dl + dr)


def series(r, obs, method="Midpoint", spacing=0.2):
    """For recovery, differentiate residual drawdown against time since shutoff."""
    h = r.heads(obs)
    s = h[0] - h
    result = {}
    for name, start, end in (
        ("Pumping", 0, r.stop + 1),
        ("Recovery", r.stop, len(r.t)),
    ):
        td, d = differentiate(
            r.t[start:end] - r.t[start], s[start:end], method, spacing
        )
        result[name] = (td + r.t[start], d)
    return result


def table(
    r, obs, method="Midpoint", spacing=0.2, window="Full test", selected=(0, 1, 2)
):
    blocks = []
    for phase, (td, d) in series(r, obs, method, spacing).items():
        if window not in ("Full test", phase):
            continue
        data = {
            "phase": phase,
            "time_s": td,
            "phase_time_s": td - (0 if phase == "Pumping" else r.t[r.stop]),
            "method": method,
            "spacing_log10_each_side": spacing if method == "Bourdet" else np.nan,
        }
        for j in selected:
            data[COLUMNS[j] + "_ds_dln_phase_time_m"] = d[:, j]
        blocks.append(pd.DataFrame(data))
    return pd.concat(blocks, ignore_index=True)
