"""Suit les quantités détenues et leur valeur au fil du temps."""

import pandas as pd

from crypto_backtester.exceptions import MissingDataError


class Portfolio:
    """Les quantités restent fixes entre deux rééquilibrages."""

    def __init__(self, aum: float, fee_rate: float = 0.0):
        self._initial_value = aum
        self.aum = aum
        self.fee_rate = fee_rate                  # Un taux de 0,001 correspond à 0,1 % par achat ou vente.
        self.quantities = pd.Series(dtype=float)  # Quantité détenue par actif.
        self.historical_aum = {}                  # Valeur du portefeuille par date.
        self.historical_target_weights = {}       # Poids visés à chaque rééquilibrage.
        self.historical_weights = {}              # Poids observés après les variations de prix.

    def rebalance_portfolio(self, date: pd.Timestamp, weights: pd.Series, prices: pd.Series) -> None:
        """Déduit les frais et calcule les quantités achetées à la clôture."""
        held_values = self.quantities * prices.loc[self.quantities.index]
        # Un actif vendu ou nouvellement acheté a une valeur nulle d’un côté de l’opération.
        traded = (self.aum * weights).sub(held_values, fill_value=0).abs().sum()
        fees = self.fee_rate * traded
        self.aum -= fees
        invested = weights[weights > 0]
        self.quantities = self.aum * invested / prices.loc[invested.index]
        self.historical_target_weights[date] = weights.copy()

    def update_aum(self, date: pd.Timestamp, prices: pd.Series) -> None:
        """Valorise les quantités détenues aux cours de clôture."""
        held_prices = prices.loc[self.quantities.index]
        if held_prices.isna().any():
            missing = held_prices.index[held_prices.isna()].tolist()
            raise MissingDataError(f"No price on {date.date()} for {missing}, held in the portfolio")
        self.aum = (self.quantities * held_prices).sum()

    def record(self, date: pd.Timestamp, prices: pd.Series) -> None:
        """Enregistre la valeur totale et les poids réels du jour."""
        # La première valeur correspond au capital avant les achats.
        # Les frais initiaux apparaissent donc dans le premier rendement.
        self.historical_aum[date] = self.aum if self.historical_aum else self._initial_value
        held_values = self.quantities * prices.loc[self.quantities.index]
        self.historical_weights[date] = held_values / held_values.sum()


if __name__ == "__main__":
    day, demo_prices = pd.Timestamp("2026-01-01"), pd.Series({"BTC": 50.0, "ETH": 10.0})
    portfolio = Portfolio(aum=100)
    portfolio.rebalance_portfolio(day, pd.Series({"BTC": 0.5, "ETH": 0.5}), demo_prices)
    print(portfolio.quantities)  # On obtient 1 BTC et 5 ETH.
