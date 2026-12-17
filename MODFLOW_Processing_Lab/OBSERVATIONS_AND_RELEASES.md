# Head observations and particle releases — v0.30.2

This revision extends the v0.25.0 cloud/desktop code. Model physics, solver
controls, cloud ceilings and saved historical outputs remain under the existing
checks. Revised particle placement applies to new particle runs only.

## HOB and other observations

| Source or target | Handling |
|---|---|
| MF-2005 / MF-NWT HOB | Import names, times, measured heads, cells, fractional offsets, multilayer weights and ITT head changes. Preserve observations in generated scripts and write native HOB output. |
| MF-USG / MF6 with imported or edited HOB definitions | Store the observation definitions with the run; evaluate saved heads using HOB spatial and temporal interpolation. These are labelled **Saved-head equivalent**, not native HOB results. |
| Other native observation packages | Retain their source files when preparing the original engine. HYDMOD, drain-flow observations and MF6 OBS have native execution tests. No additional observation editor is added. |
| Unsupported cross-engine packages | Keep an explicit blocker. An unsupported physical or observation package is never silently discarded to make a target run. |

“Native preservation” copies the source-relative input tree into the generated
script bundle. Physical and ancillary observation package files remain intact;
the selected solver and output controls are applied in a separate workspace.
A retention report records unchanged files and intentional changes. This path
supports readable standalone structured models. It is not a universal translator
for DISU/DISV grids, coupled simulations, hydraulic packages lacking a grid/CHD
adapter, or arbitrary unknown input options. The selected native binary must
support the retained packages. Non-default ancillary cell-budget output switches
are retained rather than enabled indiscriminately.

HOB no longer blocks the checked FloPy reconstruction. Its free-format writer
preserves offsets, weights and time multipliers without the previous writer's
four-decimal rounding. FloPy HOB time-series values still have their native
single-precision representation. Original input files are never rewritten.

## Add or modify head observations

In **Open model**, load the model first, then open **Measured heads · import and
check data**, beside the background-figure importer. Existing HOB measurements
populate the table. Without HOB, it starts empty. **Download example measurement
CSV** creates a coordinate-format example using a valid model-map cell centre,
an illustrative head and the simulation end time. Replace the illustrative
values with measurements; downloading the example does not import it.

Upload a CSV and choose **Load measured data**. The app validates the complete
addition, saves it and shows the converted locations, heads, weights and times in
the table. CSVs append to the current table. Optional time uses an editable import
time in model units when absent. You can edit or add table rows and choose
**Apply head observations**; manual edits remain drafts until applied.

The app stores this table outside the original model. It stays selected while
you move between sections. A new load or reload starts from the original HOB
input again. **Use saved measurements** restores the separate table for
preview and variant generation. **Use original observations only** clears
that selection and keeps the saved table. Restore a previous table before
appending to it. Applying a fresh table replaces the previous saved table.
Solver preferences alone cannot reactivate a table. Explicitly loading a
saved script restores that script's own settings. The enabled shared table
takes precedence over individual script observations.

The shared measurements appear in Original model's scatter/residual maps and
optional observation overlays. A native HOB simulated value is reused only when
its location, times and head-change definition match. New or moved sites are
evaluated from original saved heads using the existing interpolation rules.
Unavailable heads yield an explicit unavailable value, not a guessed residual.
The original files and cached input model are not modified.

**Prepare & run → Head observations · add or modify** retains the same table and
allows CSV additions and manual edits. **Add CSV rows** here stages an addition;
**Apply head observations** commits it. Regenerate/update each engine script
before running. Switching **Use edited head observations for generated models**
off restores each engine profile's preceding observation settings, while retaining
the shared measurements for original-model review. Saved runs keep their own
observation definitions. Existing calibration journals retain fixed targets;
new journals can use the current applied measurements.

Tables are stored under `HEAD_OBSERVATIONS/`, scoped by original source hash and
selected relative name file. The previous `head_observation_settings.json` file
is still readable for its matching source hash and is not overwritten. New saves
use the scoped location. Cloud project downloads include these files.

A minimal CSV is:

```csv
Time,Head
1,24.5
10,24.1
```

Time is elapsed model time, **in the model's time unit**, and Head uses the model's
length unit. Dates are not interpreted as elapsed model times. Missing locations
use an active cell near the grid centre, zero fractional offsets and Head type;
these are visible starting values, not inferred monitoring-well locations.
Check and adjust them before applying.

Optional columns are `Group`, `Name`, `Layer`, `Row`, `Column`, `Row offset`,
`Column offset`, `Type`, `Layer weights`, and `Weight`. Layer/row/column are **one-based** in
the table. Generated names are unique. Explicit duplicate names in an appended
CSV are rejected so existing measurements are not replaced ambiguously.

Use a common Group for time series at the same location. For **Head change**,
provide measured absolute heads: the first value is the reference head and later
values are converted to changes from it. Multilayer observations use a negative
layer count and weights such as `1:0.4,2:0.6`; weights must sum to one. Offsets are
between −0.5 and +0.5 cell widths. Times must be ordered within each group and lie
within the simulation. Native HOB cannot place an observation at time zero when
the first period is transient. A table may contain at most 100,000 measurements;
existing cloud upload/archive-size limits also apply.

### Coordinate-based CSV import

This alternative format is detected from its headers (case-insensitive):

```csv
x,y,z,measured_head,weight,name
615051,5430106,15,24.5,1,OBS001
```

The numbers above are illustrative: replace coordinates, elevation and head with
your measurements. `measured head`, `observed head`, `Head` and `HOBS` are also
accepted head headers. Comma, semicolon or tab separators and UTF-8/BOM files are
supported; numeric values use a decimal point. Names retain leading zeros and
must satisfy the existing HOB limit of 1–12 nonblank characters.

- **Model map coordinates** use the loaded grid's origin and rotation. CSV x/y
  must already share the model coordinate system and length units. No CRS or
  vertical-datum transformation is guessed. The import controls show the loaded
  origin and rotation. Alternatively choose **Local model coordinates**, measured
  from the lower-left grid corner before rotation.
- **Z is observation/screen elevation**, in the same datum as model top and
  bottoms. It selects the containing layer at that row/column. It is not measured
  head, ground elevation, depth below ground or a screen interval. For screens
  contributing to several layers, use the existing multilayer editor instead.
- The importer accounts for nonuniform cell sizes and calculates ROFF/COFF, so
  locations are retained within their cells rather than snapped to cell centres.
  An exact shared face uses the smaller layer, row or column index. Zero-thickness
  cells are excluded. Outside-grid, invalid-elevation and inactive/pass-through
  points stop the whole addition, identifying the affected data rows; no points
  are silently moved or discarded. Do not mix explicit grid indices/offsets and
  XYZ in the same file.
- **Time is optional for coordinate CSVs.** If absent, the import controls show
  one editable observation time for those rows, initially the simulation end.
  Select the appropriate elapsed time for transient measurements, or provide
  `time` for each row. An explicit Time column always takes precedence. The
  existing index-based CSV still requires Time and Head.
- **Weight is retained for future processing only.** Missing weights default to
  1; supplied values must be finite and nonnegative. They remain in the editor,
  saved observation specifications/scripts and comparison tables. They do not
  change heads, raw residuals, fit statistics, the calibration objective or which
  observations participate. A zero weight does not currently exclude a target.
  Statistical Weight is distinct from the existing multilayer `Layer weights`.

MODFLOW-2005/NWT HOB input uses LAYER/ROW/COLUMN, ROFF/COFF, observation time and
observed head, rather than raw x/y/z. MODFLOW-2005 removed the observation-weight
and weighted-residual calculation from the observation process. The application
therefore retains statistical weights separately and does not append them as
unsupported native HOB fields. Original inputs and existing results are preserved.

## Results and comparison

Observed-versus-simulated plots appear below head plots in the original-model
section and comparison section, with individual variant panels. The original
uses filled dots; variants use larger open coloured symbols. A 1:1 line, RMSE,
mean residual and availability counts accompany the plots. Head changes are
plotted separately from absolute heads. Each run uses its saved observation set;
edited runs can therefore contain different or additional measurements.

Observation times are independent of the currently displayed map snapshot.
Native HOB output is preferred. Saved-head equivalents use the HOB rectangular,
triangular or linear spatial basis, explicit multilayer weights, steady-step
endpoints and transient time interpolation. Missing bracketing time steps, dry
cells and missing outputs remain unavailable, with a reason; they are not set to
zero or silently extrapolated. Large snapshots are reused across observation
locations, keeping at most two head arrays in the evaluator cache. The complete
observation table can be downloaded as CSV. Successful variant runs also save
`head_observation_results.csv` and `head_observations.json` beside their receipts.

## Particle release defaults

**Tracking and release settings → One particle in every nth eligible cell by default**
sets the initial allocation for boundary objects, rectangles, shapefile areas
and drawn polygons/lines. The integer beside the toggle starts at **1** (every
eligible cell); use **5**, **10** or **20** to reduce large releases. With the
toggle off, the existing total-count default is retained.

Each table contains **Particle allocation**, **Particles** and **Every nth cell**.
With **Per eligible cell**, Particles is the count in each selected cell; with
**Total particles**, it is the total for that object and spacing is ignored.
Untouched default rows follow global changes; explicit count/allocation/spacing
overrides are retained. Zero particles disables the object.

Wet/dry and boundary exclusions are applied first. The remaining unique cells
are placed in a fixed spatial (Morton) order; the first and then every nth cell
are used. Thus a nonempty object retains at least one selected cell, and its
selected-cell count is the ceiling of eligible cells divided by n. This is cell
sampling, not a physical-distance grid or an area/flux-weighted release.

The eligibility table shows eligible and selected cells, spacing and final
particle totals. Counts of **1,000 or more** are marked red. The existing
200,000-particle hard limit and cloud resource limits remain in force.

### Map-drawn lines

In **Draw release areas on the map**, choose **Polygon** or **Line**. A polygon
needs at least three corners; a line needs at least two and may have multiple
segments. Choose model layers and particle spacing in the table below the map.
Polygons keep the existing centre-in-polygon selection. Lines use cells crossed
for a positive length: corner-only contacts do not select a cell, and a line
exactly along an internal grid edge selects both adjacent cells. Selected layer,
active/wet-cell and optional boundary filters still apply. Particles start in
the selected cells, not at arbitrary positions along the drawn line itself.
Existing drawn polygons remain compatible. Shapefile upload remains polygon-only.

One particle is centred in its cell/release face. Multiple particles in wells,
MNW points and single-cell boundary objects use a circle inside the appropriate
release plane, adjusted for physical cell dimensions. Area releases use a
rectangular subcell pattern. Allocation remains geometric, not flux-weighted or
volume-weighted. Existing saved MODPATH trajectories are not recomputed.

## Mixed-direction tracking

MODPATH uses one tracking direction per simulation. Forward and backward releases
therefore run separately, as do different release times. The notice above Run
MODPATH lists the number of result batches and passes. Focus/full-range animation
adds a sampling pass to each batch; it does not create another scientific result
or rerun MODFLOW. The original pathlines and endpoints remain authoritative.

After a mixed batch the app asks which direction/release to display. Use the
**Show results** buttons or saved-run selection and Load button. No result is
silently chosen just because it finished last. Renaming/deleting and all existing
result files remain available. Batch membership is stored in each result receipt.

At 1,000 particles, start with a smaller trial if capacity is uncertain. This is
an advisory threshold, not a physical or universal hardware limit. Grid size,
travel distance, stagnation and saved output also matter. The current timeout is
shown in the warning; local users can increase it before starting. Community
Cloud keeps its 300-second timeout and existing resource ceilings.

## Animation time range and durations

**Focus time** is the default: 10 display years (3650 days), five seconds to show
the focus in detail, then five seconds for any remaining journey. Times are
linear through the focus and logarithmically spaced afterwards, reaching the
last computed endpoint. If all particles end sooner, their full journey uses
only the focus playback duration. The focus is not a physical stop condition.

The days/years switch converts the value immediately. Display years have 365
days as requested; a model whose native year is 365.25 days is converted through
seconds without altering its time units. Undefined model units remain native
and cannot be relabelled as days or years.

**Specified animation horizon** shows the chosen elapsed tracking interval.
**Full computed particle journeys** samples the full endpoint range uniformly.
Both have one editable playback duration. The app derives at most 360 sampling
intervals, aiming at 15 samples per playback second. Existing position-count and
float32 output-precision checks apply before native sampling. Very close time
points that round to the same float32 value are merged, retaining the final one.

HTML speed choices are 0.1×, 0.25×, 0.5×, 0.75×, 1×, 1.5×, 2× and 5×. The tracking
clock uses display years at ten years or longer, otherwise days where known.
GIF/MP4 resample screen time at the chosen export frame rate, preserving playback
duration plus one final endpoint frame. Old results without timing metadata keep
their previous viewer/export timing. The original-path fallback also retains any
new focus schedule after an optional native replay failure.

## Animation trails

Already traversed path history starts empty at release, in either tracking
direction, and grows as a thin grey line. Full-path preview and reverse playback
preferences are stored separately for each run; a new run starts with both off. The selected
recent travel-time window is drawn over it as a thicker line in the particle's
colour. The duration presets/custom value and model time-unit conversion remain
available. Turning recent trails off leaves the grey history visible. The
separate Full paths option can additionally show the trajectory ahead of the dot.
Reverse playback clips history and the recent window in the reversed presentation
direction. Particle positions, endpoint times and MODPATH tracking direction are
unchanged. The same rules apply to the HTML viewer and GIF/MP4 exports.

## Animation recovery

Native time-series playback remains the first choice when saved and verified.
Automatic timing still checks a particle-only replay against the original
endpoints; the endpoint tolerance has **not** been relaxed. If a replay fails or
changes endpoints, its data are rejected. Animation can instead interpolate in
travel time along the **original saved pathlines**, retaining their bends and
original termination times. This display approximation is labelled in the app,
offline HTML and GIF/MP4 exports. It does not recompute tracking or modify the
original results. It is not a new exact MODPATH time-series calculation.

Opening a historical pathline-only run (including a previously rejected replay)
now prepares this display fallback without a flow or MODPATH rerun. Missing or
inconsistent original pathlines/endpoints still produce an explicit message;
they are not repaired by inventing motion. The streaming reader retains only
selected particles and caps retained path vertices at 2,000,000. Display remains
limited to 2,000 particles. If more than 300,000 path vertices would be sent to
the viewer, trails join sampled frames; reduce the displayed subset for detailed
path geometry. Cloud file-reading limits are unchanged.

## Primary technical references

- [USGS MODFLOW-2005 HOB input guide](https://water.usgs.gov/ogw/modflow/MODFLOW-2005-Guide/hob.htm)
- [USGS observation-process changes and removal of statistical weights](https://water.usgs.gov/ogw/modflow/MODFLOW-2005-Guide/OBS.pdf)
- [USGS HOB spatial-basis source, SOBS2BAS7HBF](https://github.com/MODFLOW-ORG/modflow6/blob/master/utils/mf5to6/src/MF2005/obs2bas7.f)
- [FloPy 3.10 HOB documentation](https://flopy.readthedocs.io/en/3.10.0/source/flopy.modflow.mfhob.html)

- [USGS MODPATH 7 documentation](https://pubs.usgs.gov/publication/ofr20161086)

- [FloPy MODPATH 7 direction and time-point interface](https://flopy.readthedocs.io/en/3.10.0/source/flopy.modpath.mp7sim.html)
