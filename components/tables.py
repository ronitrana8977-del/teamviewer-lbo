"""Financial table and KPI card rendering."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

# Data-type tags shown next to every figure, so reported, calculated and
# assumed numbers are never confused.
DATA_TAGS = {
    "reported": ("Reported", "tag-reported"),
    "calculated": ("Calculated", "tag-calculated"),
    "assumption": ("Assumption", "tag-assumption"),
    "pending": ("Pending", "tag-pending"),
}


def tag(kind: str) -> str:
    label, css = DATA_TAGS[kind]
    return f'<span class="tag {css}">{label}</span>'


def kpi_card(label: str, value: str, kind: str = "pending", note: str = "") -> None:
    """Render one KPI card. `kind` is one of DATA_TAGS."""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-foot">{tag(kind)}<span class="kpi-note">{html.escape(note)}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def data_legend() -> None:
    """Explain the colour tags used across the platform."""
    st.markdown(
        '<div class="legend">'
        + "".join(tag(k) for k in ("reported", "calculated", "assumption"))
        + "</div>",
        unsafe_allow_html=True,
    )


def financial_table(df: pd.DataFrame, height: int | None = None) -> None:
    """Show a dataframe in the platform's table style."""
    kwargs = {"hide_index": True, "width": "stretch"}
    if height:
        kwargs["height"] = height
    st.dataframe(df, **kwargs)
