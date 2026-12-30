"""Calcule les indicateurs directement à partir de listes de valeurs."""

import math
import statistics


def simple_returns(prices: list[float]) -> list[float]:
    """Calcule la variation entre deux observations successives."""
    return [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]


def total_return(prices: list[float]) -> float:
    """Mesure le gain ou la perte sur toute la période."""
    return prices[-1] / prices[0] - 1


def annualised_return(prices: list[float], periods_per_year: int) -> float:
    """Calcule le taux annuel constant qui donnerait la même valeur finale."""
    return (prices[-1] / prices[0]) ** (periods_per_year / (len(prices) - 1)) - 1


def annualised_vol(daily_values: list[float], periods_per_year: int) -> float:
    """Annualise l’écart-type des rendements observés."""
    return statistics.stdev(daily_values) * math.sqrt(periods_per_year)


def sharpe_ratio(mean_return: float, volatility: float, risk_free_rate: float,
                 periods_per_year: int = 1) -> float:
    """Calcule le Sharpe à partir de la moyenne arithmétique des rendements."""
    if volatility == 0:
        return math.nan
    # On ramène le taux annuel à la même durée que chaque rendement.
    periodic_rate = math.expm1(math.log1p(risk_free_rate) / periods_per_year)
    return (mean_return - periodic_rate) / volatility * math.sqrt(periods_per_year)


def max_drawdown(prices: list[float]) -> float:
    """Mesure la plus forte baisse depuis un sommet. La perte est exprimée en valeur positive."""
    peak, worst = prices[0], 0.0
    for p in prices:
        peak = max(peak, p)
        worst = max(worst, (peak - p) / peak)
    return worst


if __name__ == "__main__":
    print(f"Résultat attendu 25 %, résultat obtenu {max_drawdown([100, 120, 90, 110]):.1%}")
