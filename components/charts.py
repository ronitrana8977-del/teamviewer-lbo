"""Plotly chart helpers sharing one institutional style."""

from __future__ import annotations

import plotly.graph_objects as go

NAVY = "#0B1426"
PANEL = "#131E33"
GRID = "#24314A"
TEXT = "#E6EAF1"
MUTED = "#8A96AB"
ACCENT = "#4F7CC4"
ACCENT_LIGHT = "#8FB0E3"
SERIES = [ACCENT, "#B08A3E"]  # validated for CVD separation on the dark surface


def apply_layout(fig: go.Figure, title: str | None = None, height: int = 360) -> go.Figure:
    """Apply the house chart style: flat, gridlines only on the value axis."""
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=14, color=TEXT)) if title else None,
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(family="Inter, Helvetica Neue, Arial, sans-serif", size=12, color=TEXT),
        margin=dict(l=48, r=24, t=56 if title else 24, b=64),
        colorway=SERIES,
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, traceorder="normal", font=dict(color=MUTED)),
        hoverlabel=dict(bgcolor=NAVY, font_color=TEXT),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED))
    return fig


def placeholder_chart(message: str = "Awaiting verified data", height: int = 300) -> go.Figure:
    """An empty chart frame used until a module has real inputs."""
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(color=MUTED, size=13),
                       xref="paper", yref="paper", x=0.5, y=0.5)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return apply_layout(fig, height=height)
