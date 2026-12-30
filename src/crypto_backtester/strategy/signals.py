"""Attribue un score à chaque actif pour établir un classement."""

from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtester.market_data import MarketData
from crypto_backtester.utils import check_integer, register

SIGNALS = {}


class Signal(ABC):
    """Définit la méthode commune à tous les signaux."""

    lookback = 0              # Nombre de jours nécessaires au calcul.
    needs_market_cap = False  # Le signal a-t-il besoin des capitalisations ?

    @abstractmethod
    def generate_signals(self, data: MarketData) -> pd.Series:
        """Un score élevé donne la priorité à l’actif."""


@register(SIGNALS, "market_cap")
class MarketCapSignal(Signal):
    """Privilégie les plus grandes capitalisations."""

    needs_market_cap = True

    def generate_signals(self, data):
        return data.last_market_caps()


@register(SIGNALS, "momentum")
class MomentumSignal(Signal):
    """Classe les actifs selon leur rendement sur la période choisie."""

    def __init__(self, lookback: int):
        check_integer("lookback", lookback, minimum=1)
        self.lookback = lookback

    def generate_signals(self, data):
        # Le rendement compare deux clôtures séparées par la durée choisie.
        return data.prices.iloc[-1] / data.prices.iloc[-1 - self.lookback] - 1


@register(SIGNALS, "low_volatility")
class LowVolatilitySignal(Signal):
    """Privilégie les actifs dont les rendements varient le moins."""

    def __init__(self, lookback: int):
        check_integer("lookback", lookback, minimum=2)
        self.lookback = lookback

    def generate_signals(self, data):
        return -data.volatilities(self.lookback)  # Le signe négatif place les faibles volatilités en tête.


@register(SIGNALS, "moving_average")
class MovingAverageSignal(Signal):
    """Compare la moyenne mobile courte à la moyenne longue."""

    def __init__(self, short_window: int, long_window: int):
        check_integer("short_window", short_window, minimum=1)
        check_integer("long_window", long_window, minimum=short_window + 1)
        self.short_window = short_window
        self.lookback = long_window

    def generate_signals(self, data):
        short_average = data.prices.iloc[-self.short_window:].mean()
        long_average = data.prices.iloc[-self.lookback:].mean()
        return short_average / long_average - 1


if __name__ == "__main__":
    demo_prices = pd.DataFrame({"BTC": [100.0, 105.0, 110.0], "ETH": [100.0, 90.0, 120.0]})
    print(MomentumSignal(lookback=2).generate_signals(MarketData(demo_prices)))  # Rendements attendus de 10 % pour BTC et 20 % pour ETH.
