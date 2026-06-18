"""Driver-based P&L and cash projection across scenarios.

The revenue model (`model.py`) supplies the top line. This module turns revenue
into a full monthly cash projection using cost *drivers* derived from the client's
own trailing history, then lets each scenario tilt those drivers. Every line is a
named assumption, so the client can argue with any single number.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import History
from .model import fit_revenue_model

# A minimum cash cushion the business wants to keep on hand at all times,
# expressed in months of average operating outflow. Drives the go/no-go call.
SAFETY_MONTHS = 2.0


@dataclass(frozen=True)
class Scenario:
    """A named set of tilts applied on top of the history-derived drivers."""

    name: str
    growth_multiplier: float    # scales the fitted monthly revenue growth
    cogs_delta: float           # added to the COGS % of revenue (e.g. +0.03)
    marketing_delta: float      # added to the marketing % of revenue
    description: str


SCENARIOS: list[Scenario] = [
    Scenario(
        name="base",
        growth_multiplier=1.00,
        cogs_delta=0.00,
        marketing_delta=0.00,
        description="Historical trend and unit economics continue unchanged.",
    ),
    Scenario(
        name="optimistic",
        growth_multiplier=1.35,
        cogs_delta=-0.02,
        marketing_delta=0.00,
        description="Growth accelerates and bean costs ease; marketing efficiency holds.",
    ),
    Scenario(
        name="pessimistic",
        growth_multiplier=0.55,
        cogs_delta=0.03,
        marketing_delta=0.02,
        description="Growth stalls, input costs rise, and paid acquisition gets more expensive.",
    ),
]


@dataclass
class Drivers:
    """Cost drivers derived from the client's trailing history."""

    aov: float
    cogs_pct: float
    payment_pct: float          # variable payment-processing % of revenue
    payment_per_order: float
    shipping_per_order: float
    marketing_pct: float
    payroll: float
    rent: float
    software: float
    other_base: float
    other_creep: float          # per-month increase in misc opex


def derive_drivers(history: History) -> Drivers:
    """Read the client's recent unit economics off the books."""
    return Drivers(
        aov=history.avg_aov(window=3),
        cogs_pct=history.ratio_of_revenue("cogs", window=6),
        payment_pct=0.029,                       # the processor's published rate
        payment_per_order=0.30,
        shipping_per_order=history.shipping_per_order(window=6),
        marketing_pct=history.ratio_of_revenue("marketing", window=6),
        payroll=history.trailing_mean("payroll", window=3),
        rent=history.trailing_mean("rent", window=3),
        software=history.trailing_mean("software", window=3),
        other_base=history.trailing_mean("other_opex", window=3),
        other_creep=12.0,
    )


@dataclass
class ExpansionPlan:
    """The capital decision under evaluation: a one-time buildout paid from cash."""

    capex: float = 65_000.0     # equipment + second-location buildout
    capex_month: int = 3        # paid in month 3 of the plan (1-indexed)
    enabled: bool = False
    label: str = "self-funded expansion"


def _future_month_labels(last_month: str, horizon: int) -> list[str]:
    year, month = (int(x) for x in last_month.split("-"))
    labels = []
    for _ in range(horizon):
        month += 1
        if month > 12:
            month = 1
            year += 1
        labels.append(f"{year}-{month:02d}")
    return labels


def project(
    history: History,
    scenario: Scenario,
    horizon: int = 12,
    expansion: ExpansionPlan | None = None,
) -> pd.DataFrame:
    """Project a full monthly P&L and cash trajectory for one scenario."""
    drivers = derive_drivers(history)
    model = fit_revenue_model(history.revenue.to_numpy())
    revenue = model.forecast(horizon, growth_multiplier=scenario.growth_multiplier)

    cogs_pct = drivers.cogs_pct + scenario.cogs_delta
    marketing_pct = drivers.marketing_pct + scenario.marketing_delta

    expansion = expansion or ExpansionPlan(enabled=False)
    cash = history.ending_cash
    labels = _future_month_labels(history.last_month, horizon)

    rows = []
    for h in range(horizon):
        rev = float(revenue[h])
        orders = rev / drivers.aov
        cogs = rev * cogs_pct
        payment_fees = rev * drivers.payment_pct + orders * drivers.payment_per_order
        shipping = orders * drivers.shipping_per_order
        marketing = rev * marketing_pct
        other_opex = drivers.other_base + drivers.other_creep * h

        operating_costs = (
            cogs + payment_fees + shipping + marketing
            + drivers.payroll + drivers.rent + drivers.software + other_opex
        )
        operating_cash_flow = rev - operating_costs

        capex = 0.0
        if expansion.enabled and (h + 1) == expansion.capex_month:
            capex = expansion.capex

        net_cash_flow = operating_cash_flow - capex
        cash += net_cash_flow

        rows.append(
            {
                "month": labels[h],
                "scenario": scenario.name,
                "orders": round(orders),
                "revenue": round(rev, 2),
                "cogs": round(cogs, 2),
                "payment_fees": round(payment_fees, 2),
                "shipping": round(shipping, 2),
                "marketing": round(marketing, 2),
                "payroll": round(drivers.payroll, 2),
                "rent": round(drivers.rent, 2),
                "software": round(drivers.software, 2),
                "other_opex": round(other_opex, 2),
                "capex": round(capex, 2),
                "operating_cash_flow": round(operating_cash_flow, 2),
                "net_cash_flow": round(net_cash_flow, 2),
                "cash_balance": round(cash, 2),
            }
        )
    return pd.DataFrame(rows)


def project_all(
    history: History,
    horizon: int = 12,
    expansion: ExpansionPlan | None = None,
    scenarios: list[Scenario] | None = None,
) -> pd.DataFrame:
    """Project every scenario and stack the results."""
    scenarios = scenarios or SCENARIOS
    frames = [project(history, s, horizon, expansion) for s in scenarios]
    return pd.concat(frames, ignore_index=True)


def safety_threshold(history: History) -> float:
    """Minimum cash the business wants to keep: SAFETY_MONTHS x avg monthly opex."""
    frame = history.frame.tail(6)
    monthly_opex = float(
        (
            frame["cogs"] + frame["payment_fees"] + frame["shipping"]
            + frame["marketing"] + frame["payroll"] + frame["rent"]
            + frame["software"] + frame["other_opex"]
        ).mean()
    )
    return SAFETY_MONTHS * monthly_opex


def summarize(projection: pd.DataFrame, history: History) -> pd.DataFrame:
    """One summary row per scenario with the metrics that drive the decision."""
    threshold = safety_threshold(history)
    out = []
    for name, grp in projection.groupby("scenario", sort=False):
        min_idx = grp["cash_balance"].idxmin()
        out.append(
            {
                "scenario": name,
                "total_revenue": round(float(grp["revenue"].sum()), 2),
                "total_operating_cash_flow": round(float(grp["operating_cash_flow"].sum()), 2),
                "ending_cash": round(float(grp["cash_balance"].iloc[-1]), 2),
                "min_cash": round(float(grp.loc[min_idx, "cash_balance"]), 2),
                "min_cash_month": grp.loc[min_idx, "month"],
                "safety_threshold": round(threshold, 2),
                "months_below_safety": int((grp["cash_balance"] < threshold).sum()),
                "stays_above_safety": bool((grp["cash_balance"] >= threshold).all()),
            }
        )
    return pd.DataFrame(out)
