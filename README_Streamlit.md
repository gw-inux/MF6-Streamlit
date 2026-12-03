# MT3D 2D/3D — Streamlit Community Cloud v0.6.5

Replace your entire existing `MODFLOW_MT3D_2D_lab/` folder with the folder from this package, including its `transport_lab/` subfolder. Also copy the included root launcher `MODFLOW_MT3D_2D_lab.py`. Commit these files together, then choose **Manage app → ⋮ → Reboot app** once in Community Cloud and reload the browser page. This clears callbacks still registered from the previous release. Updating only `app.py` leaves incompatible older helpers on the server.

Keep your current main file path: both `MODFLOW_MT3D_2D_lab.py` and `MODFLOW_MT3D_2D_lab/streamlit_app.py` are supported and tested. For a first deployment, place the folder at the same repository level as the existing 1D app and shared `bin/`, choose the folder entry point and Python 3.12. The folder entry point uses its adjacent `requirements.txt`. The root launcher uses the repository-root dependency file; it must include the same dependencies. This correction does not change the requirements or shared executables.

Version 0.6.5 adds seven reversible teaching presets and method-specific expert controls immediately above MODPATH in the right transport column. Include the new transport_lab/scenarios.py and transport_lab/scenario_controls.py files. The preceding navigation, collapsed-input, 100-frame animation and footer refinements are retained. All earlier animation, iframe, callback and import corrections remain. Dependencies, entry-point names and shared native executables are unchanged. Upload the complete app folder and root launcher; keep your existing main-file path and shared `bin/`. Reboot the Cloud app and reload the browser once after replacing files.

The callback safeguards introduced in v0.5.2 remain in place. A queued event for a deleted result widget is ignored without changing the stored model or display settings.

The v0.5.1 startup correction is retained. The launcher derives a private package name from the current Python source files and their location. Ordinary reruns reuse the same modules; a code update imports the current revision without removing modules still used by saved results or other sessions. An incomplete upload involving older display helpers produces a clear replacement instruction before the application imports fail.

The package contains the same interface, all ten languages, fonts, equations, model and plotting code as the full review version, including the grid, relative-coordinate, width and run-label controls. It omits tests, reports and executables. Shared Linux x86-64 executables must be available:

| Program | Standard repository path | Also accepted names |
|---|---|---|
| MODFLOW-2005 | `bin/mf2005` | `mf2005_MT3D`, `MODFLOW-2005_64`, `MODFLOW2005`, `MODFLOW-2005` |
| MT3DMS | `bin/mt3dms` | `mt3dms5b`, `MT3DMS_64`, `MT3DMS5`, `MT3DMS` |
| MODPATH 7 | `bin/mp7` | `mpath7`, `MODPATH7`, `modpath7` |

`bin/linux/`, `common/` and `common/bin/` in the app folder or its parent are also searched. `TRANSPORT_LAB_BIN` can specify another folder; individual overrides are `TRANSPORT_LAB_MF2005`, `TRANSPORT_LAB_MT3DMS` and `TRANSPORT_LAB_MP7`. Linux execute permission is restored where permitted. Windows `.exe` binaries cannot run on Community Cloud. If your shared folder only has the two 1D solvers, add MODPATH 7 or disable **MODPATH particle comparison**.

Local check from the repository root:

```bash
python -m pip install -r MODFLOW_MT3D_2D_lab/requirements.txt
streamlit run MODFLOW_MT3D_2D_lab/streamlit_app.py
```

The Cloud layout was tested locally with shared native executables and the Streamlit test runner. It has not been deployed to your account. Cloud runtime and memory limits still depend on the host and chosen expert settings.

[Streamlit file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization) · [Dependency lookup](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) · [Reboot instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app)
