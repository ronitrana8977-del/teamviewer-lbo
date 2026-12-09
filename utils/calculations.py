"""Generic, model-independent calculation helpers.

Phase 1 holds only primitives that later modules will rely on. Financial
logic (IRR, debt sweeps, etc.) lives in `models/`.
"""

from __future__ import annotations

import math


def safe_divide(numerator, denominator, default=float("nan")) -> float:
    """Divide, returning `default` when the denominator is zero or missing."""
    try:
        n, d = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return default
    if d == 0 or math.isnan(d) or math.isnan(n):
        return default
    return n / d


def growth_rate(current, prior) -> float:
    """Period-on-period growth (current / prior - 1)."""
    ratio = safe_divide(current, prior)
    return ratio - 1 if not math.isnan(ratio) else float("nan")
