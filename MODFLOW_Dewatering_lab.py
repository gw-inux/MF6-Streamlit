"""Optional root launcher for the shared MODFLOW teaching repository."""

import runpy
from pathlib import Path

import streamlit as st

entry = Path(__file__).resolve().parent / "MODFLOW_Dewatering_lab" / "streamlit_app.py"
if not entry.is_file():
    st.error(
        "Copy the complete MODFLOW_Dewatering_lab folder beside MODFLOW_Dewatering_lab.py. "
        "Kopieren Sie den vollständigen Ordner MODFLOW_Dewatering_lab neben MODFLOW_Dewatering_lab.py."
    )
    st.stop()
runpy.run_path(str(entry), run_name="__main__")
