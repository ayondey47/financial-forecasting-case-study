"""Build the formatted Excel deliverable a client would actually receive."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .data import History
from .model import fit_revenue_model
from .scenarios import (
    ExpansionPlan,
    SCENARIOS,
    derive_drivers,
    project,
    project_all,
    safety_threshold,
    summarize,
)

MONEY = "#,##0"
PCT = "0.0%"


def build_workbook(history: History, horizon: int, path: Path,
                   expansion: ExpansionPlan | None = None) -> Path:
    """Write a multi-sheet workbook: summary, assumptions, scenarios, monthly P&L."""
    import xlsxwriter  # local import keeps the engine import-light

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    plan = expansion or ExpansionPlan(enabled=True)

    proj_no = project_all(history, horizon)
    proj_yes = project_all(history, horizon, expansion=plan)
    summ_no = summarize(proj_no, history)
    summ_yes = summarize(proj_yes, history)
    drivers = derive_drivers(history)
    model = fit_revenue_model(history.revenue.to_numpy())
    threshold = safety_threshold(history)

    wb = xlsxwriter.Workbook(str(path))
    f_title = wb.add_format({"bold": True, "font_size": 16, "font_color": "#1f2a44"})
    f_h = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#2b6cb0",
                         "border": 1})
    f_money = wb.add_format({"num_format": MONEY, "border": 1})
    f_pct = wb.add_format({"num_format": PCT, "border": 1})
    f_txt = wb.add_format({"border": 1})
    f_bold = wb.add_format({"bold": True})

    # --- Summary sheet -------------------------------------------------------
    ws = wb.add_worksheet("Summary")
    ws.set_column("A:A", 26)
    ws.set_column("B:I", 16)
    ws.write("A1", "Harbor & Vine Coffee Co.", f_title)
    ws.write("A2", f"12-month forecast | prepared from {history.last_month} books", f_bold)
    ws.write("A4", "Decision: can the business self-fund a $65,000 expansion from cash", f_bold)
    ws.write("A5", f"while holding a 2-month operating cushion (${threshold:,.0f})?", f_bold)

    def _summary_block(title, summ, row0):
        ws.write(row0, 0, title, f_bold)
        cols = ["scenario", "total_revenue", "ending_cash", "min_cash",
                "min_cash_month", "months_below_safety", "stays_above_safety"]
        for c, name in enumerate(cols):
            ws.write(row0 + 1, c, name, f_h)
        for r, (_, row) in enumerate(summ.iterrows()):
            for c, name in enumerate(cols):
                val = row[name]
                fmt = f_money if name in ("total_revenue", "ending_cash", "min_cash") else f_txt
                ws.write(row0 + 2 + r, c, val, fmt)
        return row0 + 2 + len(summ)

    end = _summary_block("WITHOUT expansion", summ_no, 7)
    _summary_block("WITH $65k expansion (paid month 3)", summ_yes, end + 2)

    # --- Assumptions sheet ---------------------------------------------------
    wa = wb.add_worksheet("Assumptions")
    wa.set_column("A:A", 34)
    wa.set_column("B:B", 16)
    wa.write("A1", "Model assumptions (driven by trailing history)", f_title)
    rows = [
        ("Average order value (AOV)", drivers.aov, f_money),
        ("COGS % of revenue", drivers.cogs_pct, f_pct),
        ("Payment processing %", drivers.payment_pct, f_pct),
        ("Payment per order", drivers.payment_per_order, f_money),
        ("Shipping per order", drivers.shipping_per_order, f_money),
        ("Marketing % of revenue", drivers.marketing_pct, f_pct),
        ("Payroll (monthly, fixed)", drivers.payroll, f_money),
        ("Rent (monthly, fixed)", drivers.rent, f_money),
        ("Software (monthly, fixed)", drivers.software, f_money),
        ("Fitted monthly growth", model.monthly_growth, f_pct),
        ("Fitted annual growth", model.annual_growth, f_pct),
        ("Safety cushion (2 mo opex)", threshold, f_money),
    ]
    for i, (label, val, fmt) in enumerate(rows, start=2):
        wa.write(i, 0, label, f_txt)
        wa.write(i, 1, val, fmt)

    # Scenario tilts
    wa.write("A17", "Scenario tilts", f_bold)
    hdr = ["scenario", "growth x", "COGS delta", "marketing delta", "description"]
    for c, name in enumerate(hdr):
        wa.write(17, c, name, f_h)
    wa.set_column("E:E", 52)
    for r, s in enumerate(SCENARIOS):
        wa.write(18 + r, 0, s.name, f_txt)
        wa.write(18 + r, 1, s.growth_multiplier, f_txt)
        wa.write(18 + r, 2, s.cogs_delta, f_pct)
        wa.write(18 + r, 3, s.marketing_delta, f_pct)
        wa.write(18 + r, 4, s.description, f_txt)

    # --- Monthly P&L per scenario (base) + chart -----------------------------
    base = project(history, SCENARIOS[0], horizon, expansion=plan)
    wp = wb.add_worksheet("Monthly (base)")
    cols = list(base.columns)
    for c, name in enumerate(cols):
        wp.write(0, c, name, f_h)
    for r, (_, row) in enumerate(base.iterrows(), start=1):
        for c, name in enumerate(cols):
            val = row[name]
            fmt = f_money if name not in ("month", "scenario", "orders") else f_txt
            wp.write(r, c, val, fmt)
    wp.set_column("A:A", 10)
    wp.set_column("B:Q", 13)

    # Native Excel line chart of cash balance
    chart = wb.add_chart({"type": "line"})
    cash_col = cols.index("cash_balance")
    n = len(base)
    chart.add_series({
        "name": "Cash balance (base, with expansion)",
        "categories": ["Monthly (base)", 1, 0, n, 0],
        "values": ["Monthly (base)", 1, cash_col, n, cash_col],
        "line": {"color": "#2b6cb0", "width": 2.25},
    })
    chart.set_title({"name": "Projected cash balance"})
    chart.set_y_axis({"num_format": MONEY})
    chart.set_size({"width": 720, "height": 360})
    wp.insert_chart("S2", chart)

    # --- All scenarios long table -------------------------------------------
    wl = wb.add_worksheet("All scenarios")
    cols = list(proj_yes.columns)
    for c, name in enumerate(cols):
        wl.write(0, c, name, f_h)
    for r, (_, row) in enumerate(proj_yes.iterrows(), start=1):
        for c, name in enumerate(cols):
            val = row[name]
            fmt = f_money if name not in ("month", "scenario", "orders") else f_txt
            wl.write(r, c, val, fmt)
    wl.set_column("A:B", 12)

    wb.close()
    return path


def write_forecast_csv(history: History, horizon: int, path: Path,
                       expansion: ExpansionPlan | None = None) -> Path:
    plan = expansion or ExpansionPlan(enabled=True)
    df = project_all(history, horizon, expansion=plan)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
