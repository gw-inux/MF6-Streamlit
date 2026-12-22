"""Optional root launcher for the shared MF-CFP repository."""
import runpy
from pathlib import Path

import streamlit as st

entry = Path(__file__).resolve().with_suffix("") / "streamlit_app.py"
if not entry.is_file():
    st.error("Copy the complete CFP_Pumping_lab folder beside CFP_Pumping_lab.py.")
    st.stop()
runpy.run_path(str(entry), run_name="__main__")
