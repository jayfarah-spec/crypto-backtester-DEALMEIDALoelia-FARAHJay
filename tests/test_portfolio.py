"""Suit les quantités, les poids et les frais après chaque opération."""

import pandas as pd
import pytest

from crypto_backtester.backtest import Portfolio
from crypto_backtester.exceptions import MissingDataError

DATES = pd.date_range("2026-01-01", periods=3)
PRICES = pd.DataFrame({"A": [100.0, 110.0, 121.0], "B": [100.0, 100.0, 90.0]}, index=DATES)


def test_weights_drift_between_two_rebalancings():
    portfolio = Portfolio(aum=100)
    portfolio.rebalance_portfolio(DATES[0], pd.Series({"A": 0.5, "B": 0.5}), PRICES.loc[DATES[0]])
    for date in DATES:
        portfolio.update_aum(date, PRICES.loc[date])
        portfolio.record(date, PRICES.loc[date])
    assert list(portfolio.historical_aum.values()) == pytest.approx([100, 105, 105.5])
    weights_of_a = [weights["A"] for weights in portfolio.historical_weights.values()]
    assert weights_of_a == pytest.approx([0.5, 0.5238, 0.5735], abs=1e-4)


def test_missing_price_of_a_held_asset():
    portfolio = Portfolio(aum=100)
    portfolio.rebalance_portfolio(DATES[0], pd.Series({"A": 1.0}), PRICES.loc[DATES[0]])
    with pytest.raises(MissingDataError, match="2026-01-02.*A"):
        portfolio.update_aum(DATES[1], pd.Series({"A": None, "B": 100.0}, dtype=float))


def test_fees_on_the_first_purchase():
    """Sur 100 investis, il reste 99 après les frais de 1 %."""
    portfolio = Portfolio(aum=100, fee_rate=0.01)
    portfolio.rebalance_portfolio(DATES[0], pd.Series({"A": 1.0}), PRICES.loc[DATES[0]])
    portfolio.update_aum(DATES[0], PRICES.loc[DATES[0]])
    assert portfolio.aum == pytest.approx(99)


def test_fees_are_paid_on_sales_and_purchases():
    """On vend 99 de A puis on achète B. Les frais portent sur 198."""
    portfolio = Portfolio(aum=100, fee_rate=0.01)
    for ticker in ("A", "B"):
        portfolio.rebalance_portfolio(DATES[0], pd.Series({ticker: 1.0}), PRICES.loc[DATES[0]])
        portfolio.update_aum(DATES[0], PRICES.loc[DATES[0]])
    assert portfolio.aum == pytest.approx(99 - 1.98)


def test_no_fee_when_nothing_is_traded():
    portfolio = Portfolio(aum=100, fee_rate=0.01)
    for _ in range(2):  # Le second ordre ne change aucune quantité.
        portfolio.rebalance_portfolio(DATES[0], pd.Series({"A": 1.0}), PRICES.loc[DATES[0]])
        portfolio.update_aum(DATES[0], PRICES.loc[DATES[0]])
    assert portfolio.aum == pytest.approx(99)
