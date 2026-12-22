"""Plot displays and lazy publication downloads, following the Processing Lab."""

import streamlit as st

from cfp_pumping.content import image_bytes


def _download(fig, t, fmt, dpi):
    # The download callback runs outside the Streamlit session thread.
    # Close over resolved inputs only. No widget or session state access.
    return lambda: image_bytes(fig() if callable(fig) else fig, t, fmt, dpi)


def display(preview, *, caption=None, limit=None):
    """Use the same page width for illustrations and numerical results."""
    pct = st.session_state.get("_views", {}).get("width_percent", 100)
    box = (
        st.container()
        if pct == 100
        else st.columns([(100 - pct) / 2, pct, (100 - pct) / 2])[1]
    )
    with box, st.container(horizontal_alignment="center"):
        if caption:
            with st.container(width=limit or "stretch", gap="small"):
                st.image(preview, width="stretch")
                st.caption(caption)
        else:
            st.image(preview, width=limit or "stretch")


def chart(fig, t, key):
    """Only computed result plots offer publication downloads."""
    display(image_bytes(fig, t))
    with st.container(
        horizontal=True,
        horizontal_alignment="center",
        gap="small",
        key="downloads_" + key,
    ):
        for fmt, dpi in (("png", 300), ("png", 600), ("pdf", 300)):
            suffix = f"_{dpi}dpi" if fmt == "png" else ""
            label = f"PNG / {dpi} dpi" if fmt == "png" else "PDF"
            st.download_button(
                label,
                _download(fig, t, fmt, dpi),
                file_name=f"CFP_{key}{suffix}.{fmt}",
                mime="image/png" if fmt == "png" else "application/pdf",
                key=fmt + suffix + "_" + key,
                on_click="ignore",
                width=156,
            )
