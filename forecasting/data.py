"""Load and structure the client's historical books."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "historical_financials.csv"

# Columns expected in the books CSV.
REQUIRED_COLUMNS = [
    "month",
    "orders",
    "revenue",
    "cogs",
    "payment_fees",
    "shipping",
    "marketing",
    "payroll",
    "rent",
    "software",
    "other_opex",
    "net_cash_flow",
    "cash_balance",
]


@dataclass
class History:
    """The client's historical monthly financials, validated and indexed by month."""

    frame: pd.DataFrame

    @property
    def months(self) -> int:
        return len(self.frame)

    @property
    def revenue(self) -> pd.Series:
        return self.frame["revenue"]

    @property
    def ending_cash(self) -> float:
        return float(self.frame["cash_balance"].iloc[-1])

    @property
    def last_month(self) -> str:
        return str(self.frame["month"].iloc[-1])

    def avg_aov(self, window: int = 3) -> float:
        """Average order value over the trailing `window` months."""
        tail = self.frame.tail(window)
        return float(tail["revenue"].sum() / tail["orders"].sum())

    def ratio_of_revenue(self, column: str, window: int = 6) -> float:
        """Trailing average of a cost line expressed as a fraction of revenue."""
        tail = self.frame.tail(window)
        return float(tail[column].sum() / tail["revenue"].sum())

    def trailing_mean(self, column: str, window: int = 6) -> float:
        return float(self.frame[column].tail(window).mean())

    def shipping_per_order(self, window: int = 6) -> float:
        tail = self.frame.tail(window)
        return float(tail["shipping"].sum() / tail["orders"].sum())


def load_history(csv_path: str | Path = DEFAULT_CSV) -> History:
    """Read the books CSV, validate its shape, and return a `History`."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Books CSV not found: {path}")

    frame = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"Books CSV missing columns: {missing}")
    if len(frame) < 12:
        raise ValueError(
            f"Need at least 12 months to model seasonality; got {len(frame)}"
        )

    frame = frame.reset_index(drop=True)
    # Numeric coercion so a stray string in the CSV fails loudly here, not deep in
    # the model.
    for col in REQUIRED_COLUMNS[1:]:
        frame[col] = pd.to_numeric(frame[col])
    return History(frame=frame)
