"""Matplotlib charts for the README and case-study report.

Kept separate from the core engine so the forecasting logic has no plotting
dependency. Imported lazily by the CLI only when charts are requested.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: no display needed (works in CI)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .data import History  # noqa: E402
from .model import fit_revenue_model  # noqa: E402
from .scenarios import (  # noqa: E402
    SCENARIOS,
    ExpansionPlan,
    project,
    safety_threshold,
)

INK = "#1f2a44"
ACCENT = {"base": "#2b6cb0", "optimistic": "#2f855a", "pessimistic": "#c53030"}


def _style(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="#e2e8f0", linewidth=0.8)
    ax.set_axisbelow(True)


def revenue_chart(history: History, horizon: int, path: Path) -> Path:
    """Historical revenue plus the scenario forecast fan."""
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=110)
    hist_rev = history.revenue.to_numpy()
    t_hist = np.arange(len(hist_rev))
    ax.plot(t_hist, hist_rev / 1000, color=INK, linewidth=2, label="Actual")

    for s in SCENARIOS:
        df = project(history, s, horizon)
        t_fc = np.arange(len(hist_rev), len(hist_rev) + horizon)
        ax.plot(
            t_fc,
            df["revenue"].to_numpy() / 1000,
            color=ACCENT[s.name],
            linewidth=1.8,
            linestyle="--",
            label=f"{s.name.title()} forecast",
        )
    ax.axvline(len(hist_rev) - 0.5, color="#a0aec0", linewidth=1, linestyle=":")
    ax.set_title("Monthly revenue: 24 months actual + 12-month forecast", color=INK)
    ax.set_ylabel("Revenue ($000s)")
    ax.set_xlabel("Month index")
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def cash_chart(history: History, horizon: int, path: Path) -> Path:
    """Cash trajectory with vs without the expansion, against the safety line."""
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=110)
    threshold = safety_threshold(history)
    plan = ExpansionPlan(enabled=True)
    x = np.arange(1, horizon + 1)

    for s in SCENARIOS:
        no = project(history, s, horizon)
        yes = project(history, s, horizon, expansion=plan)
        ax.plot(x, no["cash_balance"].to_numpy() / 1000, color=ACCENT[s.name],
                linewidth=1.8, label=f"{s.name.title()} (no expansion)")
        ax.plot(x, yes["cash_balance"].to_numpy() / 1000, color=ACCENT[s.name],
                linewidth=1.6, linestyle="--", alpha=0.8,
                label=f"{s.name.title()} (with $65k expansion)")

    ax.axhline(threshold / 1000, color="#dd6b20", linewidth=1.4, linestyle="-.",
               label="2-month safety cushion")
    ax.set_title("Projected month-end cash balance", color=INK)
    ax.set_ylabel("Cash ($000s)")
    ax.set_xlabel("Forecast month")
    ax.legend(frameon=False, fontsize=7, ncol=2)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def seasonality_chart(history: History, path: Path) -> Path:
    """The estimated multiplicative monthly seasonal indices."""
    model = fit_revenue_model(history.revenue.to_numpy())
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fig, ax = plt.subplots(figsize=(9, 4), dpi=110)
    colors = [ACCENT["optimistic"] if v >= 1 else ACCENT["pessimistic"] for v in model.seasonal]
    ax.bar(months, model.seasonal, color=colors, alpha=0.85)
    ax.axhline(1.0, color=INK, linewidth=1)
    ax.set_title("Estimated seasonal index by month (1.00 = trend)", color=INK)
    ax.set_ylabel("Multiplicative index")
    _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def build_all(history: History, horizon: int, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    return [
        revenue_chart(history, horizon, out_dir / "revenue_forecast.png"),
        cash_chart(history, horizon, out_dir / "cash_trajectory.png"),
        seasonality_chart(history, out_dir / "seasonality.png"),
    ]
