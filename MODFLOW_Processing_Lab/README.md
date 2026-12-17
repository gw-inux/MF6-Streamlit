# MODFLOW Processing Lab — v0.35.1

Review a MODFLOW model, prepare MF-2005/NWT/USG/MF6 variants, compare their results
and solver behavior, calibrate parameters against head observations, and run MODPATH particle tracking with static and animated
visualizations.

Developed by **Dr. Thomas Reimann · GeoCentric-Env**.

## Sensitivity analysis and calibration

Section 5 runs local finite differences, manual calibration and bounded
automatic calibration using a successful flow run selected from section 3.
Each study saves its YAML and per-step scripts/listings inside its engine
variant folder. Particle tracking is section 6. See
[Calibration](CALIBRATION.md) for the method, parameter rules, YAML workflow
and replay commands. Update dependencies before running this revision.

The review ZIP includes two model ZIPs and instructions in the examples folder.
Start with the steady NWT model to check native PVAL. Use the transient pumping
and recovery exercise to compare parameter sensitivity across engines.

## Community Cloud

See [CLOUD_DEPLOYMENT.md](CLOUD_DEPLOYMENT.md) for the repository layout,
shared Linux binaries, resource limits and session-download workflow.

Recommended main file: `MODFLOW_Processing_Lab/streamlit_app.py`, using Python 3.12.
The root `MODFLOW_Processing_Lab.py` launcher is also supplied. Keep the existing
repository `bin/` files; no binary is downloaded during a user session.

Cloud ceilings are 1,000,000 cells, 366 stress periods, 3,660 total time steps and
5,000,000 cells × time steps, with additional memory/output safeguards. Original
inputs are not truncated or coarsened. Files are temporary: download results
before leaving the session.

## Desktop

The unrestricted local entry point is retained. From this folder, in a separate
Python process:

```bash
python -m pip install -r requirements.txt
python install_engines.py
python -m streamlit run app.py
```

The local installer is optional if your executable folder/PATH already contains
the programs. Cloud and desktop entry points use the same numerical builders.

### Returning to a desktop model

On Windows, start the desktop app with **start_app.bat**. Keep the hidden
`.streamlit/config.toml` folder and file together with the app, and restart
the local Streamlit process once after upgrading. The desktop configuration
allows a disconnected session to reconnect for up to one hour. No timer
closes an actively connected model.

If a refresh or a longer interruption creates a new session in that tab, the
app can reopen the same project and name file while the local server is
running. It checks the original folder contents first. A changed or missing
source requires your confirmation. A fresh session can lose unsaved edits.
Use **Use saved measurements** to reactivate separate head measurements.
No flow or particle computation restarts automatically.

The tab holds a random identifier. The server keeps at most 32 small selection
records in memory. Closing the tab, restarting the server, blocking tab storage
or evicting an older record can require selecting a project again. The recovery
feature does not write a project history to disk.

### Opening saved MODPATH results

Select the flow run in section 6.1 and the particle run in section 6.4. The
plot follows the selected run immediately. A single successful standalone run
opens automatically. A new mixed submission requires an explicit selection.
**Load particle results** rereads the files, for example after restoring a
missing output. Animation is built on demand from the selected saved files.
A warning identifies unavailable outputs. If the saved positions are missing,
the viewer can interpolate along verified pathlines with matching endpoints.
That approximation is labelled in the viewer.

## Projects with more than one original model

Keep each model and its related files together under `ORIG_MODEL`. Select the
name file in section 1 and click **Load model and outputs**. With multiple
recognized name files, new outputs use a model subfolder. For `gv86.nam` the
destinations are

| Content | Location within the project |
| --- | --- |
| MF-2005 | `VAR_MF2005/gv86_2005/` |
| MF-NWT | `VAR_MFNWT/gv86_nwt/` |
| MF-USG | `VAR_MFUSG/gv86_usg/` |
| MODFLOW 6 | `VAR_MF6/gv86_mf6/` |
| Reference runs | `BASELINE/gv86_original/` |
| MODPATH on existing original outputs | `PARTICLE_ORIGINAL/gv86_original/PARTICLE_TRACKING/` |
| Shared source reconstruction and numerical settings | `FLOPY_MODEL/gv86/` |
| Separate measurements and background maps | `HEAD_OBSERVATIONS/gv86/` and `MAP_BACKGROUNDS/gv86/` |

Each engine folder contains the model's prepared scripts, `SAVED_SCRIPTS/`,
flow-run folders and `CALIBRATION/` studies, including sensitivity analyses.
Particle results for a computed flow run stay inside that run. Repeated name
file stems get a short, stable suffix derived from their relative path.
For MODFLOW 6 simulations with `mfsim.nam` in a subdirectory, the enclosing
directory supplies the model name.

Single-model projects keep the previous layout. No existing files are moved.
Earlier outputs remain accessible when their recorded name file and source
fingerprint match. The fingerprint covers the complete original input tree.
Adding, moving or editing files there can invalidate an older run or table.
Keep the original tree intact if you need to resume a study.

## Original model geometry

Under **Original Model → 2.1 Overview and input values → Layer elevations and geometry
maps**, select Model top elevation, Layer top elevation or Model bottom elevation.
Layer-top maps support an individual layer or all layers as separate figures.
These are input elevations in the model vertical datum. Layer 1's top is the
model top; lower layer tops account for any quasi-3D confining beds.
Model-top/bottom maps cover the footprint of all active layers; individual
layer-top maps use that layer's active cells. Existing grid, background-image,
colour-key and PNG/PDF export settings apply.

Under **Cross-section positions and display**, choose **Point on map**.
Select a layer and click a location to move the row and column immediately.
The readout below the map gives the clicked X and Y, one-based layer, row and
column, and the centre used for the cuts. The section layer filter determines
the displayed layers independently of the map layer.

Turn on **Add a second section point** and select A or B to move that location.
You can also enter row and column numbers for both points. The profiles for
each quantity share one figure, elevation range and legend. Coincident cuts
are shown once. Select PNG at 300 or 600 dpi or PDF and click **Save
cross-sections**. In Compare, you can reuse the positions from Original model
or choose the comparison positions independently.

Vertical guides show which columns cross each row and which rows cross each
column. Each guide follows the corresponding map line through the cell centre.
When a section is too flat or narrow for labels beside the lines, the panel
heading lists the crossings. Both the preview and the saved figure show them.

The lab draws all selected cells in batches. It reuses unchanged section
previews within your session for up to ten minutes. A change to the plotted
data or display settings creates a new preview. The download uses the same
sections and renders the selected format at the requested resolution.

For maps and cross-sections, **Visualization settings → Colour head observations by** offers
uniform symbols, model layer, Map X and Map Y. The light-to-dark blue scale
follows increasing layer numbers or map coordinates. Models with more than
ten layers use ten contiguous groups. Coordinate intervals use the whole map
extent. Layer filtering preserves colours. Concentric dots distinguish
coincident observations in different bands. Residual maps retain red for
overestimates, blue for underestimates and circle area for absolute residual.
They support boundary overlays and omit section lines.

## Head observations and particle releases

HOB observations are imported with their times, locations, offsets, multilayer
weights and head-change definitions. MF-2005/NWT write native HOB output;
MF6/USG compare the observations with saved heads using HOB spatial and temporal
interpolation. Original and variant scatter plots appear below head plots.

Use **Colour scatter points by model layer** above the observed-versus-simulated
plot. The deepest layer uses dark blue and the shallowest uses light blue.
More than seven layers are grouped in seven consecutive bands of similar size.
The scale always uses the full model. The legend lists the bands present in
the plotted data. Nested symbols represent more than one contributing band
at the same position. Filled points show the original model and open symbols
identify variants. Disable the toggle to restore the usual run colours or
the selected coordinate colours for the original plot.

The setting affects only the scatter plots, including their PNG and PDF exports.
It leaves residual calculations, observation weights and map symbols unchanged.

Residual maps show the observation locations at a selected measurement time and
layer. Red means simulated head is too high; blue means too low. Circle area
represents absolute residual, using a common scale across the selected runs.
Optional observation markers are also available on the original hydraulic
parameter and boundary-condition maps.
Open model includes **Measured heads · import and check data**, next to the
background-figure importer. Download an example CSV, upload your measurements
and press **Load measured data**. The validated rows are saved immediately and
shown in an editable table. The original model starts with its native HOB
observations on every load. If it has no HOB, the table starts empty. Select
**Use saved measurements** to reuse a separate table after reopening. The
original-model scatter and residual maps can preview those measurements against
existing output. The original name file and reference run retain their original
packages. Prepare & run retains the shared editor for
additional measurements and changes; choose **Apply head observations** for table edits.
It also accepts `x,y,z,measured_head,weight,name` and an optional `time` column.
Coordinates are mapped to layer/row/column plus within-cell HOB offsets. Choose
model-map or local coordinates; z is observation/screen elevation in the model
datum. If time is absent, an editable import time initially uses the simulation
end. Statistical weights are retained as metadata for future processing; current
calibration and residual statistics keep their existing equal weighting.
Regenerate existing scripts after changing the table. Original input files and
saved-run observation snapshots remain unchanged. Without usable original heads,
new sites are shown with unavailable simulated values; existing native HOB values
are retained at unchanged locations/times. The full review archive
contains verification details in docs/REVIEW_v0_35_1.md.

The original-engine preservation path retains ancillary package inputs and
existing observations (including HYDMOD, drain-flow observations and MF6 OBS).
This does **not** make every package transferable between engines. Unsupported
physical/observation translations and unsupported grid structures remain explicit.
See [OBSERVATIONS_AND_RELEASES.md](OBSERVATIONS_AND_RELEASES.md) for details.

Effective porosity for MODPATH can remain global (editable default 0.25), or be
specified per layer in Tracking and release settings. If a MODPATH basic file is
explicitly linked to this original grid, its porosity is retained by default,
including variation within layers. Multiple matching datasets require selection.
Specific yield, specific storage and unsaturated water contents are not substituted
for effective porosity. See [EFFECTIVE_POROSITY.md](EFFECTIVE_POROSITY.md).

Tracking and release settings provide a one-particle-in-every-nth-cell default
for every release table; n starts at 1. Each object can override this spacing.
The map accepts polygons and multi-segment lines. Large computed particle totals
are marked red. Wells retain circular subcell placement; areas use rectangles.
Animation histories remain thin grey lines with thicker coloured recent tails.
If native animation sampling fails, labelled interpolation of the original
saved pathlines is available without changing or rerunning the tracking result.

## Particle timing and mixed directions

Forward/backward selections produce separate named results. A notice above Run
MODPATH explains the batch count and any extra animation-sampling passes. After
a mixed batch, choose **Show results** for the direction/release to visualize;
the app no longer silently loads the last-completed result. Each result also
remains in the saved-run overview for loading, renaming or deletion.

Animation time range defaults to **Focus time**, with a 10-year (3650-day)
focus, five seconds of detailed focus playback and five seconds for the remaining
journey. The later samples increase logarithmically in tracking time. Durations
are editable; frames are generated automatically with at most 360 intervals.
Specified horizon and full-journey modes remain available. Display years use
365 days; native model time units and physical stop conditions are unchanged.

The viewer offers 0.1×, 0.25×, 0.5×, 0.75×, 1×, 1.5×, 2× and 5× playback.
Tracking clocks use years at ten years or longer, otherwise days when units are
known. GIF/MP4 retain the chosen playback duration (plus one final endpoint
frame); changing export frame rate changes smoothness, not the journey duration.

Forward and backward runs both start at release with empty trails. Traversed
history builds as a thinner grey line behind the coloured recent tail. Full-path
preview and reverse playback remain optional, with preferences kept per run.
The 3D view also has an optional light-grey grid on the model top, with adjustable
cell-line spacing and automatic thinning on large grids. It is included in HTML,
GIF and MP4 exports and does not appear in the plan view.
A warning and red totals begin at 1,000 particles. This is a conservative trial
size, not a universal capacity limit. Check grid size, travel distance and timeout;
Community Cloud limits are unchanged.

## Scope and review

Existing grid/package conversion restrictions remain explicit. A successful flow
run must also have suitable heads and budgets before MODPATH can use it. Solver
algorithms and stopping criteria differ between engines; review convergence,
water-balance closure and cell-state diagnostics alongside head differences.

The separate review ZIP includes the complete tests, source diff and validation
report. This transfer has been verified locally on Linux; deploying it in your
Community Cloud account is a subsequent step.
