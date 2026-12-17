"""Streamlit Community Cloud entry point using the adjacent requirements.txt."""
from pathlib import Path
import runpy
import sys

import streamlit as st

folder = Path(__file__).resolve().parent
required = (
    "__init__.py", "app.py", "analytical.py", "config.py", "editor.py", "experiment.py",
    "figures.py", "flow.py", "inputs.py", "results.py", "tracking.py", "THEORY.md",
    "assets/style.css", "editor_assets/map.css", "editor_assets/map.html", "editor_assets/map.js",
    "bin/linux/mf6.gz", "bin/linux/mfnwt.gz", "bin/linux/mp7.gz",
)
missing = [item for item in required if not (folder / item).is_file()]
if folder.name != "MODFLOW_Pumping_lab" or missing:
    st.error("Copy the complete folder named MODFLOW_Pumping_lab, preserving its name and subfolders.")
    if missing:
        st.code("\n".join(missing), language=None)
    st.stop()

# Import helpers through the lab package, even when generic module names
# (config, inputs, figures, etc.) exist in this multi-app repository.
parent = str(folder.parent)
if parent not in sys.path:
    sys.path.insert(0, parent)
runpy.run_module("MODFLOW_Pumping_lab.app", run_name="__main__")
