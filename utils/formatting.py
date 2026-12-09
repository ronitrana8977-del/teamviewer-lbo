"""Number formatting helpers.

Every display function returns an em dash for missing values, so a blank
(unverified) figure is never shown as zero.
"""

from __future__ import annotations

import math

MISSING = "—"


def _is_missing(value) -> bool:
    if value is None:
        return True
    try:
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return True


def fmt_currency(value, unit: str = "€m", decimals: int = 1) -> str:
    """Format a monetary amount, with negatives in brackets (banking convention)."""
    if _is_missing(value):
        return MISSING
    v = float(value)
    body = f"{abs(v):,.{decimals}f}"
    return f"({body}){unit and ' ' + unit}" if v < 0 else f"{body}{unit and ' ' + unit}"


def fmt_number(value, decimals: int = 1) -> str:
    if _is_missing(value):
        return MISSING
    v = float(value)
    body = f"{abs(v):,.{decimals}f}"
    return f"({body})" if v < 0 else body


def fmt_pct(value, decimals: int = 1) -> str:
    """Format a ratio (0.25 -> '25.0%')."""
    if _is_missing(value):
        return MISSING
    return f"{float(value) * 100:.{decimals}f}%"


def fmt_multiple(value, decimals: int = 1) -> str:
    """Format a multiple (8.5 -> '8.5x')."""
    if _is_missing(value):
        return MISSING
    return f"{float(value):.{decimals}f}x"
