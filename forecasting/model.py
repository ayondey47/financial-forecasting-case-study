"""Explainable revenue model: multiplicative seasonality + log-linear trend.

Method (classic, defensible, and easy to explain to a non-technical client):

1.  Estimate a multiplicative monthly **seasonal index** for each calendar month
    by comparing each month's revenue to that calendar year's geometric mean.
    Indices are normalised so they average to 1.0 -- a month with index 1.20 runs
    20% above the de-seasonalised trend.
2.  **De-seasonalise** the history by dividing out the seasonal index.
3.  Fit a **log-linear trend** to the de-seasonalised series by ordinary least
    squares on ``ln(revenue) = a + b*t``. The implied monthly growth rate is
    ``exp(b) - 1`` -- a single number the client can sanity-check.
4.  **Forecast** by projecting the trend forward and multiplying the seasonal
    index back in. A ``growth_multiplier`` scales the fitted growth rate so the
    same engine drives optimistic / base / pessimistic scenarios.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def seasonal_indices(revenue: np.ndarray, period: int = 12) -> np.ndarray:
    """Return `period` multiplicative seasonal indices (mean 1.0).

    Classical ratio-to-moving-average decomposition. A centred 2x`period` moving
    average estimates the trend-cycle (removing both trend and noise); the ratio
    of actual revenue to that average isolates the seasonal effect, which is then
    averaged per calendar month and normalised to mean 1.0. This is the textbook
    method precisely because the moving average cancels the underlying trend, so
    growth does not leak into the seasonal estimate.
    """
    rev = np.asarray(revenue, dtype=float)
    if np.any(rev <= 0):
        raise ValueError("Revenue must be positive to compute multiplicative seasonality")
    n = len(rev)
    if n < 2 * period:
        raise ValueError(f"Need at least {2 * period} months for seasonality")

    half = period // 2
    # Centred 2x`period` moving average: weights [0.5, 1, ..., 1, 0.5] / period.
    weights = np.ones(period + 1)
    weights[0] = weights[-1] = 0.5
    ma = np.full(n, np.nan)
    for t in range(half, n - half):
        ma[t] = float(np.sum(rev[t - half : t + half + 1] * weights) / period)

    ratios = rev / ma  # NaN where the MA is undefined (the first/last `half`)
    idx = np.empty(period)
    for m in range(period):
        col = ratios[m::period]
        idx[m] = float(np.nanmean(col))
    return idx / idx.mean()  # renormalise to average exactly 1.0


@dataclass
class RevenueModel:
    """A fitted revenue model ready to forecast forward."""

    seasonal: np.ndarray          # length-`period` indices, mean 1.0
    intercept: float              # `a` in ln(deseason) = a + b*t
    slope: float                  # `b`
    period: int
    n_history: int

    @property
    def monthly_growth(self) -> float:
        """Implied underlying monthly growth rate of the de-seasonalised trend."""
        return float(np.exp(self.slope) - 1.0)

    @property
    def annual_growth(self) -> float:
        return float((1.0 + self.monthly_growth) ** 12 - 1.0)

    def fitted(self) -> np.ndarray:
        """In-sample fitted revenue for the history window (for diagnostics)."""
        t = np.arange(self.n_history)
        trend = np.exp(self.intercept + self.slope * t)
        return trend * self.seasonal[t % self.period]

    def forecast(self, horizon: int, growth_multiplier: float = 1.0) -> np.ndarray:
        """Forecast the next `horizon` months.

        `growth_multiplier` scales the fitted monthly growth: 1.0 keeps the
        historical trend, >1 accelerates it, <1 slows it. The seasonal pattern is
        always preserved.
        """
        if horizon < 1:
            raise ValueError("horizon must be >= 1")
        b = float(np.log1p(self.monthly_growth * growth_multiplier))
        # Anchor the projection to the last in-sample trend level so a multiplier
        # change rotates the curve around "today" rather than shifting its level.
        last_t = self.n_history - 1
        anchor = self.intercept + self.slope * last_t
        out = np.empty(horizon, dtype=float)
        for h in range(1, horizon + 1):
            trend = np.exp(anchor + b * h)
            out[h - 1] = trend * self.seasonal[(last_t + h) % self.period]
        return out


def fit_revenue_model(revenue: np.ndarray, period: int = 12) -> RevenueModel:
    """Fit seasonality and a log-linear trend to a revenue history."""
    rev = np.asarray(revenue, dtype=float)
    seasonal = seasonal_indices(rev, period)
    deseason = rev / seasonal[np.arange(len(rev)) % period]

    t = np.arange(len(rev))
    slope, intercept = np.polyfit(t, np.log(deseason), 1)
    return RevenueModel(
        seasonal=seasonal,
        intercept=float(intercept),
        slope=float(slope),
        period=period,
        n_history=len(rev),
    )


def mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Mean absolute percentage error -- the in-sample fit quality headline."""
    a = np.asarray(actual, dtype=float)
    p = np.asarray(predicted, dtype=float)
    return float(np.mean(np.abs((a - p) / a)) * 100.0)
