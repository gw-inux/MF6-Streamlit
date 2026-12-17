Use this lab to inspect a MODFLOW model, compare flow runs, calibrate parameters and explore
particle paths with MODPATH. Original inputs remain unchanged.

1. **Open model** lets you upload a ZIP, choose its name file and load it. An optional
   JPG, PNG or PDF background can be fitted to the model extent. Uploaded head
   measurements stay separate. Choose **Use saved measurements** to reuse them
   after a reload within the session. Multi-model projects keep separate outputs.
2. **Original model** shows parameters, boundaries, solver settings, saved
   heads and budgets. Click the map to move a section and read the coordinates
   and cell below. Add point B for a second location in the same figure.
   A vertical line marks each crossing with a perpendicular section.
   Colour observations by layer or map coordinate in up to ten blue bands.
   Choose **Colour scatter points by model layer** for up to seven shades
   from light blue near the top to dark blue in the deepest layer.
   Residual maps retain their own signed colours and omit section lines.
   An isolated reference rerun can add binary outputs.
3. **Prepare & run** generates scripts for MF-2005, NWT, USG and MF6. Adjust
   settings in the engine tabs. Rename and manage scripts and runs there.
   Batch runs execute sequentially on this shared service.
4. **Compare** shows successful runs at matching output times, with
   all-layer statistics, common colour scales and convergence diagnostics.
5. **Sensitivity & calibration** uses fixed head observations, native PVAL or
   groups of input values. Test local sensitivities, record one change at a time
   or run a bounded automatic search. Download the journal and latest model
   before leaving the session.
6. **Particle tracking** lets you choose a usable flow run, define releases, run MODPATH,
   and explore static paths or animations. Select a saved particle run in section
   6.4 to display its pathlines. HTML, GIF and MP4 exports remain
   available within the cloud rendering limits.

The cloud ceilings are 1,000,000 cells, 366 stress periods, 3,660 total time
steps, and **5,000,000 cells × total time steps**. Loading/build workers and native runs have a
five-minute allowance. Grid/time limits are checked before loading; a model is
rejected rather than shortened. A model below the ceilings can still exceed
the memory or output allowance. Use the desktop version for larger studies.

Files belong to this temporary browser session. **Download the project or
individual results before leaving.** The project download is in Open model;
portable script downloads are in the engine tabs. Imported settings can be
used to regenerate a script from the loaded original model. Project ZIPs keep
files for local use; they do not restore the cloud interface state.
