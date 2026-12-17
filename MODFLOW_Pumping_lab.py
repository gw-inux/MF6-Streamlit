"""Optional root launcher for the shared MODFLOW teaching repository."""
from pathlib import Path
import runpy

import streamlit as st

entry = Path(__file__).resolve().parent / "MODFLOW_Pumping_lab" / "streamlit_app.py"
if not entry.is_file():
    st.error("Missing MODFLOW_Pumping_lab/streamlit_app.py. Copy the full MODFLOW_Pumping_lab folder beside MODFLOW_Pumping_lab.py.")
    st.stop()
runpy.run_path(str(entry), run_name="__main__")
