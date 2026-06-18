import numpy as np
import pytest

from forecasting.data import load_history
from forecasting.scenarios import (
    ExpansionPlan,
    SCENARIOS,
    Scenario,
    derive_drivers,
    project,
    project_all,
    safety_threshold,
    summarize,
    _future_month_labels,
)


@pytest.fixture(scope="module")
def history():
    return load_history()


def test_future_month_labels_roll_over_year():
    assert _future_month_labels("2025-11", 3) == ["2025-12", "2026-01", "2026-02"]


def test_derive_drivers_are_sane(history):
    d = derive_drivers(history)
    assert d.aov > 0
    assert 0.2 < d.cogs_pct < 0.6
    assert 0 < d.marketing_pct < 0.4
    assert d.payroll > 0


def test_project_shape_and_columns(history):
    df = project(history, SCENARIOS[0], horizon=12)
    assert len(df) == 12
    for col in ["revenue", "cash_balance", "net_cash_flow", "operating_cash_flow"]:
        assert col in df.columns


def test_cash_balance_is_running_sum(history):
    df = project(history, SCENARIOS[0], horizon=12)
    start = history.ending_cash
    expected = start + df["net_cash_flow"].cumsum()
    assert np.allclose(df["cash_balance"].to_numpy(), expected.to_numpy(), atol=0.01)


def test_optimistic_beats_pessimistic_on_revenue(history):
    opt = project(history, _by_name("optimistic"), horizon=12)["revenue"].sum()
    pess = project(history, _by_name("pessimistic"), horizon=12)["revenue"].sum()
    base = project(history, _by_name("base"), horizon=12)["revenue"].sum()
    assert opt > base > pess


def test_higher_cogs_delta_lowers_cash():
    h = load_history()
    lean = Scenario("lean", 1.0, cogs_delta=-0.05, marketing_delta=0.0, description="")
    heavy = Scenario("heavy", 1.0, cogs_delta=0.05, marketing_delta=0.0, description="")
    lean_end = project(h, lean)["cash_balance"].iloc[-1]
    heavy_end = project(h, heavy)["cash_balance"].iloc[-1]
    assert lean_end > heavy_end


def test_expansion_capex_hits_cash_once(history):
    plan = ExpansionPlan(capex=65_000.0, capex_month=3, enabled=True)
    df = project(history, SCENARIOS[0], horizon=12, expansion=plan)
    assert df["capex"].sum() == pytest.approx(65_000.0)
    assert (df["capex"] > 0).sum() == 1
    assert df.loc[df["capex"] > 0, "month"].iloc[0] == df["month"].iloc[2]


def test_expansion_lowers_ending_cash_by_capex(history):
    no_plan = project(history, SCENARIOS[0], horizon=12)
    plan = ExpansionPlan(capex=65_000.0, capex_month=3, enabled=True)
    with_plan = project(history, SCENARIOS[0], horizon=12, expansion=plan)
    diff = no_plan["cash_balance"].iloc[-1] - with_plan["cash_balance"].iloc[-1]
    assert diff == pytest.approx(65_000.0, abs=0.01)


def test_project_all_stacks_every_scenario(history):
    df = project_all(history, horizon=12)
    assert set(df["scenario"]) == {s.name for s in SCENARIOS}
    assert len(df) == 12 * len(SCENARIOS)


def test_summary_has_one_row_per_scenario(history):
    proj = project_all(history, horizon=12)
    summ = summarize(proj, history)
    assert len(summ) == len(SCENARIOS)
    assert {"ending_cash", "min_cash", "stays_above_safety"} <= set(summ.columns)


def test_safety_threshold_positive(history):
    assert safety_threshold(history) > 0


def _by_name(name):
    return next(s for s in SCENARIOS if s.name == name)
