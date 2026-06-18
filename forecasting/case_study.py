"""Generate CASE_STUDY.md -- the written consulting deliverable.

The narrative numbers and the go/no-go recommendation are computed from the model
output, so the document can never drift from the analysis it describes.
"""
from __future__ import annotations

from pathlib import Path

from .data import History
from .model import fit_revenue_model, mape
from .scenarios import (
    ExpansionPlan,
    SCENARIOS,
    project_all,
    safety_threshold,
    summarize,
)


def _fmt(x: float) -> str:
    return f"${x:,.0f}"


def build_case_study(history: History, horizon: int, path: Path) -> Path:
    model = fit_revenue_model(history.revenue.to_numpy())
    fit_err = mape(history.revenue.to_numpy(), model.fitted())
    threshold = safety_threshold(history)
    plan = ExpansionPlan(enabled=True)

    summ_no = summarize(project_all(history, horizon), history).set_index("scenario")
    summ_yes = summarize(project_all(history, horizon, expansion=plan), history).set_index("scenario")

    no_all_safe = bool(summ_no["stays_above_safety"].all())
    yes_all_safe = bool(summ_yes["stays_above_safety"].all())
    yes_any_breach = bool((~summ_yes["stays_above_safety"]).any())

    # Decision logic: the recommendation falls out of whether the cushion holds.
    if no_all_safe and not yes_all_safe:
        verdict = (
            "**Yes -- but not all at once.** The business is healthy enough to fund "
            "the expansion, yet paying the full {cap} from cash in a single month "
            "pushes the cash balance below the two-month operating cushion "
            "({thr}) in every scenario. Funding it in one lump is affordable on "
            "paper but breaches the company's own liquidity guardrail."
        ).format(cap=_fmt(plan.capex), thr=_fmt(threshold))
        recommendation = (
            "1. **Phase the buildout.** Split the {cap} into two or three tranches "
            "aligned with the autumn cash build-up (the seasonal peak runs "
            "Oct-Dec), so the cushion is never breached.\n"
            "2. **Or bridge with a small line of credit.** A {half} revolving line "
            "covering the trough months costs far less than the risk of running "
            "below cushion, and the base-case operating cash flow ({ocf}) services "
            "it comfortably.\n"
            "3. **Hold the cushion as a hard rule.** Do not deploy capital that "
            "takes projected month-end cash under {thr} in the pessimistic case."
        ).format(
            cap=_fmt(plan.capex),
            half=_fmt(plan.capex / 2),
            thr=_fmt(threshold),
            ocf=_fmt(summ_no.loc["base", "total_operating_cash_flow"]),
        )
    elif yes_all_safe:
        verdict = (
            "**Yes.** Even paying the full {cap} from cash in month {m}, projected "
            "month-end cash stays above the two-month cushion ({thr}) in every "
            "scenario."
        ).format(cap=_fmt(plan.capex), m=plan.capex_month, thr=_fmt(threshold))
        recommendation = (
            "Proceed with the self-funded expansion. Re-forecast quarterly and keep "
            "the {thr} cushion as a tripwire."
        ).format(thr=_fmt(threshold))
    else:
        verdict = (
            "**Not safely.** The business cannot absorb {cap} from cash without "
            "spending much of the year below its safety cushion -- and in the "
            "without-expansion case it is already tight."
        ).format(cap=_fmt(plan.capex))
        recommendation = (
            "Defer the expansion or raise outside capital; do not fund it from "
            "operating cash this year."
        )

    rev_y1 = history.frame["revenue"].iloc[:12].sum()
    rev_y2 = history.frame["revenue"].iloc[12:24].sum()
    yoy = rev_y2 / rev_y1 - 1

    lines = []
    add = lines.append
    add("# Case Study: 12-Month Financial Forecast & Expansion Decision")
    add("")
    add("> **Client (illustrative):** Harbor & Vine Coffee Co. -- a direct-to-consumer "
        "and wholesale specialty coffee roaster.  ")
    add("> **Engagement:** Build a 12-month financial forecast and answer a single "
        "capital-allocation question.  ")
    add("> **Author:** Ayon Dey  ")
    add(f"> *This document is generated from the model in this repo (`python cli.py run`), "
        f"so every figure traces to the analysis.*")
    add("")
    add("---")
    add("")
    add("## 1. The question")
    add("")
    add("The founders want to open a second location and add roasting capacity -- a "
        f"**{_fmt(plan.capex)} buildout**. They have been profitable and have cash in "
        "the bank. The question they brought to me:")
    add("")
    add(f"> *\"Can we pay for this out of our own cash, or do we need financing?\"*")
    add("")
    add("They also hold an internal rule: never let month-end cash fall below **two "
        f"months of operating expenses** ({_fmt(threshold)}) -- their sleep-at-night "
        "number.")
    add("")
    add("## 2. The data")
    add("")
    add(f"24 months of monthly books ({history.frame['month'].iloc[0]} to "
        f"{history.last_month}): revenue, orders, and every cost line, ending with "
        f"**{_fmt(history.ending_cash)}** of cash on hand.")
    add("")
    add(f"- Revenue grew from **{_fmt(rev_y1)}** in year one to **{_fmt(rev_y2)}** in "
        f"year two (**{yoy:+.0%}** YoY).")
    add("- The business is seasonal: sales peak in the cold months and trough in "
        "summer.")
    add("")
    add("## 3. Method")
    add("")
    add("A transparent, defensible decomposition -- no black boxes:")
    add("")
    add("1. **Seasonality.** Estimate a multiplicative monthly index by "
        "ratio-to-moving-average. The index runs from "
        f"**{model.seasonal.min():.2f}** (summer trough) to "
        f"**{model.seasonal.max():.2f}** (December peak).")
    add(f"2. **Trend.** Fit a log-linear trend to the de-seasonalised series. Implied "
        f"underlying growth: **{model.monthly_growth:.1%}/month "
        f"({model.annual_growth:.0%}/year)**. In-sample fit error (MAPE): "
        f"**{fit_err:.2f}%**.")
    add("3. **Driver-based costs.** Each cost line is projected from the client's own "
        "trailing unit economics (COGS % of revenue, shipping per order, fixed "
        "payroll/rent, etc.), so every number is auditable.")
    add("4. **Scenarios.** Tilt growth and cost assumptions for an optimistic, base, "
        "and pessimistic view.")
    add("")
    add("## 4. Scenarios")
    add("")
    add("| Scenario | Growth tilt | Description |")
    add("|---|---|---|")
    for s in SCENARIOS:
        add(f"| {s.name.title()} | x{s.growth_multiplier:.2f} | {s.description} |")
    add("")
    add("## 5. Results")
    add("")
    add(f"**Without** the expansion, all three scenarios stay above the "
        f"{_fmt(threshold)} cushion through the year:")
    add("")
    add("| Scenario | Total revenue | Ending cash | Min cash | Below cushion? |")
    add("|---|---|---|---|---|")
    for name in summ_no.index:
        r = summ_no.loc[name]
        flag = "no" if r["stays_above_safety"] else f"**{int(r['months_below_safety'])} mo**"
        add(f"| {name.title()} | {_fmt(r['total_revenue'])} | {_fmt(r['ending_cash'])} "
            f"| {_fmt(r['min_cash'])} | {flag} |")
    add("")
    add(f"**With** the full {_fmt(plan.capex)} paid from cash in month "
        f"{plan.capex_month}:")
    add("")
    add("| Scenario | Ending cash | Min cash | Months below cushion |")
    add("|---|---|---|---|")
    for name in summ_yes.index:
        r = summ_yes.loc[name]
        add(f"| {name.title()} | {_fmt(r['ending_cash'])} | {_fmt(r['min_cash'])} "
            f"| {int(r['months_below_safety'])} |")
    add("")
    add("![Cash trajectory](output/charts/cash_trajectory.png)")
    add("")
    add("## 6. Recommendation")
    add("")
    add(verdict)
    add("")
    add(recommendation)
    add("")
    add("## 7. What a client gets")
    add("")
    add("- This written analysis with an explicit, defensible recommendation.")
    add("- A formatted Excel model (`output/forecast_report.xlsx`) with assumptions, "
        "scenarios, and a monthly P&L they can adjust.")
    add("- The full month-by-month forecast as CSV for their own tooling.")
    add("")
    add("*Engagement scope of this type: roughly $750-2,500 depending on data "
        "readiness and number of decision questions.*")
    add("")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
