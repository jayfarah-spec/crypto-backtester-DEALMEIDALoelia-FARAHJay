"""Regroupe les observations connues au moment de la décision."""

import math
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class MarketData:
    """Stocke les prix et, si la stratégie en a besoin, les capitalisations."""

    prices: pd.DataFrame
    market_caps: pd.DataFrame | None = None

    def until(self, date: pd.Timestamp) -> "MarketData":
        """Masque toutes les observations postérieures à la date choisie."""
        market_caps = None if self.market_caps is None else self.market_caps.loc[:date]
        return MarketData(self.prices.loc[:date], market_caps)

    def restrict_to(self, tickers: list[str]) -> "MarketData":
        """Ne garde que les actifs demandés."""
        market_caps = None if self.market_caps is None else self.market_caps[tickers]
        return MarketData(self.prices[tickers], market_caps)

    def eligibility(self, min_history_days: int) -> pd.Series:
        """Indique le motif d’exclusion. Une chaîne vide signifie que l’actif est admis."""
        # Pour obtenir 90 rendements, il faut 91 cours de clôture.
        window = self.prices.tail(min_history_days + 1)
        reasons = pd.Series("", index=self.prices.columns, dtype="string")
        ready = window.notna().all() & (len(window) == min_history_days + 1)
        reasons.loc[~ready] = "insufficient_history"
        if self.market_caps is not None:
            caps = self.last_market_caps()
            usable = (caps > 0) & (caps < math.inf)
            reasons.loc[ready & ~usable] = "missing_market_cap"
        return reasons

    def eligible_tickers(self, min_history_days: int) -> list[str]:
        """Liste les symboles qui respectent les conditions d’entrée."""
        reasons = self.eligibility(min_history_days)
        return reasons.index[reasons == ""].tolist()

    def last_market_caps(self) -> pd.Series:
        """Lit les capitalisations à la dernière date connue."""
        return self.market_caps.iloc[-1]

    def volatilities(self, lookback: int) -> pd.Series:
        """Mesure la dispersion des rendements sur la fenêtre demandée."""
        window = self.prices.iloc[-(lookback + 1):]
        return window.pct_change(fill_method=None).std()
