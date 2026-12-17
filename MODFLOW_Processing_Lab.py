# Table of contents: 1. Locate the app folder; 2. Run its cloud entry point.
"""Root launcher for the shared MODFLOW labs repository."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parent / 'MODFLOW_Processing_Lab' / 'streamlit_app.py'), run_name='__main__')
