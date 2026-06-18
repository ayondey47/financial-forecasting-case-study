"""Financial forecasting engine for the Harbor & Vine Coffee Co. case study.

Pure, explainable forecasting (trend + multiplicative seasonality) and a driver-
based P&L / cash projection. No black-box libraries -- every number traces back
to an assumption a client can question.
"""

from .data import History, load_history
from .model import RevenueModel, seasonal_indices
from .scenarios import SCENARIOS, Scenario, project, project_all

__all__ = [
    "History",
    "load_history",
    "RevenueModel",
    "seasonal_indices",
    "Scenario",
    "SCENARIOS",
    "project",
    "project_all",
]
