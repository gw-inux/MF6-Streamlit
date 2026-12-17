# Effective porosity — v0.28.0

MODPATH uses effective porosity to convert groundwater flux into particle velocity.
The preceding app used a single editable value of 0.25 and did not import porosity.

In **5.1 Flow model and tracking settings → Tracking and release settings**:

- With no associated porosity input, the existing global value remains available.
  Turn on **Define effective porosity by layer** to edit one value per layer.
  Initial layer values copy the current global value. Edits survive navigation
  and switching between global and layer modes.
- When a supported original MODPATH input is found, **Use original MODPATH
  porosity** starts on. Its full cell values are preserved, including spatial
  variation within layers. A layer summary shows the range and mean.
- If several distinct porosity files match, select the intended dataset before
  running. To override imported values, turn off the import toggle and choose
  global or layer settings. An unreadable associated file produces an explicit
  error; it is not silently replaced by 0.25.

The settings apply to all release objects and each tracking direction in the
submission. They affect new particle runs, not flow inputs or existing results.
The saved-particle-run panel shows the porosity used by the loaded result.

## Original inputs that can be read

The app examines MODPATH name files beside the selected original name file.
Its DIS reference (legacy MODFLOW) or GRBDIS reference (MODFLOW 6) must identify
that exact original grid. The linked MPBAS file supplies porosity. Files in
saved particle-run subfolders are not inferred to be original inputs.

Supported: structured MODPATH 7 inputs for legacy MODFLOW and MF6, and the
standard MODPATH 6 basic-file layout without quasi-3D confining beds. Constant,
internal and text OPEN/CLOSE arrays are supported, including multiplication
factors, quoted filenames and fixed-format internal controls with a declared
MPBAS unit. For legacy inputs, the active-cell mask must match the original.

External-unit/binary arrays, confining-bed adapters, standalone basic files
without an explicit grid association and porosity in coupled transport-model
packages are not automatically imported. Enter the appropriate global/layer
values for these cases. No porosity is inferred from specific yield, specific
storage or unsaturated water contents: these have different meanings.

Linked files must remain inside the original model folder, without symbolic
links. Individual input files are limited to 64 MiB, and the linked set to
128 MiB. Cached reads are invalidated when an input or linked array changes.

## Validation and saved records

Global and layer values must be finite and greater than zero, up to 1.
Imported cell arrays must match the grid and be positive in active cells;
inactive cells may contain zero. Invalid settings disable Run MODPATH.

`tracking.json` retains the global scalar or layer list, layer statistics and
the original input's filenames/hash where applicable. Non-global values are
also saved in `effective_porosity.npz`; the generated MODPATH basic file holds
the same cell values. Full arrays are not expanded into large JSON lists.
Older particle receipts with a global scalar remain readable.

Verification covers all four flow engines with MODPATH 7, forward/backward
tracking, animation, input immutability and UI persistence. In controlled steady
flow, travel times scale with layer porosity while endpoints remain unchanged.
This verifies the implementation; it does not establish a field model's
appropriate effective-porosity values.

References: [USGS MODPATH 6 guide](https://pubs.usgs.gov/tm/6a41/pdf/TM_6A_41.pdf),
[FloPy MODPATH 7 basic package](https://flopy.readthedocs.io/en/3.10.0/_modules/flopy/modpath/mp7bas.html).
