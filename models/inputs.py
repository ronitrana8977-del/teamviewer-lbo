"""Inputs for the shared model: sourced 2026/reference data and editable assumptions.

Three kinds of input are kept apart and labelled everywhere they are shown:

* SOURCED data (data/m1_sourced_data.csv): official TeamViewer documents with a page
  reference. Interim 2026 figures carry the basis "Company interim (unaudited)" and
  never enter the approved Phase 2 dataset (data/historical_financials.csv), which is
  only read.
* GUIDANCE: figures the company states about the future (also in the sourced file).
* ASSUMPTIONS (data/assumptions/*.csv): hypothetical and editable. Edits are passed
  in as overrides and never written back to the files.

Missing data is never replaced by zero. `Inputs.get` returns NaN for a blank or
unknown value and records the id in `missing`, so every result that depends on it
is NaN and every validation that depends on it fails visibly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from models import historicals as h

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
HISTORICALS_PATH = DATA / "historical_financials.csv"
SOURCED_PATH = DATA / "m1_sourced_data.csv"
ASSUMPTIONS_DIR = DATA / "assumptions"

SCENARIOS = ("Downside", "Base", "Upside")
FINANCING_CASES = ("4.0x", "4.5x", "5.0x")
CASE_COLUMNS = {"4.0x": "lev_4_0x", "4.5x": "lev_4_5x", "5.0x": "lev_5_0x"}
HOLD_YEARS = ("FY2027E", "FY2028E", "FY2029E", "FY2030E", "FY2031E")

NAN = float("nan")


def is_missing(x) -> bool:
    try:
        return x is None or math.isnan(float(x))
    except (TypeError, ValueError):
        return True


def load_sourced(path: Path = SOURCED_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["value_num"] = pd.to_numeric(df["value"].replace("", None), errors="coerce")
    return df


def load_assumptions(directory: Path = ASSUMPTIONS_DIR) -> dict[str, pd.DataFrame]:
    out = {}
    for name in ("operating", "transaction", "financing"):
        df = pd.read_csv(directory / f"{name}.csv", dtype=str, keep_default_na=False)
        out[name] = df
    return out


_INDEX_CACHE: dict = {}


def _index(df: pd.DataFrame, kind: str):
    """Dictionary lookups over a DataFrame, cached per object (the frames are read-only).
    Same results as filtering the frame; first match wins, as with `.iloc[0]`."""
    key = (kind, id(df))
    hit = _INDEX_CACHE.get(key)
    if hit is not None and hit[0] is df:
        return hit[1]
    idx: dict = {}
    if kind == "sourced":
        for i, v in zip(df["id"], df["value_num"]):
            idx.setdefault(i, v)
    elif kind == "hist":
        for m, y, ver, v in zip(df["metric"], df["fiscal_year"], df["version"], df["value"]):
            idx.setdefault((m, y, ver), v)
    else:  # assumption file: (id, year) -> row dict
        cols = list(df.columns)
        years = df["year"] if "year" in df.columns else [""] * len(df)
        for row, y in zip(df.itertuples(index=False), years):
            idx.setdefault((row[cols.index("id")], y), dict(zip(cols, row)))
            idx.setdefault((row[cols.index("id")], None), dict(zip(cols, row)))
    if len(_INDEX_CACHE) > 64:
        _INDEX_CACHE.clear()
    _INDEX_CACHE[key] = (df, idx)
    return idx


@dataclass
class Inputs:
    """Resolved inputs for one operating scenario and one financing case."""

    scenario: str
    financing_case: str
    historicals: pd.DataFrame
    sourced: pd.DataFrame
    assumptions: dict[str, pd.DataFrame]
    overrides: dict = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)

    # --- sourced data ----------------------------------------------------------
    def get(self, key: str) -> float:
        """A sourced value (EUR m unless its unit says otherwise); NaN if blank."""
        if ("sourced", key) in self.overrides:
            val = float(self.overrides[("sourced", key)])
            if math.isnan(val):
                self._miss(f"sourced:{key}")
            return val
        idx = _index(self.sourced, "sourced")
        if key not in idx or pd.isna(idx[key]):
            self._miss(f"sourced:{key}")
            return NAN
        return float(idx[key])

    def source_of(self, key: str) -> str:
        hit = self.sourced[self.sourced["id"] == key]
        if hit.empty:
            return ""
        r = hit.iloc[0]
        return f"{r['source_id']} p.{r['page_reference']}" if r["page_reference"] else r["source_id"]

    def hist(self, metric: str, year: str = "FY2025", scale: float = 1.0) -> float:
        """A value from the approved Phase 2 dataset (read only). `scale` converts EUR k to m."""
        v = _index(self.historicals, "hist").get((metric, year, "as reported"))
        v = None if v is None or pd.isna(v) else float(v)
        if v is None:
            self._miss(f"historical:{metric}:{year}")
            return NAN
        return v * scale

    # --- assumptions -----------------------------------------------------------
    def op(self, key: str, year: str = "") -> float:
        """Operating assumption for the selected scenario."""
        if ("operating", key, year) in self.overrides:
            return float(self.overrides[("operating", key, year)])
        row = _index(self.assumptions["operating"], "operating").get((key, year))
        return self._num(row, self.scenario.lower(), f"operating:{key}:{year}")

    def tx(self, key: str) -> float:
        if ("transaction", key) in self.overrides:
            return float(self.overrides[("transaction", key)])
        row = _index(self.assumptions["transaction"], "transaction").get((key, None))
        return self._num(row, "value", f"transaction:{key}")

    def fin(self, key: str) -> float:
        if ("financing", key, self.financing_case) in self.overrides:
            return float(self.overrides[("financing", key, self.financing_case)])
        row = _index(self.assumptions["financing"], "financing").get((key, None))
        return self._num(row, CASE_COLUMNS[self.financing_case], f"financing:{key}")

    # --- helpers ---------------------------------------------------------------
    def _num(self, row, column: str, name: str) -> float:
        if row is None:
            self._miss(name)
            return NAN
        raw = row[column]
        try:
            v = float(raw)
        except (TypeError, ValueError):
            self._miss(name)
            return NAN
        if math.isnan(v):
            self._miss(name)
        return v

    def _miss(self, name: str) -> None:
        if name not in self.missing:
            self.missing.append(name)


def make_inputs(scenario: str = "Base", financing_case: str = "4.0x", overrides: dict | None = None,
                historicals: pd.DataFrame | None = None, sourced: pd.DataFrame | None = None,
                assumptions: dict | None = None) -> Inputs:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario {scenario!r}")
    if financing_case not in FINANCING_CASES:
        raise ValueError(f"Unknown financing case {financing_case!r}")
    return Inputs(
        scenario=scenario,
        financing_case=financing_case,
        historicals=historicals if historicals is not None else h.load(HISTORICALS_PATH),
        sourced=sourced if sourced is not None else load_sourced(),
        assumptions=assumptions if assumptions is not None else load_assumptions(),
        overrides=dict(overrides or {}),
    )
