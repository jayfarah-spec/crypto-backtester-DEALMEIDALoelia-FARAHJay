"""Données simples partagées entre les tests."""

import pandas as pd
import pytest


@pytest.fixture
def data_folder(tmp_path):
    """Simule 40 jours de cotation. LATE apparaît le 21 janvier."""
    dates = pd.date_range("2026-01-01", periods=40, name="date")
    prices = pd.DataFrame({
        "UP": [100 + day for day in range(40)],
        "DOWN": [100 - day for day in range(40)],
        "WAVE": [100 + 5 * (day % 2) for day in range(40)],
        "LATE": [None] * 20 + [100 + 10 * day for day in range(20)],
    }, index=dates, dtype=float)
    market_caps = pd.DataFrame({"UP": 500.0, "DOWN": 300.0, "WAVE": 200.0, "LATE": 100.0}, index=dates[5:])
    prices.to_csv(tmp_path / "prices.csv")
    market_caps.to_csv(tmp_path / "market_caps.csv")
    pd.DataFrame({"date": "2026-01-01", "theme": ["demo", "demo"], "ticker": ["UP", "WAVE"]}).to_csv(tmp_path / "themes.csv", index=False)
    return tmp_path


@pytest.fixture
def params(data_folder):
    """Chaque test peut adapter cette configuration de départ."""
    return {
        "start_date": "2026-01-11",
        "end_date": "2026-02-09",
        "universe": {"tickers": ["UP", "DOWN", "WAVE", "LATE"]},
        "strategy": {
            "filters": [{"signal": {"name": "momentum", "lookback": 5}, "top_n": 2}],
            "weighting": {"name": "equal"},
        },
        "rebalancing": "weekly",
        "min_history_days": 5,
        "data": {"name": "csv", "folder": str(data_folder)},
    }
