"""Model geometry and material properties. All physical inputs are in m and d
except K in m/s. Grid row 0 is north. The lower left corner is (0, 0)."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

K_TYPES = {
    "homogeneous": "Homogeneous",
    "random": "Random blocks",
    "cellwise": "Random K in every cell",
    "lens": "Low-K lens",
    "channel": "High-K channel",
    "barrier": "Low-K barrier",
}
ENGINES = {"mfnwt": "MODFLOW-NWT · Newton", "mf6": "MODFLOW 6 · Newton"}
GRIDS = (51, 101, 151, 201, 251, 301, 401)
SECONDS = 86400.0
VERSION = "0.2.2"
MAX_WELLS = 5


@dataclass(frozen=True)
class Config:
    engine: str = "mfnwt"
    size: float = 3000.0
    n: int = 201
    unconfined: bool = False
    b: float = 20.0
    gradient: float = 0.001
    k: float = 1.0e-3
    porosity: float = 0.25
    q: float = 864.0
    well: tuple[float, float] = (1500.0, 1500.0)
    well_on: bool = True
    extra_wells: tuple[tuple[float, float], ...] = ()
    cell_variation: float = 10.0
    field: str = "homogeneous"
    seed: int = 42
    block_x: float = 200.0
    block_y: float = 120.0
    k_min: float = 0.00025
    k_max: float = 0.004
    contrast: float = 10.0
    river: tuple[tuple[float, float], ...] = ()
    stage_offset: float = 0.5
    depth: float = 1.5
    river_cond: float = 2.0
    particles: int = 256
    days: tuple[float, ...] = (50.0, 365.0)

    @property
    def dx(self):
        return self.size / self.n

    @property
    def span(self):
        return self.size - self.dx

    @property
    def x(self):
        return (np.arange(self.n) + 0.5) * self.dx

    @property
    def y(self):
        return self.x[::-1]

    @property
    def bottom(self):
        return 0.0

    @property
    def top(self):
        return self.b + (15.0 if self.unconfined else 0.0)

    @property
    def mean_head(self):
        return self.b + (0.0 if self.unconfined else 10.0)

    @property
    def h_left(self):
        return self.mean_head + self.gradient * self.span / 2

    @property
    def h_right(self):
        return self.mean_head - self.gradient * self.span / 2

    @property
    def river_stage(self):
        return self.mean_head + self.stage_offset

    @property
    def river_bed(self):
        return self.river_stage - self.depth

    @property
    def wells(self):
        """Active requested locations. Keep disabled inputs for later reactivation."""
        return (self.well, *self.extra_wells) if self.well_on and self.q > 0 else ()

    @property
    def well_cells(self):
        return tuple(self.index(x, y) for x, y in self.wells)

    @property
    def centres(self):
        return tuple(
            ((col + 0.5) * self.dx, self.size - (row + 0.5) * self.dx)
            for row, col in self.well_cells
        )

    @property
    def total_q(self):
        return len(self.wells) * self.q

    @property
    def row(self):
        return self.index(*self.well)[0]

    @property
    def col(self):
        return self.index(*self.well)[1]

    @property
    def wx(self):
        return (self.col + 0.5) * self.dx

    @property
    def wy(self):
        return self.size - (self.row + 0.5) * self.dx

    @property
    def simple(self):
        return len(self.wells) == 1 and self.field == "homogeneous" and not self.river

    @property
    def aquifer(self):
        return "Unconfined" if self.unconfined else "Confined"

    @property
    def description(self):
        return (
            f"{self.aquifer} · {K_TYPES[self.field]}"
            + (" + RIV" if self.river else "")
            + (
                " · Pumping off"
                if not self.wells
                else f" · {len(self.wells)} well" + ("s" if len(self.wells) > 1 else "")
            )
            + f" · {self.n} × {self.n}"
        )

    def index(self, x, y):
        # A point on a grid edge belongs to the cell to its east or north.
        return (
            max(0, self.n - 1 - int(y / self.size * self.n + 1.0e-10)),
            min(self.n - 1, int(x / self.size * self.n + 1.0e-10)),
        )

    def validate(self):
        if self.engine not in ENGINES or self.field not in K_TYPES:
            raise ValueError("Choose a supported flow engine and conductivity pattern.")
        if self.n not in GRIDS or not 1000 <= self.size <= 6000:
            raise ValueError("Check the grid dimensions.")
        if not (
            10 <= self.b <= 50
            and 0.0001 <= self.gradient <= 0.004
            and 1.0e-4 <= self.k <= 0.005
            and 0.05 <= self.porosity <= 0.45
            and (self.q == 0 or 100 <= self.q <= 4000)
        ):
            raise ValueError("Check the hydraulic parameters, porosity and abstraction rate.")
        if self.h_right <= 0 or (not self.unconfined and self.h_right < self.top):
            raise ValueError(
                "Reduce the gradient or domain length so that both specified heads are physically admissible."
            )
        if self.field == "cellwise" and not (
            0 <= self.seed < 2**31 and 1 <= self.cell_variation <= 90
        ):
            raise ValueError("Check the random seed and K variation (1 to 90%).")
        if self.field == "random" and not (
            0 <= self.seed < 2**31
            and 0 < self.k_min <= self.k_max
            and self.block_x > 0
            and self.block_y > 0
        ):
            raise ValueError(
                "Check the block sizes, seed and K bounds. Minimum K must be at most maximum K."
            )
        if self.field in ("lens", "barrier", "channel") and not 1 <= self.contrast <= 100:
            raise ValueError("Choose a conductivity contrast between 1 and 100.")
        if self.wells and not (
            1 <= len(self.days) <= 5
            and all(1 <= t <= 3650 for t in self.days)
            and tuple(sorted(set(self.days))) == self.days
        ):
            raise ValueError(
                "Choose one to five distinct travel times between 1 and 3,650 days in increasing order."
            )
        if self.wells and self.particles not in (64, 128, 256, 512, 1024):
            raise ValueError("Select one of the available particle counts.")
        if len(self.extra_wells) >= MAX_WELLS:
            raise ValueError("Select up to five wells.")
        occupied = {}
        for number, (x, y) in enumerate(self.wells, 1):
            if not (0 <= x < self.size and 0 <= y < self.size):
                raise ValueError(f"W{number} is outside the domain.")
            row, col = self.index(x, y)
            if min(row, col, self.n - 1 - row, self.n - 1 - col) < 2:
                raise ValueError(f"Move W{number} at least two cells inside every edge.")
            if (row, col) in occupied:
                raise ValueError(
                    f"W{number} and W{occupied[(row, col)]} occupy the same cell. Move one well or refine the grid."
                )
            occupied[(row, col)] = number
        if self.river:
            if not (self.river_cond > 0 and self.depth > 0 and self.river_bed > self.bottom):
                raise ValueError(
                    "Check river conductance and depth. Keep the bed above the aquifer base."
                )
            if len(self.river) < 2 or not all(
                self.dx <= x < self.size - self.dx and 0 <= y <= self.size for x, y in self.river
            ):
                raise ValueError(
                    "Draw at least two vertices inside the model, outside both specified-head columns."
                )
            for i, j, length in river_intersections(self):
                if (i, j) in occupied:
                    raise ValueError(
                        f"The river crosses the well cell of W{occupied[(i, j)]}. Move that well or edit the river."
                    )
                if j == 0 or j == self.n - 1:
                    raise ValueError("Move the river outside both specified-head columns.")


def river_intersections(c):
    """Split each straight reach at grid faces and sum wetted length per cell.

    A reach exactly on a face is assigned once, to the east or north. Zero
    measure corner touches never produce a river entry.
    """
    lengths = {}
    edges = np.arange(1, c.n) * c.dx
    for (x, y), (x1, y1) in zip(c.river, c.river[1:]):
        a, b = x1 - x, y1 - y
        distance = math.hypot(a, b)
        if distance <= 1.0e-8:
            raise ValueError("Remove repeated adjacent river vertices.")
        cuts = [0.0, 1.0]
        for start, direction in ((x, a), (y, b)):
            if direction:
                t = (edges - start) / direction
                cuts.extend(t[(t > 0) & (t < 1)])
        cuts.sort()
        for u, v in zip(cuts, cuts[1:]):
            if v - u <= 1.0e-12:
                continue
            t = (u + v) * 0.5
            ij = c.index(x + a * t, y + b * t)
            lengths[ij] = lengths.get(ij, 0.0) + (v - u) * distance
    return [(i, j, float(length)) for (i, j), length in lengths.items()]


def conductivity(c):
    """K in m/d. Use the same SplitMix64 stream for blocks and cells.

    Block addresses are fixed in space. Cell addresses refer to this grid.
    For the latter a grid change also changes the physical heterogeneity.
    """
    x, y = c.x[None, :], c.y[:, None]
    if c.field in ("random", "cellwise"):
        if c.field == "cellwise":
            ix = np.arange(c.n, dtype=np.uint64)[None, :]
            iy = ix[:, ::-1].T
            spread = c.cell_variation / 100.0
            lower, upper = c.k * (1 - spread), c.k * (1 + spread)
        else:
            ix, iy = (
                np.floor(z / size + 1.0e-12).astype(np.uint64)
                for z, size in ((x, c.block_x), (y, c.block_y))
            )
            lower, upper = c.k_min, c.k_max
        with np.errstate(over="ignore"):
            z = (ix * np.uint64(0x9E3779B97F4A7C15)) ^ (iy * np.uint64(0xD1B54A32D192ED03))
            z = z + np.uint64(c.seed) + np.uint64(0x94D049BB133111EB)
            z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            z = z ^ (z >> np.uint64(31))
        u = (z >> np.uint64(11)).astype(float) / 2**53
        return SECONDS * np.exp(np.log(lower) + u * np.log(upper / lower))
    val = np.full((c.n, c.n), c.k * SECONDS, dtype=float)
    xx, yy = x / c.size, y / c.size
    if c.field == "lens":
        val[(xx >= 0.22) & (xx < 0.40) & (yy >= 0.42) & (yy < 0.66)] /= c.contrast
    if c.field == "barrier":
        val[(xx >= 0.35) & (xx < 0.39) & (yy < 0.55)] /= c.contrast
    if c.field == "channel":
        val[(yy[:, 0] >= 0.45) & (yy[:, 0] < 0.60), :] *= c.contrast
    return val
