# MODFLOW Processing Lab — Community Cloud, v0.35.1

Developed by **Dr. Thomas Reimann · GeoCentric-Env**.

This version separates external measurements from the original HOB package.
Open a saved table explicitly after reloading. A ZIP containing several name
files uses separate model folders for new outputs. The cross-section picker
applies clicks immediately and supports a second position. Include
`compare/section_export.py`,
`compare/model_paths.py`, `review/observation_symbols.py` and `compare/section_point_component/index.html`
when updating the repository.
The six sections include four flow engines, solver comparisons, MODPATH, polygon/shapefile
releases, background figures, and HTML/GIF/MP4 animation. The desktop entry
`app.py` remains available; hosting limits are enabled only by `streamlit_app.py`.

Section 5 uses SciPy and PyYAML from the updated requirements file. Include
these dependencies if the repository has a separate root requirements file.
No PEST installation is needed. The cloud app allows up to 100 evaluations per
automatic search. Each evaluation has the existing native timeout. Accepting a
candidate adds one verification run. Download the YAML and ZIP before closing
the session. Retain the selected baseline flow-run folder too. In an existing
session, select that same run before **Resume from a YAML journal**. YAML alone
does not restore a baseline into a fresh cloud session; use the downloaded
baseline with the CLI replay scripts. See [Calibration](CALIBRATION.md).

## Add to the existing MODFLOW labs repository

Copy the root launcher `MODFLOW_Processing_Lab.py` and the complete
`MODFLOW_Processing_Lab/` folder beside the other lab folders. Reuse the repository's
shared **Linux x86-64** binaries:

| Repository path | Program |
|---|---|
| `bin/mf2005` | MODFLOW-2005 |
| `bin/mfnwt` | MODFLOW-NWT |
| `bin/mfusg` | MODFLOW-USG |
| `bin/mf6` | MODFLOW 6 |
| `bin/mp7` | MODPATH 7 |

Binaries are deliberately not duplicated in this ZIP. Existing binaries are not
replaced. The app restores the owner execute bit if needed and rejects Windows
executables and Git LFS pointer files. `mpath7` and the existing NWT aliases are
also recognised. Missing programs are shown in Open model; model inspection and
script preparation remain possible without those executables.

If a Linux binary is missing, a maintainer can run:

```bash
python -m pip install -r MODFLOW_Processing_Lab/requirements.txt
python MODFLOW_Processing_Lab/install_cloud_engines.py
```

This explicitly downloads **missing** Linux files from the same official
MODFLOW-ORG executable distribution used for verification (release 30.0).
It also works as a Linux download utility when run on Windows. The public app
does not download executables or accept executable uploads.

## Community Cloud settings

- **Main file:** `MODFLOW_Processing_Lab/streamlit_app.py` (recommended).
- **Python:** 3.12.
- Dependencies: the supplied `MODFLOW_Processing_Lab/requirements.txt`.
- No secrets or new root `.streamlit/config.toml` are required.
- No additional apt packages are required for the verified release-30.0 binaries;
  GIF/MP4 use the FFmpeg supplied by `imageio-ffmpeg`.

The recommended nested entry lets Streamlit use the requirements file beside
this app without replacing dependencies or configuration for the other labs.
The root launcher is also supported. If selecting it as the deployment main
file, **merge** this line into your existing root `requirements.txt`:

```text
-r MODFLOW_Processing_Lab/requirements.txt
```

Do not replace an existing repository requirements/configuration file blindly.
If another lab pins incompatible versions, deploy this app through its nested
entry instead. Locally on Linux, test with:

```bash
python -m streamlit run MODFLOW_Processing_Lab/streamlit_app.py
```

For the unrestricted local workflow, use `python -m streamlit run app.py` from
inside the app folder, in a separate Streamlit process.

## Cloud operating limits

| Check | Ceiling |
|---|---:|
| Model cells | 1,000,000 |
| Stress periods | 366 |
| Total scheduled time steps, summed over all periods | 3,660 |
| Cells × total time steps | 5,000,000 |
| Model/script ZIP upload | 100 MiB compressed |
| Model ZIP contents | 250 MiB extracted; 10,000 entries |
| Session project files | 1 GiB, with free-space checks before new work |
| Loading/build worker or individual native invocation | 300 seconds |
| Monitored worker/native process tree resident memory | 640 MiB |
| Hard child-process address-space limit | 1.5 GiB |
| Hard individual child output-file limit | 512 MiB |
| Monitored job directory | 512 MiB |
| Individual listing/iteration diagnostic file | 32 MiB |
| Individual native particle-output file | 64 MiB |
| Prepared project download | 200 MiB; folders can be downloaded separately |
| GIF/MP4 export | 4 megapixels per frame; five minutes of rendering |

The independent maxima cannot safely be combined: one million cells and 3,660
saved steps would produce 3.66 billion head values before any budgets. Examples
within the combined ceiling include 1,000 cells × 3,660 steps, 10,000 × 365, or
1,000,000 × 5. **These are admission ceilings, not a guarantee of available
memory or convergence.** Community Cloud resources vary. Memory/disk monitoring
is periodic, so transient overshoot is possible. Separate Linux child limits bound
address space and individual file size even between monitor checks. Use the desktop edition for
large or long-running models.

Limits reject the operation with an explanation; the code never silently
coarsens a grid, shortens a stress period, reduces time steps, or changes solver
closure tolerances. Native timeouts apply separately to each run. Reported wall runtimes include the
small launcher overhead and shared-server scheduling; use local runs for precise
short-model performance comparisons. Batch jobs are
sequential, and different visitors cannot execute heavy jobs simultaneously.
An optional MODPATH sampling pass has its own allowance and retains the existing
physical tracking direction and stop conditions.

Legacy cloud imports require a structured DIS grid. MF6 dimensions are checked
from DIS/DISV/DISU headers; this does not add grid adapters absent from the local
app. MF6 adaptive time stepping is excluded because its number of steps cannot
be bounded in advance by the requested fixed-step limits.

## Files and saved settings

Each visitor gets a separate temporary project. Upload a ZIP of the original
model's folder contents, select the intended name file and press **Load model
and outputs**. Relative external input paths must stay inside the upload. With
several name files, only the explicitly selected model is processed.

The private project belongs to the current Streamlit session. Navigating away
from Open model and returning keeps the selected name file. The temporary
project survives cache cleanup when a disconnected client resumes that same
session. A new session, a server restart, an app update or a deliberate project
reset can end temporary storage.
**Download work before leaving.** Open model → Session files and downloads creates
an on-demand project ZIP. Use a project-folder selection when the full download
is too large. It preserves files for local use, not the cloud interface state.
Internal run receipts can contain session paths; this is not an automatic
project-restore format. Model outputs can be reopened through their name files,
and the app's portable engine script archives remain self-contained.

Saved solver settings can be imported for the same source fingerprint. Preserve
the original relative file layout when moving a model between local and cloud
use. Uploaded Python code and prepared input snapshots are **not executed** on
the public server: load the settings and generate a trusted script from the
currently loaded model. Scripts created within this session retain their normal
load, rename, save, run and download controls. Numerical settings remain editable;
server executable paths and solver output filenames are managed by the app.

Background JPG/PNG/PDF imports, map toggles, colour transparency, one-particle-per-
cell releases, full paths and time-based coloured trails remain available, with the observation/release updates described in
[OBSERVATIONS_AND_RELEASES.md](OBSERVATIONS_AND_RELEASES.md). The application footer names Dr. Thomas Reimann and GeoCentric-Env.

## Review and limitations

See the separate review ZIP for tests, the source diff and `docs/REVIEW_v0_30_1.md`.
This package is prepared for review; it has not been published to your account.

An additional MF6/MODPATH test exposed `Invalid grid spacing structure` for the
existing nonuniform, inactive-corner review fixture with the available MP7 binary.
The same case fails without cloud mode. This pre-existing binary/model
compatibility issue has not been hidden by changing its geometry or flow data.
The established transient example passes flow and particle checks with all four
engines. Use a checked MF-2005/NWT/USG flow run when the selected MF6 grid is rejected
by that MODPATH binary, and inspect its run log.

Platform references checked on 10 December 2026:

- [Streamlit file organisation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)
- [Streamlit dependency discovery](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Streamlit resource limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
- [Official MODFLOW executables](https://github.com/MODFLOW-ORG/executables)
