"""Compare les indicateurs à des calculs simples."""

import math

import pytest

from crypto_backtester.analytics import (
    annualised_return,
    annualised_vol,
    max_drawdown,
    sharpe_ratio,
    simple_returns,
    total_return,
)


def test_returns():
    assert simple_returns([100, 110, 99]) == pytest.approx([0.10, -0.10])
    assert total_return([100, 110, 99]) == pytest.approx(-0.01)


def test_annualised_return_over_half_a_year_is_compounded():
    prices = [100, 105, 110]  # Deux périodes écoulées sur quatre par an.
    assert annualised_return(prices, periods_per_year=4) == pytest.approx(0.21)


def test_annualised_vol_uses_the_square_root_of_time():
    assert annualised_vol([0.01, -0.01], periods_per_year=100) == pytest.approx(0.01 * math.sqrt(2) * 10)


def test_max_drawdown_is_a_positive_fraction():
    assert max_drawdown([100, 120, 90, 110]) == pytest.approx(0.25)


def test_sharpe_ratio_uses_the_risk_free_rate():
    assert sharpe_ratio(0.12, 0.20, risk_free_rate=0.02) == pytest.approx(0.5)


def test_sharpe_ratio_is_nan_without_volatility():
    assert math.isnan(sharpe_ratio(0.12, 0, risk_free_rate=0))


def test_sharpe_uses_effective_risk_free_rate():
    # Un taux de 21 % sur deux périodes correspond à 10 % par période.
    assert sharpe_ratio(0.12, 0.20, 0.21, 2) == pytest.approx(0.10 * math.sqrt(2))
