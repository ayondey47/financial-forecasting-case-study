"""Generate the synthetic-but-realistic client books used in this case study.

This is a one-off helper that produced `historical_financials.csv`. It is kept
in the repo for transparency (so a reviewer can see exactly how the sample
"client data" was constructed), not run by the pipeline or the tests. The CSV it
emits is the committed source of truth.

Business: Harbor & Vine Coffee Co. -- a direct-to-consumer + wholesale specialty
coffee roaster. 24 months of monthly books, Jan 2024 - Dec 2025.

Run: python data/_generate_books.py
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

# Deterministic "noise" via a fixed sequence -- no RNG, so the CSV never drifts.
# Twelve per-month wobble factors (re-used each year) keep things reproducible
# and reviewable without a seed dependency.
_WOBBLE = [1.01, 0.98, 1.03, 0.99, 1.02, 0.97, 1.00, 1.04, 0.96, 1.02, 0.99, 1.01]

# Multiplicative seasonal pattern: coffee skews to the cold months (Q4/Q1),
# dips in summer. Indices average to ~1.0 across the year.
_SEASON = [1.18, 1.10, 1.02, 0.95, 0.88, 0.82, 0.85, 0.90, 0.98, 1.08, 1.20, 1.34]


def _month_label(i: int) -> str:
    year = 2024 + i // 12
    month = i % 12 + 1
    return f"{year}-{month:02d}"


def generate_rows() -> list[dict]:
    rows = []
    cash = 48_000.0          # starting cash on the books, Jan 2024
    base_monthly = 41_000.0  # de-seasonalized revenue level at t=0
    monthly_growth = 0.018   # ~1.8% MoM underlying trend (~24% annualized)
    aov = 38.0               # average order value, dollars

    for i in range(24):
        season = _SEASON[i % 12]
        wob = _WOBBLE[i % 12]
        trend = base_monthly * math.pow(1 + monthly_growth, i)
        revenue = round(trend * season * wob, 2)

        orders = int(round(revenue / (aov * (1 + 0.0008 * i))))  # AOV creeps up slowly

        # Cost structure ------------------------------------------------------
        cogs = round(revenue * 0.40, 2)                  # beans, packaging, etc.
        payment_fees = round(revenue * 0.029 + orders * 0.30, 2)
        shipping = round(orders * 2.90, 2)               # blended fulfilment cost
        marketing = round(revenue * 0.12 * (1.05 if i % 12 in (10, 11, 0) else 1.0), 2)

        # Payroll steps up once (a part-time hire in month 14)
        payroll = 9_500.0 if i < 14 else 12_800.0
        rent = 3_200.0
        software = 850.0
        other_opex = round(1_200.0 + 12 * i, 2)          # creeping misc costs

        total_opex = marketing + payroll + rent + software + other_opex
        net_cash_flow = round(revenue - cogs - payment_fees - shipping - total_opex, 2)
        cash = round(cash + net_cash_flow, 2)

        rows.append(
            {
                "month": _month_label(i),
                "orders": orders,
                "revenue": revenue,
                "cogs": cogs,
                "payment_fees": payment_fees,
                "shipping": shipping,
                "marketing": marketing,
                "payroll": payroll,
                "rent": rent,
                "software": software,
                "other_opex": other_opex,
                "net_cash_flow": net_cash_flow,
                "cash_balance": cash,
            }
        )
    return rows


def main() -> None:
    rows = generate_rows()
    out = Path(__file__).with_name("historical_financials.csv")
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} months -> {out}")


if __name__ == "__main__":
    main()
