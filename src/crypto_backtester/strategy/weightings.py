"""Répartit tout le capital entre les actifs sélectionnés."""

from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtester.exceptions import MissingDataError
from crypto_backtester.market_data import MarketData
from crypto_backtester.utils import check_integer, register

WEIGHTINGS = {}


class Weighting(ABC):
    """Définit la méthode commune aux pondérations."""

    lookback = 0              # Nombre de jours nécessaires au calcul.
    needs_market_cap = False  # La pondération utilise-t-elle les capitalisations ?

    @abstractmethod
    def compute_weights(self, data: MarketData) -> pd.Series:
        """Calcule un poids par actif, pour un total de 100 %."""


@register(WEIGHTINGS, "equal")
class EqualWeighting(Weighting):
    """Donne la même part à chaque actif."""

    def compute_weights(self, data):
        tickers = data.prices.columns
        return pd.Series(1 / len(tickers), index=tickers)


@register(WEIGHTINGS, "market_cap")
class MarketCapWeighting(Weighting):
    """Répartit le capital au prorata des capitalisations."""

    needs_market_cap = True

    def compute_weights(self, data):
        market_caps = data.last_market_caps()
        return market_caps / market_caps.sum()


@register(WEIGHTINGS, "inverse_volatility")
class InverseVolatilityWeighting(Weighting):
    """Accorde plus de poids aux actifs les moins volatils."""

    def __init__(self, lookback: int):
        check_integer("lookback", lookback, minimum=2)
        self.lookback = lookback

    def compute_weights(self, data):
        volatilities = data.volatilities(self.lookback)
        if (volatilities == 0).any():
            raise MissingDataError(f"The price never moves for {volatilities.index[volatilities == 0].tolist()}")
        # On normalise les inverses pour investir exactement 100 % du capital.
        inverse = 1 / volatilities
        return inverse / inverse.sum()


if __name__ == "__main__":
    demo_prices = pd.DataFrame({"BTC": [100.0, 101.0, 100.0], "ETH": [100.0, 110.0, 100.0]})
    print(InverseVolatilityWeighting(lookback=2).compute_weights(MarketData(demo_prices)))
