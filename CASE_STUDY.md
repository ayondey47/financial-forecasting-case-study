# Case Study: 12-Month Financial Forecast & Expansion Decision

> **Client (illustrative):** Harbor & Vine Coffee Co. -- a direct-to-consumer and wholesale specialty coffee roaster.  
> **Engagement:** Build a 12-month financial forecast and answer a single capital-allocation question.  
> **Author:** Ayon Dey  
> *This document is generated from the model in this repo (`python cli.py run`), so every figure traces to the analysis.*

---

## 1. The question

The founders want to open a second location and add roasting capacity -- a **$65,000 buildout**. They have been profitable and have cash in the bank. The question they brought to me:

> *"Can we pay for this out of our own cash, or do we need financing?"*

They also hold an internal rule: never let month-end cash fall below **two months of operating expenses** ($116,611) -- their sleep-at-night number.

## 2. The data

24 months of monthly books (2024-01 to 2025-12): revenue, orders, and every cost line, ending with **$116,130** of cash on hand.

- Revenue grew from **$559,886** in year one to **$693,542** in year two (**+24%** YoY).
- The business is seasonal: sales peak in the cold months and trough in summer.

## 3. Method

A transparent, defensible decomposition -- no black boxes:

1. **Seasonality.** Estimate a multiplicative monthly index by ratio-to-moving-average. The index runs from **0.77** (summer trough) to **1.32** (December peak).
2. **Trend.** Fit a log-linear trend to the de-seasonalised series. Implied underlying growth: **1.8%/month (24%/year)**. In-sample fit error (MAPE): **0.39%**.
3. **Driver-based costs.** Each cost line is projected from the client's own trailing unit economics (COGS % of revenue, shipping per order, fixed payroll/rent, etc.), so every number is auditable.
4. **Scenarios.** Tilt growth and cost assumptions for an optimistic, base, and pessimistic view.

## 4. Scenarios

| Scenario | Growth tilt | Description |
|---|---|---|
| Base | x1.00 | Historical trend and unit economics continue unchanged. |
| Optimistic | x1.35 | Growth accelerates and bean costs ease; marketing efficiency holds. |
| Pessimistic | x0.55 | Growth stalls, input costs rise, and paid acquisition gets more expensive. |

## 5. Results

**Without** the expansion, all three scenarios stay above the $116,611 cushion through the year:

| Scenario | Total revenue | Ending cash | Min cash | Below cushion? |
|---|---|---|---|---|
| Base | $863,141 | $211,297 | $125,415 | no |
| Optimistic | $901,270 | $243,270 | $127,107 | no |
| Pessimistic | $816,786 | $153,502 | $121,450 | no |

**With** the full $65,000 paid from cash in month 3:

| Scenario | Ending cash | Min cash | Months below cushion |
|---|---|---|---|
| Base | $146,297 | $74,549 | 8 |
| Optimistic | $178,270 | $79,863 | 6 |
| Pessimistic | $88,502 | $61,442 | 10 |

![Cash trajectory](output/charts/cash_trajectory.png)

## 6. Recommendation

**Yes -- but not all at once.** The business is healthy enough to fund the expansion, yet paying the full $65,000 from cash in a single month pushes the cash balance below the two-month operating cushion ($116,611) in every scenario. Funding it in one lump is affordable on paper but breaches the company's own liquidity guardrail.

1. **Phase the buildout.** Split the $65,000 into two or three tranches aligned with the autumn cash build-up (the seasonal peak runs Oct-Dec), so the cushion is never breached.
2. **Or bridge with a small line of credit.** A $32,500 revolving line covering the trough months costs far less than the risk of running below cushion, and the base-case operating cash flow ($95,167) services it comfortably.
3. **Hold the cushion as a hard rule.** Do not deploy capital that takes projected month-end cash under $116,611 in the pessimistic case.

## 7. What a client gets

- This written analysis with an explicit, defensible recommendation.
- A formatted Excel model (`output/forecast_report.xlsx`) with assumptions, scenarios, and a monthly P&L they can adjust.
- The full month-by-month forecast as CSV for their own tooling.

*Engagement scope of this type: roughly $750-2,500 depending on data readiness and number of decision questions.*
