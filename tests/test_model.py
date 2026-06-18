import numpy as np
import pytest

from forecasting.model import (
    RevenueModel,
    fit_revenue_model,
    mape,
    seasonal_indices,
)


def _synthetic(months=24, base=40_000.0, growth=0.02, season=None):
    """Build a clean series with known trend + seasonality (no noise)."""
    if season is None:
        season = np.array([1.2, 1.1, 1.0, 0.95, 0.9, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.0])
        season = season / season.mean()
    t = np.arange(months)
    trend = base * (1 + growth) ** t
    return trend * season[t % 12], season, growth


def test_seasonal_indices_average_to_one():
    rev, _, _ = _synthetic()
    idx = seasonal_indices(rev)
    assert idx.shape == (12,)
    assert np.isclose(idx.mean(), 1.0)


def test_seasonal_indices_recover_known_pattern():
    rev, season, _ = _synthetic()
    idx = seasonal_indices(rev)
    # On a noiseless trend x season series the recovered indices match the input
    # pattern to within the tiny convexity bias the moving average introduces on
    # an exponential trend.
    assert np.allclose(idx, season, atol=5e-3)


def test_seasonal_indices_rejects_nonpositive():
    with pytest.raises(ValueError):
        seasonal_indices(np.array([1.0, 0.0, 2.0] * 4))


def test_fit_recovers_growth_rate():
    rev, _, growth = _synthetic(growth=0.025)
    model = fit_revenue_model(rev)
    assert model.monthly_growth == pytest.approx(0.025, abs=1e-3)


def test_annual_growth_compounds_monthly():
    model = RevenueModel(
        seasonal=np.ones(12), intercept=10.0, slope=np.log(1.02), period=12, n_history=24
    )
    assert model.annual_growth == pytest.approx(1.02 ** 12 - 1, rel=1e-9)


def test_in_sample_fit_is_tight_on_clean_data():
    rev, _, _ = _synthetic()
    model = fit_revenue_model(rev)
    assert mape(rev, model.fitted()) < 1.0  # within 1% on noiseless input


def test_forecast_length_and_positivity():
    rev, _, _ = _synthetic()
    model = fit_revenue_model(rev)
    fc = model.forecast(12)
    assert fc.shape == (12,)
    assert np.all(fc > 0)


def test_forecast_continues_trend_level():
    # The first forecast month must continue smoothly from the model's own last
    # in-sample level: de-seasonalise the last fitted point, grow it one month,
    # then re-apply the next month's seasonal index.
    rev, _, _ = _synthetic(growth=0.02)
    model = fit_revenue_model(rev)
    fc = model.forecast(1)[0]
    last_t = model.n_history - 1
    deseason_last = model.fitted()[-1] / model.seasonal[last_t % model.period]
    expected = (
        deseason_last
        * (1 + model.monthly_growth)
        * model.seasonal[(last_t + 1) % model.period]
    )
    assert fc == pytest.approx(expected, rel=1e-9)


def test_growth_multiplier_scales_forecast():
    rev, _, _ = _synthetic(growth=0.02)
    model = fit_revenue_model(rev)
    base = model.forecast(12, growth_multiplier=1.0)
    fast = model.forecast(12, growth_multiplier=1.5)
    slow = model.forecast(12, growth_multiplier=0.5)
    # Later months should fan out: faster > base > slower.
    assert fast[-1] > base[-1] > slow[-1]


def test_forecast_rejects_bad_horizon():
    rev, _, _ = _synthetic()
    model = fit_revenue_model(rev)
    with pytest.raises(ValueError):
        model.forecast(0)
