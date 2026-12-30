"""Teste les règles du portefeuille sur des cas calculables à la main."""

from unittest.mock import patch

import pandas as pd
import pytest

from crypto_backtester import run_backtest
from crypto_backtester.analytics import plot_track_records
from crypto_backtester.exceptions import ConstraintError, MissingDataError
from crypto_backtester.strategy import CONSTRAINTS, WEIGHTINGS, Constraint, Weighting
from crypto_backtester.utils import register

DATES = pd.date_range("2026-01-30", periods=3, name="date")


@pytest.fixture
def two_assets(tmp_path):
    """Le cours de A double le dernier jour et celui de B reste stable."""
    prices = pd.DataFrame({"A": [100., 100., 200.], "B": [100., 100., 100.]}, index=DATES)
    # Le premier ordre a besoin des prix de la veille.
    prices.loc[DATES[0] - pd.Timedelta(days=1)] = [100., 100.]
    prices.sort_index().to_csv(tmp_path / "prices.csv")
    return {
        "start_date": "2026-01-30", "end_date": "2026-02-01",
        "universe": {"tickers": ["A", "B"]},
        "strategy": {"filters": [], "weighting": {"name": "equal"}},
        "rebalancing": "monthly", "min_history_days": 0,
        "data": {"name": "csv", "folder": str(tmp_path)},
    }


def test_value_without_fees(two_assets):
    result = run_backtest(two_assets)
    assert result.track_record.tolist() == pytest.approx([100, 100, 150])
    assert result.effective_weights.sum(axis=1).tolist() == pytest.approx([1, 1, 1])


def test_final_trade_reduces_the_recorded_value(two_assets):
    # Le premier achat laisse 99. La hausse de A porte le capital à 148,50.
    # Le rééquilibrage coûte 0,495, même s’il intervient le dernier jour.
    result = run_backtest({**two_assets, "fee_rate": 0.01})
    assert result.target_weights.index.tolist() == [DATES[0], DATES[-1]]
    assert result.track_record.tolist() == pytest.approx([100, 99, 148.005])
    assert result.metrics["total_return"] == pytest.approx(0.48005)


def test_future_market_cap_cannot_change_past_decisions(two_assets, tmp_path):
    two_assets["strategy"] = {
        "filters": [{"signal": {"name": "market_cap"}, "top_n": 1}],
        "weighting": {"name": "equal"},
    }
    caps = pd.DataFrame({"A": 9., "B": 1.}, index=pd.date_range("2026-01-29", periods=4, name="date"))
    caps.to_csv(tmp_path / "market_caps.csv")
    before = run_backtest(two_assets)
    caps.loc[DATES[-1], "B"] = 20.
    caps.to_csv(tmp_path / "market_caps.csv")
    # Une capitalisation publiée le jour de l’ordre arrive trop tard.
    pd.testing.assert_frame_equal(before.target_weights, run_backtest(two_assets).target_weights)
    caps.loc[DATES[-2], "B"] = 20.
    caps.to_csv(tmp_path / "market_caps.csv")
    after = run_backtest(two_assets)
    assert before.target_weights.loc[DATES[0], "A"] == after.target_weights.loc[DATES[0], "A"] == 1
    assert before.target_weights.loc[DATES[-1], "A"] == 1
    assert after.target_weights.loc[DATES[-1], "B"] == 1
    # La hausse de A profite aux anciennes positions avant la vente.
    pd.testing.assert_series_equal(before.track_record, after.track_record)


@pytest.mark.parametrize("price", [0.0, -10.0, float("inf"), float("nan")])
def test_bad_quote_after_first_price(two_assets, tmp_path, price):
    prices = pd.read_csv(tmp_path / "prices.csv", index_col="date", parse_dates=True)
    prices.loc[DATES[1], "A"] = price
    prices.to_csv(tmp_path / "prices.csv")
    with pytest.raises(MissingDataError, match="A.*2026-01-31"):
        run_backtest(two_assets)


@pytest.mark.parametrize("values", [(1.2, -0.2), (0.6, 0.6), (0.5, float("nan")), (1., float("inf"))])
def test_new_weighting_cannot_break_the_contract(two_assets, values):
    with patch.dict(WEIGHTINGS):
        @register(WEIGHTINGS, "bad_weights")
        class BadWeighting(Weighting):
            def compute_weights(self, data):
                return pd.Series(values, index=data.prices.columns)

        two_assets["strategy"]["weighting"] = {"name": "bad_weights"}
        with pytest.raises(ConstraintError):
            run_backtest(two_assets)


def test_new_constraint_is_checked_too(two_assets):
    with patch.dict(CONSTRAINTS):
        @register(CONSTRAINTS, "unknown_ticker")
        class UnknownTicker(Constraint):
            def apply(self, weights):
                return weights.rename(index={"A": "UNKNOWN"})

        two_assets["strategy"]["constraints"] = [{"name": "unknown_ticker"}]
        with pytest.raises(ConstraintError, match="outside"):
            run_backtest(two_assets)


@pytest.mark.parametrize("benchmarks", [[], ["unique"]])
def test_one_curve_is_enough_to_plot(tmp_path, benchmarks):
    frame = pd.DataFrame({"unique": [100., 99., 102.]}, index=DATES)
    output = tmp_path / "chart.png"
    plot_track_records(frame, benchmarks, output)
    assert output.stat().st_size > 0
