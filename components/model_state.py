"""Session state for the shared model: the selected case, assumption edits, cached runs.

All three Milestone 1 pages (and the Deal Dashboard) call `current_result()`, so they
always show the same model run. Assumption edits are kept in the session as an
overrides dict; the CSV defaults and the historical dataset are never changed.
"""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from models import engine
from models.inputs import FINANCING_CASES, SCENARIOS, load_assumptions

SCENARIO_KEY = "m1_scenario"
CASE_KEY = "m1_financing_case"
OVERRIDES_KEY = "m1_overrides"


def _init() -> None:
    st.session_state.setdefault(SCENARIO_KEY, "Base")
    st.session_state.setdefault(CASE_KEY, "4.0x")
    st.session_state.setdefault(OVERRIDES_KEY, {})


def overrides() -> dict:
    _init()
    return st.session_state[OVERRIDES_KEY]


@st.cache_data(show_spinner=False, max_entries=64)
def _run_cached(scenario: str, case: str, override_items: tuple) -> engine.ModelResult:
    return engine.run(scenario, case, dict(override_items))


def result_for(scenario: str, case: str) -> engine.ModelResult:
    return _run_cached(scenario, case, tuple(sorted(overrides().items(), key=str)))


@st.cache_data(show_spinner=False, max_entries=32)
def _sens_cached(scenario: str, case: str, override_items: tuple):
    return engine.fcfe_sensitivity(scenario, case, dict(override_items))


def fcfe_sensitivity_for(scenario: str, case: str):
    return _sens_cached(scenario, case, tuple(sorted(overrides().items(), key=str)))


def current_result() -> engine.ModelResult:
    _init()
    return result_for(st.session_state[SCENARIO_KEY], st.session_state[CASE_KEY])


def _sync(key: str) -> None:
    value = st.session_state.get("w_" + key)
    if value is not None:
        st.session_state[key] = value


def case_selector() -> None:
    """Scenario and financing-case selectors, shared by every model page."""
    _init()
    left, right, info = st.columns([1.2, 1.2, 2])
    # Widget state is cleared by Streamlit when a page stops rendering a widget, so the
    # selection lives in its own (non-widget) key and is copied into the widget each run.
    st.session_state["w_" + SCENARIO_KEY] = st.session_state[SCENARIO_KEY]
    st.session_state["w_" + CASE_KEY] = st.session_state[CASE_KEY]
    with left:
        st.segmented_control("Operating scenario", SCENARIOS, key="w_" + SCENARIO_KEY, required=True,
                             on_change=_sync, args=(SCENARIO_KEY,))
    with right:
        st.segmented_control("Financing case (opening leverage)", FINANCING_CASES, key="w_" + CASE_KEY,
                             required=True, on_change=_sync, args=(CASE_KEY,))
    with info:
        n = len(overrides())
        st.caption(f"The selection applies to every page. {n} assumption edit{'s' if n != 1 else ''} active in this session."
                   if n else "The selection applies to every page. All assumptions are at their defaults.")


# --- assumption editors ------------------------------------------------------------

def _editor_frame(name: str, scenario: str, case: str) -> pd.DataFrame:
    df = load_assumptions()[name].copy()
    ov = overrides()
    if name == "operating":
        col = scenario.lower()
        out = df[["id", "year", "label", "unit", "type", col, "calibration"]].rename(columns={col: "default"})
        keys = [("operating", r.id, r.year) for r in out.itertuples()]
    elif name == "transaction":
        out = df[["id", "label", "unit", "type", "value", "calibration"]].rename(columns={"value": "default"})
        out.insert(1, "year", "")
        keys = [("transaction", r.id) for r in out.itertuples()]
    else:
        col = {"4.0x": "lev_4_0x", "4.5x": "lev_4_5x", "5.0x": "lev_5_0x"}[case]
        out = df[["id", "label", "unit", "type", col, "calibration"]].rename(columns={col: "default"})
        out.insert(1, "year", "")
        keys = [("financing", r.id, case) for r in out.itertuples()]
    out["default"] = pd.to_numeric(out["default"], errors="coerce")
    out["value"] = [ov.get(k, d) for k, d in zip(keys, out["default"])]
    out["_key"] = keys
    return out


def assumption_editor(name: str, title: str) -> None:
    """Editable table for one assumption file, for the current scenario or case."""
    _init()
    scenario, case = st.session_state[SCENARIO_KEY], st.session_state[CASE_KEY]
    frame = _editor_frame(name, scenario, case)
    editable = frame[frame["default"].notna()].reset_index(drop=True)
    scope = {"operating": f"the {scenario} scenario", "financing": f"the {case} financing case", "transaction": "every scenario and case"}[name]
    st.markdown(f"**{title}** · applies to {scope}. Edit the *Value* column; defaults and sources stay visible.")
    shown = editable[["label", "year", "unit", "type", "default", "value", "calibration"]].rename(columns={
        "label": "Assumption", "year": "Period", "unit": "Unit", "type": "Type", "default": "Default",
        "value": "Value", "calibration": "Source or calibration"})
    edited = st.data_editor(
        shown, key=f"editor_{name}_{scenario}_{case}", hide_index=True, width="stretch",
        disabled=[c for c in shown.columns if c != "Value"],
        column_config={"Value": st.column_config.NumberColumn(format="%.4f"),
                       "Default": st.column_config.NumberColumn(format="%.4f")},
        height=38 + 35 * len(shown),
    )
    ov = overrides()
    changed = False
    for key, default, new in zip(editable["_key"], editable["default"], edited["Value"]):
        if pd.isna(new) or abs(float(new) - float(default)) < 1e-12:
            if key in ov:
                ov.pop(key)
                changed = True
        elif ov.get(key) != float(new):
            ov[key] = float(new)
            changed = True
    if changed:
        st.rerun()


def overrides_toolbar() -> None:
    """Reset, download and upload of assumption edits."""
    ov = overrides()
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        if st.button("Reset all assumptions to defaults", disabled=not ov):
            st.session_state[OVERRIDES_KEY] = {}
            for k in list(st.session_state.keys()):
                if str(k).startswith("editor_"):
                    del st.session_state[k]
            st.rerun()
    with c2:
        rows = [{"file": k[0], "id": k[1], "scope": k[2] if len(k) > 2 else "", "value": val} for k, val in ov.items()]
        buf = io.StringIO()
        pd.DataFrame(rows, columns=["file", "id", "scope", "value"]).to_csv(buf, index=False)
        st.download_button("Download assumption edits (CSV)", buf.getvalue(), "assumption_edits.csv", "text/csv")
    with c3:
        up = st.file_uploader("Upload assumption edits (CSV)", type="csv", label_visibility="collapsed")
        if up is not None and st.session_state.get("m1_last_upload") != up.file_id:
            st.session_state["m1_last_upload"] = up.file_id
            df = pd.read_csv(up, dtype=str, keep_default_na=False)
            new = {}
            for r in df.itertuples():
                key = (r.file, r.id, r.scope) if r.file in ("operating", "financing") else (r.file, r.id)
                new[key] = float(r.value)
            st.session_state[OVERRIDES_KEY] = new
            st.rerun()


# --- shared helpers for the returns pages ------------------------------------------

def set_override(key: tuple, value, default=None) -> None:
    """Set (or clear, when equal to the default) one assumption edit and rerun."""
    ov = overrides()
    if default is not None and abs(float(value) - float(default)) < 1e-12:
        changed = ov.pop(key, None) is not None
    else:
        changed = ov.get(key) != float(value)
        ov[key] = float(value)
    if changed:
        st.rerun()


def assumption_default(file: str, key: str, case: str | None = None) -> float:
    df = load_assumptions()[file]
    row = df[df["id"] == key].iloc[0]
    col = {"4.0x": "lev_4_0x", "4.5x": "lev_4_5x", "5.0x": "lev_5_0x"}[case] if file == "financing" else "value"
    return float(row[col])


@st.cache_data(show_spinner="Re-running the model for every cell…", max_entries=48)
def _grid_cached(kind: str, scenario: str, case: str, override_items: tuple, steps: tuple):
    from models import sensitivity as S
    ov = dict(override_items)
    if kind == "entry_exit":
        base = engine.run(scenario, case, ov)
        e0, x0 = base.transaction.values["ev_adj"], base.returns.values["exit_multiple"]
        return S.entry_vs_exit(scenario, case, ov, S.centred(e0, steps[0]), S.centred(x0, steps[1]))
    if kind == "growth_exit":
        x0 = engine.run(scenario, case, ov).returns.values["exit_multiple"]
        s0 = ov.get(("operating", "growth_shift", ""), 0.0)
        return S.growth_vs_exit(scenario, case, ov, S.centred(s0, steps[0]), S.centred(x0, steps[1]))
    if kind == "leverage_exit":
        base = engine.run(scenario, case, ov)
        l0, x0 = base.transaction.values["target_leverage"], base.returns.values["exit_multiple"]
        return S.leverage_vs_exit(scenario, case, ov, S.centred(l0, steps[0]), S.centred(x0, steps[1]))
    if kind == "scenario_case":
        return S.scenario_vs_case(ov)
    if kind == "scenario_exit":
        x0 = engine.run("Base", case, ov).returns.values["exit_multiple"]
        return S.scenario_vs_exit(case, ov, S.centred(x0, steps[1]))
    raise ValueError(kind)


def grid(kind: str, steps: tuple = (0.25, 0.5)):
    _init()
    return _grid_cached(kind, st.session_state[SCENARIO_KEY], st.session_state[CASE_KEY],
                        tuple(sorted(overrides().items(), key=str)), tuple(steps))


def all_results() -> dict:
    """All nine scenario x financing case runs with the current edits."""
    from models.inputs import FINANCING_CASES as C, SCENARIOS as S
    return {(s, c): result_for(s, c) for s in S for c in C}
