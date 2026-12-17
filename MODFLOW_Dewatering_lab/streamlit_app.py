"""Community Cloud entry point. Keep requirements.txt beside this script."""

import runpy
import sys
from pathlib import Path

import streamlit as st

folder = Path(__file__).resolve().parent
required = (
    "__init__.py",
    "app.py",
    "model.py",
    "exports.py",
    "figures.py",
    "labels.py",
    "point_editor.py",
    "view3d.py",
    "editor/index.html",
    "bin/linux/mf6.gz",
    "bin/MODFLOW6_LICENSE.txt",
    "requirements.txt",
)
missing = [item for item in required if not (folder / item).is_file()]
if folder.name != "MODFLOW_Dewatering_lab" or missing:
    st.error(
        "Copy the entire MODFLOW_Dewatering_lab folder with its original name and subfolders. "
        "Kopieren Sie den Ordner MODFLOW_Dewatering_lab mit dem ursprünglichen Namen und allen Unterordnern."
    )
    if missing:
        st.code("\n".join(missing), language=None)
    st.stop()

# Make this package available from either entry point without altering the working directory.
repo = str(folder.parent)
if repo not in sys.path:
    sys.path.insert(0, repo)
runpy.run_module("MODFLOW_Dewatering_lab.app", run_name="__main__")
