"""MODFLOW Pumping Lab. Use either Streamlit launcher to run this package."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

import streamlit as st

st.set_page_config(page_title="MODFLOW Pumping Lab", layout="wide")
from . import figures as fig
from .config import ENGINES, VERSION, conductivity
from .experiment import simulate
from .inputs import inputs
from .results import display


@st.cache_data(show_spinner=False, max_entries=12)
def preview_png(c, grid):
    return fig.render(fig.preview(c, conductivity(c), grid))


def main():
    s = st.session_state
    s.setdefault("history", {})
    s.setdefault("serial", 1)
    with st.container(key="display_tools"):
        a, b = st.columns([2, 1], vertical_alignment="center")
        a.title("MODFLOW Pumping Lab")
        widths = {
            "Compact": "750px",
            "Narrow": "925px",
            "Standard": "1100px",
            "Wide": "1400px",
            "Full": "100%",
        }
        width = b.select_slider("Page width", options=list(widths), value="Standard")
    css = (ROOT / "assets/style.css").read_text(encoding="utf-8")
    st.markdown(
        "<style>" + css + ".stApp{--lab-max-width:" + widths[width] + ";}</style>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "Where does the water pumped by a well come from, and how long does it take to arrive? Compare one well with the analytical solution, then explore interacting wells, variable conductivity or river exchange."
    )
    with st.expander("**Concept, equations & references**"):
        st.markdown((ROOT / "THEORY.md").read_text(encoding="utf-8").replace("\n## ", "\n#### "))
    c = inputs()
    if c is not None:
        with st.container(key="model_preview_frame"):
            st.image(preview_png(c, s.get("preview_grid", False)), width="stretch")
            st.caption(
                f"{ENGINES[c.engine]}  ·  base {c.bottom:g} m  ·  top {c.top:g} m  ·  specified-head spacing {c.span:,.2f} m"
            )
        with st.container(key="run_label_panel"):
            label = st.text_input(
                "Scenario name (optional)", key="run_label", max_chars=55, placeholder=c.description
            )
        if label.strip():
            st.markdown(
                "<style>.st-key-run_label_panel{--label-background:#EEF9F0;--label-border:#79B88C;}</style>",
                unsafe_allow_html=True,
            )
        full = len(s.history) >= 8
        if full:
            st.info(
                "Eight runs are stored. Remove a run under Data & export before adding another."
            )
        with st.columns([1, 1.9, 1])[1], st.container(key="main_run"):
            start = st.button(
                "Run MODFLOW & MODPATH" if c.wells else "Run MODFLOW",
                key="run_model",
                type="primary",
                width="stretch",
                disabled=full,
            )
        if start:
            progress = st.progress(
                0.12, text=f"Solving steady groundwater flow with {ENGINES[c.engine]}…"
            )
            try:
                run = simulate(
                    c,
                    lambda: progress.progress(
                        0.68, text="Tracing particles backward with MODPATH 7…"
                    ),
                )
                i = s.serial
                s.history[i] = (
                    f"{i:02d} · " + (label.strip() or c.description) + " · " + c.engine.upper(),
                    run,
                )
                s.serial += 1
                s.section = "plume"
                s.selected_run = i
                s.cmp_pick = i
                progress.progress(
                    1.0,
                    text="Flow, tracking and budget checks completed."
                    if c.wells
                    else "Flow and budget checks completed. Pumping is off.",
                )
            except Exception as exc:
                progress.empty()
                st.error("This run did not complete. Earlier results have been retained.")
                st.code(str(exc), language=None)
    display(c)
    with st.container(key="lab_footer"):
        st.divider()
        st.caption(
            f"MODFLOW Pumping Lab  ·  v{VERSION}  ·  Educational model  ·  FloPy, MODFLOW-NWT, MODFLOW 6 and MODPATH 7"
        )


if __name__ == "__main__":
    main()
