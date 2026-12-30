"""Teste séparément la sélection, la pondération et les plafonds."""

import pandas as pd
import pytest

from crypto_backtester.exceptions import ConfigError, ConstraintError, MissingDataError
from crypto_backtester.market_data import MarketData
from crypto_backtester.strategy import Strategy
from crypto_backtester.strategy.constraints import MaxWeight
from crypto_backtester.strategy.signals import LowVolatilitySignal, MomentumSignal, MovingAverageSignal
from crypto_backtester.strategy.weightings import EqualWeighting, InverseVolatilityWeighting, MarketCapWeighting

DATES = pd.date_range("2026-01-01", periods=3)
PRICES = pd.DataFrame({"A": [100.0, 110.0, 100.0], "B": [100.0, 101.0, 103.0], "C": [100.0, 95.0, 101.0]}, index=DATES)
MARKET_CAPS = pd.DataFrame({"A": [1.0, 1.0, 6.0], "B": [9.0, 9.0, 3.0], "C": [5.0, 5.0, 1.0]}, index=DATES)


def test_momentum_is_the_return_over_the_lookback():
    signals = MomentumSignal(lookback=2).generate_signals(MarketData(PRICES))
    assert signals.to_dict() == pytest.approx({"A": 0.0, "B": 0.03, "C": 0.01})


def test_moving_average_compares_the_short_and_the_long_averages():
    signals = MovingAverageSignal(short_window=1, long_window=3).generate_signals(MarketData(PRICES))
    assert signals["A"] == pytest.approx(100 / (310 / 3) - 1)


def test_low_volatility_gives_the_best_score_to_the_calmest_asset():
    assert LowVolatilitySignal(lookback=2).generate_signals(MarketData(PRICES)).idxmax() == "B"


def test_weightings():
    data = MarketData(PRICES, MARKET_CAPS)
    assert EqualWeighting().compute_weights(data).to_dict() == pytest.approx({"A": 1/3, "B": 1/3, "C": 1/3})
    assert MarketCapWeighting().compute_weights(data).to_dict() == pytest.approx({"A": 0.6, "B": 0.3, "C": 0.1})
    inverse_volatility = InverseVolatilityWeighting(lookback=2).compute_weights(data)
    assert inverse_volatility.idxmax() == "B"
    assert inverse_volatility.sum() == pytest.approx(1)


def test_inverse_volatility_refuses_a_constant_price():
    with pytest.raises(MissingDataError):
        InverseVolatilityWeighting(lookback=2).compute_weights(MarketData(PRICES.assign(A=100.0)))


def test_missing_market_cap_is_not_a_zero():
    data = MarketData(PRICES, MARKET_CAPS.assign(B=None, C=0.0))
    assert data.eligible_tickers(min_history_days=2) == ["A"]
    assert MarketData(PRICES).eligible_tickers(min_history_days=2) == ["A", "B", "C"]  # On n’a pas besoin des capitalisations.


def test_max_weight_redistributes_until_every_weight_is_allowed():
    weights = pd.Series({"A": 0.50, "B": 0.30, "C": 0.12, "D": 0.08})
    # B ne dépasse le plafond qu’après la première redistribution.
    assert MaxWeight(0.35).apply(weights).to_dict() == pytest.approx({"A": 0.35, "B": 0.35, "C": 0.18, "D": 0.12})


def test_max_weight_does_not_change_allowed_weights():
    weights = pd.Series({"A": 0.6, "B": 0.4})
    assert MaxWeight(0.6).apply(weights).to_dict() == pytest.approx({"A": 0.6, "B": 0.4})


def test_impossible_max_weight():
    with pytest.raises(ConstraintError):
        MaxWeight(0.30).apply(pd.Series({"A": 0.5, "B": 0.3, "C": 0.2}))
    with pytest.raises(ConfigError):
        MaxWeight(1.5)


def test_strategy_selects_weights_and_constrains():
    strategy = Strategy.from_config({
        "filters": [{"signal": {"name": "market_cap"}, "top_n": 2}],
        "weighting": {"name": "market_cap"},
        "constraints": [{"name": "max_weight", "max_weight": 0.6}],
    })
    weights = strategy.compute_weights(MarketData(PRICES, MARKET_CAPS))
    assert weights.to_dict() == pytest.approx({"A": 0.6, "B": 0.4})  # Avant le plafond, les poids sont de deux tiers et un tiers.
    assert strategy.needs_market_cap


def test_filters_are_applied_in_order():
    """On sélectionne les deux plus grandes capitalisations, puis le meilleur rendement."""
    strategy = Strategy.from_config({
        "filters": [
            {"signal": {"name": "market_cap"}, "top_n": 2},
            {"signal": {"name": "momentum", "lookback": 2}, "top_n": 1},
        ],
        "weighting": {"name": "equal"},
    })
    assert strategy.compute_weights(MarketData(PRICES, MARKET_CAPS)).to_dict() == {"B": 1.0}
    assert strategy.lookback == 2
    assert strategy.needs_market_cap


def test_without_filter_the_whole_universe_is_held():
    strategy = Strategy.from_config({"filters": [], "weighting": {"name": "equal"}})
    assert strategy.compute_weights(MarketData(PRICES)).to_dict() == pytest.approx({"A": 1/3, "B": 1/3, "C": 1/3})


def test_zero_weight_does_not_make_an_impossible_cap_feasible():
    with pytest.raises(ConstraintError):
        MaxWeight(0.5).apply(pd.Series({"A": 1.0, "B": 0.0}))
