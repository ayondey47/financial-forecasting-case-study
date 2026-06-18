"""Command-line entry point for the Harbor & Vine forecasting case study.

    python cli.py run                 # regenerate every deliverable in output/
    python cli.py summary             # print the scenario summary to the console
    python cli.py run --horizon 18    # forecast further out
    python cli.py run --no-charts     # skip matplotlib (CSV + xlsx + case study only)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from forecasting.data import load_history
from forecasting.report import build_workbook, write_forecast_csv
from forecasting.case_study import build_case_study
from forecasting.scenarios import ExpansionPlan, project_all, summarize

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"


def _print_summary(history, horizon):
    plan = ExpansionPlan(enabled=True)
    print(f"Books through {history.last_month} | cash on hand ${history.ending_cash:,.0f}\n")
    print("WITHOUT expansion:")
    print(summarize(project_all(history, horizon), history).to_string(index=False))
    print(f"\nWITH ${plan.capex:,.0f} expansion (paid month {plan.capex_month}):")
    print(summarize(project_all(history, horizon, expansion=plan), history).to_string(index=False))


def cmd_run(args):
    history = load_history()
    horizon = args.horizon

    csv_path = write_forecast_csv(history, horizon, OUTPUT / "forecast.csv")
    print(f"wrote {csv_path.relative_to(ROOT)}")

    xlsx_path = build_workbook(history, horizon, OUTPUT / "forecast_report.xlsx")
    print(f"wrote {xlsx_path.relative_to(ROOT)}")

    cs_path = build_case_study(history, horizon, ROOT / "CASE_STUDY.md")
    print(f"wrote {cs_path.relative_to(ROOT)}")

    if not args.no_charts:
        from forecasting import charts  # lazy import: matplotlib only when needed
        paths = charts.build_all(history, horizon, OUTPUT / "charts")
        for p in paths:
            print(f"wrote {p.relative_to(ROOT)}")

    print("\ndone.")
    _print_summary(history, horizon)


def cmd_summary(args):
    history = load_history()
    _print_summary(history, args.horizon)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Harbor & Vine 12-month forecast")
    parser.add_argument("--horizon", type=int, default=12,
                        help="forecast horizon in months (default 12)")
    sub = parser.add_subparsers(dest="command")

    p_run = sub.add_parser("run", help="regenerate all deliverables in output/")
    p_run.add_argument("--no-charts", action="store_true", help="skip matplotlib charts")
    p_run.set_defaults(func=cmd_run)

    p_sum = sub.add_parser("summary", help="print scenario summary to the console")
    p_sum.set_defaults(func=cmd_summary)

    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()
