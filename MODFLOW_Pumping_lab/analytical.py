"""One fully penetrating extraction well in steady uniform discharge.

Coordinates are offsets in metres from the well. Positive x is downgradient.
Inputs use m and d, and heads are heights above the flat aquifer base.
See THEORY.md for equations, signs, limitations and the Dupuit datum.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.optimize import brentq

_PI = math.pi
# Gauss–Legendre quadrature on [0,1] for the variable-thickness correction.
_nodes, _weights = np.polynomial.legendre.leggauss(40)
_nodes = 0.5 * (1.0 + _nodes)
_weights = 0.5 * _weights


def _mirror(x, y):
    """Continue the upper half around the downstream axis, omitting its duplicate."""
    return np.r_[x, x[-2::-1]], np.r_[y, -y[-2::-1]]


def _axis_time(x):
    """Confined, dimensionless. Stable around the well and near stagnation."""
    if abs(x) < 1e-4:
        return x * x * (0.5 + x * (1 / 3 + x * (0.25 + 0.2 * x)))
    return -x - math.log1p(-x)


def _confined(tau):
    """Bear and Jacobs (1965) in axes with flow towards +x."""
    # Axis limits. The upstream root is negative and unbounded. The downstream
    # root is between 0 and 1, indistinguishable from 1 at very large tau.
    right = math.nextafter(1.0, 0.0)

    def residual(x):
        return _axis_time(x) - tau

    left = brentq(residual, -2 * (tau + 1.0), 0.0, xtol=1.0e-15)
    right = brentq(residual, 0.0, right, xtol=1.0e-15) if residual(right) > 0 else 1.0

    # Cosine spacing resolves both nose and tail. Extra points resolve the
    # short, curved ends when the length is many times the stagnation distance.
    p = 0.5 * (1.0 - np.cos(np.linspace(0.0, _PI, 361)))
    x = left * (1.0 - p) + right * p
    if right - left > 40.0:
        d = np.geomspace(1.0e-5, 20.0, 180)
        x = np.unique(np.r_[x, left + d, right - d])

    # The physical solution is the first nonnegative root in [0, pi].
    # Using expm1, sin²(y/2) avoids cancellation in the small-tau limit.
    target = np.expm1(-tau - x) + x
    lo = np.zeros_like(x)
    hi = np.full_like(x, _PI)
    for _ in range(52):
        y = 0.5 * (lo + hi)
        above = target + 2.0 * np.sin(0.5 * y) ** 2 + x * (np.sinc(y / _PI) - 1.0) > 0.0
        hi = np.where(above, y, hi)
        lo = np.where(above, lo, y)
    y[[0, -1]] = 0.0
    return _mirror(x, y)


def _positions(u, s, c, d, f):
    """Dimensionless radius and x along a streamline, including both axes.

    c, d, f = cos²(theta/2), sin²(theta/2), sin(theta) at the endpoint.
    At integration point u the angle has tan(half-angle) reduced by exp(u-s).
    Writing angle differences with atan avoids subtracting nearly equal angles.
    """
    e = np.exp(u - s)
    de = d * e * e
    ratio = -np.expm1(-u) / (c + de * np.exp(-u))
    z = 0.5 * f * e * ratio
    # atan(z)/z tends to one at both axes.
    scale = ratio * np.divide(np.arctan(z), z, out=np.ones_like(z), where=z != 0.0)
    return (c + de) * scale, (c - de) * scale


@dataclass(frozen=True)
class Reference:
    """Positive q is abstraction (m³/d), k is in m/d, porosity is effective.

    length spans the two constant-head cell centres. x_well is distance
    from the left centre to the pumping cell centre. The reference well
    radius only enters the unconfined travel-time integration.
    """

    k: float
    q: float
    porosity: float
    thickness: float
    h_left: float
    h_right: float
    length: float
    unconfined: bool = False
    x_well: float | None = None
    well_radius: float = 0.10

    def __post_init__(self):
        if self.x_well is None:
            object.__setattr__(self, "x_well", self.length / 2.0)
        if not all(
            map(
                math.isfinite,
                (
                    self.k,
                    self.q,
                    self.porosity,
                    self.thickness,
                    self.h_left,
                    self.h_right,
                    self.length,
                    self.x_well,
                    self.well_radius,
                ),
            )
        ):
            raise ValueError("Analytical inputs must be finite.")
        if min(self.k, self.q, self.thickness, self.well_radius) <= 0.0:
            raise ValueError("K, pumping, thickness and well radius must be positive.")
        if not 0.0 < self.porosity <= 1.0:
            raise ValueError("Effective porosity must be in (0, 1].")
        if not 0.0 < self.x_well < self.length:
            raise ValueError("The analytical well must be between the two head boundaries.")
        if self.h_left <= self.h_right:
            raise ValueError("The reference needs a positive gradient from left to right.")
        if self.unconfined and self.h_right <= 0.0:
            raise ValueError("Both unconfined heads must exceed the aquifer base.")

    @property
    def flux(self):
        """Undisturbed discharge per unit width [m²/d]."""
        b = 0.5 * (self.h_left + self.h_right) if self.unconfined else self.thickness
        return self.k * b * (self.h_left - self.h_right) / self.length

    @property
    def width(self):
        """Full asymptotic width far upstream [m]."""
        return self.q / self.flux

    @property
    def stagnation(self):
        """Distance downstream to the stagnation point [m]."""
        return self.width / (2.0 * _PI)

    @property
    def ambient_thickness(self):
        """Undisturbed saturated thickness at the well [m]."""
        if not self.unconfined:
            return self.thickness
        w = self.x_well / self.length
        return math.sqrt((1.0 - w) * self.h_left**2 + w * self.h_right**2)

    @property
    def datum_radius(self):
        """Reference radius [m] at which the well potential is set to zero."""
        return math.sqrt(self.x_well * (self.length - self.x_well))

    def envelope(self, upstream_m):
        """Grubb dividing streamline from upstream via the nose and back [m]."""
        if not math.isfinite(upstream_m) or upstream_m < 0:
            raise ValueError("The upstream plot distance must be finite and nonnegative.")
        a = self.stagnation
        # The transformed equation also has a zero at 0. Bracket from pi/2.
        ymax = brentq(
            lambda z: z * math.cos(z) + (upstream_m / a) * math.sin(z), _PI / 2.0, _PI, xtol=1.0e-15
        )
        y = np.linspace(ymax, 0.0, 481)
        x = a * np.cos(y) / np.sinc(y / _PI)
        x[0] = -upstream_m
        return _mirror(x, a * y)

    def isochrone(self, days):
        """Closed curve (x, y) [m] for positive travel time [d].

        Confined point-well solution or semi-analytical Dupuit model to a
        finite well radius. Raises ValueError for unsupported scenarios.
        """
        if not math.isfinite(days) or days <= 0.0:
            raise ValueError("Travel time must be finite and positive.")
        x, y = self._curve(float(days))
        return x.copy(), y.copy()

    @lru_cache(maxsize=64)
    def _curve(self, days):
        a = self.stagnation
        tau = days * self.flux / (self.porosity * self.ambient_thickness * a)
        if self.unconfined:
            x, y = self._dupuit(tau)
        else:
            x, y = _confined(tau)
        return a * x, a * y

    def _dupuit(self, tau):
        """Variable saturated thickness, integrating analytically known streamlines."""
        a = self.stagnation
        rw = self.well_radius / a
        scale = self.q / (_PI * self.k * self.ambient_thickness**2)
        log_datum = math.log(self.datum_radius / a)
        if rw >= 1.0:
            raise ValueError("The reference stagnation point lies inside the assumed borehole.")
        if 1.0 + scale * (math.log(rw) - log_datum - rw) <= 0.0:
            raise ValueError(
                "The Dupuit reference dewaters at its assumed well radius. "
                "Reduce pumping or increase K or saturated thickness to show travel times."
            )

        # Uniform angular sampling plus extra rays near the upstream axis for
        # elongated curves. theta is the polar angle at the isochrone, not the
        # launch angle on the well circumference.
        theta = np.linspace(0.0, _PI, 241)
        if tau > 10.0:
            theta = np.unique(np.r_[theta, _PI - np.geomspace(0.01 / tau, 0.5, 240)])
        c, d, f = np.cos(theta / 2.0) ** 2, np.sin(theta / 2.0) ** 2, np.sin(theta)
        c[-1] = f[-1] = 0.0
        lo = np.zeros_like(theta)
        # When s is large, the radial coordinate saturates to the separatrix
        # at machine precision. Avoid exponentials with very large arguments.
        hi = 32.0 - 0.5 * np.log(np.maximum(c, 1.0e-22))
        hi[-1] = 30.0

        # Bracket time on each ray independently. The integration coordinate
        # u runs from the point sink (0) to the target (s); d(tau)=R h/H du.
        for _ in range(48):
            s = (lo + hi) * 0.5
            # Find u at the well wall by Newton steps, using dR/du = 1-X.
            wall = np.full_like(s, rw)
            for _ in range(6):
                r, x = _positions(wall, s, c, d, f)
                wall -= (r - rw) / (1.0 - x)
            interval = np.maximum(0.0, s - wall)
            u = wall[:, None] + interval[:, None] * _nodes
            r, x = _positions(u, s[:, None], c[:, None], d[:, None], f[:, None])
            h2 = 1.0 + scale * (np.log(r) - log_datum - x)
            if np.any(h2 <= 0.0):
                raise ValueError("The Dupuit reference encountered unsaturated streamlines.")
            t = interval * ((np.sqrt(h2) * r) @ _weights)
            above = t >= tau
            hi = np.where(above, s, hi)
            lo = np.where(above, lo, s)
        r, x = _positions(s, s, c, d, f)
        return _mirror(x[::-1], (r * f)[::-1])
