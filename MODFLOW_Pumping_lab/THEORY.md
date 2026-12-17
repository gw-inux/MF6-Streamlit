# Which water reaches the well, and when?

A **capture zone** contains the groundwater that eventually reaches a pumping well.
A **50-day isochrone** joins points with 50 days of advective travel time remaining.
A hydraulic-head contour joins points with equal head. Even in a steady flow field, these
three curves answer different questions.

## Experiments with several wells or a river

With **Pumping wells (WEL)** off, the two specified heads drive regional flow.
An optional river can recharge or drain the aquifer. There is no well capture
zone in that run. Compare its heads and river budget with an otherwise
identical pumped run. If A is the baseline and B is pumped, the map shows
$h_B-h_A$. Positive drawdown is $h_A-h_B$.

With $N$ active wells, each abstracts $Q$. The combined withdrawal is $NQ$.
MODFLOW solves one flow field for all wells. MODPATH releases a separate
particle group at each well. Selecting W2 isolates its trajectories in this
shared field. To investigate W2 alone, run a separate one-well scenario with
that location. For fixed linear confined conditions the drawdowns superpose.
Capture boundaries and travel times must be determined in the combined field.

In **Random K in every cell**, the seed and cell indices determine an independent
log-uniform sample between $K_0(1-f)$ and $K_0(1+f)$, with $f=0.10$ initially.
$K_0$ is the centre of the specified bounds on a linear scale. The mean of the
sample may differ. The length scale of this variation changes with grid size.
Use fixed physical **Random blocks** for a refinement study of the same K field.

## Reference model

The analytical overlay is initially off. It is offered for a single active well
in a uniform aquifer without a river. The reference assumes a horizontal, homogeneous, isotropic aquifer, a
fully penetrating well and steady abstraction. It neglects recharge, dispersion,
rivers and the influence of outer boundaries on the pumping disturbance. All
coordinates are relative to the well. Positive $x$ points east, along the regional
flow, and $y$ points north. The extraction magnitude $Q$ is positive in m³/d.
MODFLOW uses the opposite sign for its WEL entry.

Use hydraulic conductivity $K$ in m/d and effective porosity $n_e$.
Let $L$ be the distance **between the centres** of the two constant-head columns.
The left and right undisturbed heads $h_L>h_R$ are heights above the flat base.
The regional discharge per unit width $U$ in m²/d is

$$
U_\mathrm{confined} = K b\,\frac{h_L-h_R}{L}, \qquad
U_\mathrm{Dupuit} = \frac{K}{2L}(h_L^2-h_R^2).
$$

Here $b$ is the confined aquifer thickness. The Dupuit case has uniform background
**discharge per unit width** and spatially variable saturated thickness. Its
undisturbed water table has a linear squared height. The imposed gradient is the
mean head drop per metre between the two head boundaries.

The lab centres the unconfined boundary heights on the value chosen for
the confined thickness. Consequently, $(h_L+h_R)/2=b$. Switching aquifer
type alone preserves $U$, the ideal capture width and the stagnation
distance. Look for changes in the head profile and the travel times.

## Infinite-time capture boundary

Following Grubb (1993), set $a=Q/(2\pi U)$ and $\theta=\operatorname{atan2}(y,x)$.
The dividing streamline satisfies $U y=Q\theta/(2\pi)$, or equivalently

$$
x=a\theta\cot\theta,\qquad y=a\theta,\qquad -\pi<\theta<\pi .
$$

| Quantity | Expression |
| --- | --- |
| Downstream stagnation or culmination point | $(a,0)$ |
| Full width at the well cross section, $x=0$ | $Q/(2U)$ |
| Full asymptotic width far upstream | $Q/U$ |

The far-upstream width follows directly from continuity. The width cut by
the left model boundary is generally smaller. The stagnation point has zero
velocity, so a finite-time contour can approach it arbitrarily closely.

## Confined isochrones

For a point sink in an infinite aquifer, the Bear and Jacobs (1965) solution
can be written using $X=x/a$, $Y=y/a$ and $\tau=Ut/(n_e b a)$ as

$$
\exp(-\tau-X)=\cos Y-X\frac{\sin Y}{Y}.
$$

Along the centreline the limiting equation is $\tau=-X-\ln(1-X)$, with one
negative root and one root in $(0,1)$. The code brackets those roots, solves for
the upper branch $0\leq Y<\pi$ between them, then reflects the curve. This
avoids a polar-angle singularity at the centreline. For extreme travel times,
a finite-time curve and the divide may coincide to floating-point precision.

**Independent check.** The mobile pore volume enclosed by a confined isochrone
must be $Qt$. For the initial confined case, $K=86.4$ m/d, $b=20$ m,
gradient $0.001$, $Q=864$ m³/d and $n_e=0.25$. The asymptotic width is
500 m and the stagnation distance is 79.58 m. Expected centreline positions and areas are

| Time | Upstream $x$ | Downstream $x$ | Area |
| --- | ---: | ---: | ---: |
| 50 d | −64.54 m | 41.61 m | 8,640 m² |
| 365 d | −235.70 m | 73.07 m | 63,072 m² |

### Why the numerical contour is often larger

MODPATH starts its clock on the faces of the finite well cell. If that cell
receives only inflow, the tracked perimeter closes, and no particle has yet
reached a source, the area swept **outside** the cell obeys approximately

$$
n_e b (A_\mathrm{MP} - \Delta x^2) = Q t.
$$

On the initial 201 × 201 grid the well cell occupies about 222.77 m². Its
contribution to the enclosed area is much more apparent at 50 days than
at 365 days. Compare the raw contours before applying this diagnostic.
Try doubling the resolution to see how quickly the geometric offset
decreases. The check assumes a confined aquifer of uniform thickness and
porosity, a strong sink and no intervening sources or sinks.

## Unconfined isochrones

Grubb's infinite-time boundary does not by itself determine travel time.
The lab uses a **semi-analytical Dupuit calculation**. It integrates travel
time along the exact streamlines of the uniform-discharge plus sink field,
allowing velocity to vary with saturated thickness.

The undisturbed squared thickness at the well is
$H^2=(1-w)h_L^2+w h_R^2$, where $w$ is the well's fractional distance
from the left constant-head centre to the right one. For radial distance $r$,

$$
h^2 = H^2-\frac{2U x}{K}+\frac{Q}{\pi K}\ln\left(\frac{r}{r_0}\right),
\qquad \mathbf v=\frac{1}{n_e h}
\left[(U,0)-\frac{Q}{2\pi r^2}(x,y)\right].
$$

The reference needs a datum for the logarithmic well potential. The lab sets
$r_0=\sqrt{d_L d_R}$, the geometric mean of the distances from the well to the
two constant-head centres along $x$. This choice makes the two well-induced
potential changes on the centreline average to zero. It cannot satisfy every
point on both head boundaries. The assumed well radius is **0.10 m**. The
calculation stops at that radius and suppresses travel-time curves when the
reference dewaters there or the stagnation point lies inside the borehole.

For reproducibility, let $R=r/a$ and let $\theta_0$ label a streamline on the
upper half-plane. Along it, $Y=\theta-\theta_0$. With
$u=\ln[\tan(\theta/2)/\tan(\theta_0/2)]$, the time increment is
$dt=(n_e a/U)hR\,du$. The implementation brackets the endpoint along each ray,
locates the well wall on that streamline and evaluates the integral by 40-point
Gauss–Legendre quadrature. The tests independently integrate the Cartesian
velocity forward from isochrone vertices to the borehole.

## Reading discrepancies

- Compare the homogeneous confined case first. The model has a finite rectangle,
  specified heads on two sides, no flow on the other two, and a finite pumping
  cell. Refine the grid to test sensitivity to the pumping cell and particle release.
- When a particle reaches a source before the requested time, its track ends
  there. A missing section of an isochrone can be physically meaningful.
- In the unconfined case, the assumed potential datum and borehole radius
  influence travel time. The infinite-domain reference can extend beyond the
  model and does not impose a confining ceiling. Inspect only the portion with
  physically meaningful saturated thickness.
- With interacting wells, heterogeneous conductivity or river exchange, use a
  separate homogeneous one-well run as the baseline. Each isochrone joins
  adjacent releases for one well. If a trajectory passes through another weak
  pumping cell, the lab flags that group and withholds its area. Inspect the
  grid and flow directions before attributing groundwater to individual wells.
- A river acts through the upper face of a model cell. Mid-depth particle
  counts cannot measure its volumetric contribution. Inspect the separate
  inflow and outflow rates in the water budget.

## Sources

- Grubb, S. (1993). [Analytical Model for Estimation of Steady-State Capture Zones of Pumping Wells in Confined and Unconfined Aquifers](https://doi.org/10.1111/j.1745-6584.1993.tb00824.x). *Ground Water*, **31**(1), 27–32.
- Bear, J., & Jacobs, M. (1965). [On the movement of water bodies injected into aquifers](https://doi.org/10.1016/0022-1694(65)90065-X). *Journal of Hydrology*, **3**(1), 37–57.
- Bakker, M., & Post, V. [Well capture zones, §7.2](https://interactive-education.gw-project.org/analytical-groundwater-modeling/chap7/7.2_capture_zones.html), *Analytical Groundwater Modeling*. Equations 7.13–7.16 give the capture envelope and confined travel time in the coordinate convention used here.
- Pollock, D. W. (2016). [User guide for MODPATH Version 7](https://doi.org/10.3133/ofr20161086). USGS Open-File Report 2016–1086.
