import pandas as pd
import pytest

from forecasting.data import History, load_history


def test_load_history_real_file():
    h = load_history()
    assert h.months >= 24
    assert h.ending_cash > 0
    assert h.last_month.startswith("20")


def test_load_history_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_history(tmp_path / "nope.csv")


def test_load_history_rejects_missing_columns(tmp_path):
    bad = tmp_path / "bad.csv"
    pd.DataFrame({"month": ["2024-01"] * 12, "revenue": [1] * 12}).to_csv(bad, index=False)
    with pytest.raises(ValueError):
        load_history(bad)


def _full_frame(n=12):
    cols = {
        "month": [f"2024-{m + 1:02d}" for m in range(n)],
        "orders": [1000 + 10 * i for i in range(n)],
        "revenue": [40000 + 500 * i for i in range(n)],
        "cogs": [16000] * n,
        "payment_fees": [1500] * n,
        "shipping": [3000] * n,
        "marketing": [5000] * n,
        "payroll": [9500] * n,
        "rent": [3200] * n,
        "software": [850] * n,
        "other_opex": [1200] * n,
        "net_cash_flow": [100] * n,
        "cash_balance": [50000 + 100 * i for i in range(n)],
    }
    return pd.DataFrame(cols)


def test_load_history_rejects_too_short(tmp_path):
    short = tmp_path / "short.csv"
    _full_frame(n=6).to_csv(short, index=False)
    with pytest.raises(ValueError):
        load_history(short)


def test_driver_helpers(tmp_path):
    csv = tmp_path / "ok.csv"
    _full_frame(n=12).to_csv(csv, index=False)
    h = load_history(csv)
    assert h.avg_aov() > 0
    assert 0 < h.ratio_of_revenue("cogs") < 1
    assert h.shipping_per_order() > 0
    assert h.trailing_mean("payroll") == pytest.approx(9500.0)
