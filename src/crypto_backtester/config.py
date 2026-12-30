"""Définit les constantes du projet et vérifie les paramètres."""

import math
from copy import deepcopy
from datetime import date
from dataclasses import dataclass

import pandas as pd

from crypto_backtester.exceptions import ConfigError
from crypto_backtester.utils import check_integer, check_keys

DAYS_PER_YEAR = 365  # Les cryptomonnaies se négocient tous les jours.
QUOTE_CURRENCY = "USDT"

# Chaque fréquence correspond à un code de période de pandas.
REBALANCING_FREQUENCIES = {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q"}

# Les deux sources partagent les mêmes noms de fichiers.
LISTINGS_FILE = "listings.csv"
PRICES_FILE = "prices.csv"
MARKET_CAPS_FILE = "market_caps.csv"
COINS_FILE = "coins.csv"
THEMES_FILE = "themes.csv"
THEME_LIST_FILE = "theme_list.csv"

# Sans clé, on espace les appels à CoinGecko.
COIN_GECKO_PAUSE = 13
COIN_GECKO_HISTORY_DAYS = 365
API_ATTEMPTS = 3
API_RETRY_WAIT = 60


@dataclass(frozen=True)
class BacktestConfig:
    """Conserve une copie des paramètres pour isoler chaque simulation."""

    start_date: pd.Timestamp
    end_date: pd.Timestamp
    universe: dict
    strategy: dict
    rebalancing: str
    data: dict
    initial_value: float = 100
    min_history_days: int = 90
    risk_free_rate: float = 0.0
    fee_rate: float = 0.0
    missing_market_cap: str = "raise"

    def __post_init__(self):
        if pd.isna(self.start_date) or pd.isna(self.end_date):
            raise ConfigError("start_date and end_date cannot be empty")
        # Il faut deux rendements pour calculer l’écart-type.
        if (self.end_date - self.start_date).days < 2:
            raise ConfigError("end_date must be at least 2 days after start_date")
        # La clôture du jour n’est pas encore connue.
        if self.end_date >= pd.Timestamp.now(tz="UTC").tz_localize(None).normalize():
            raise ConfigError("end_date must be before today")
        if not isinstance(self.rebalancing, str) or self.rebalancing not in REBALANCING_FREQUENCIES:
            raise ConfigError(f"rebalancing must be one of {list(REBALANCING_FREQUENCIES)}")
        if self.missing_market_cap not in ("raise", "exclude"):
            raise ConfigError("missing_market_cap must be 'raise' or 'exclude'")
        for key in ("initial_value", "risk_free_rate", "fee_rate"):
            value = getattr(self, key)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ConfigError(f"{key} must be a finite number")
        if self.initial_value <= 0:
            raise ConfigError("initial_value must be a positive number")
        # Vendre puis tout racheter peut coûter deux fois le taux de frais.
        if not 0 <= self.fee_rate < 0.5:
            raise ConfigError("fee_rate must be between 0 and 0.5 (0.001 means 0.1%)")
        if self.risk_free_rate <= -1:
            raise ConfigError("risk_free_rate must be above -100%")
        check_integer("min_history_days", self.min_history_days, minimum=0)
        check_keys("universe", self.universe, set(), {"tickers", "theme", "exclude", "membership"})
        if ("tickers" in self.universe) == ("theme" in self.universe):
            raise ConfigError("universe needs either 'tickers' or 'theme'")
        if "membership" in self.universe:
            if "theme" not in self.universe or self.universe["membership"] not in ("historical", "snapshot"):
                raise ConfigError("Pour un thème, choisir historical ou snapshot.")
        theme = self.universe.get("theme")
        if "theme" in self.universe and (not isinstance(theme, str) or not theme.strip()):
            raise ConfigError("universe: 'theme' must be one CoinGecko identifier")
        for key in ("tickers", "exclude"):
            tickers = self.universe.get(key, [])
            # Un doublon compterait deux fois le même actif.
            if not isinstance(tickers, list) or any(not isinstance(t, str) or not t.strip() for t in tickers):
                raise ConfigError(f"universe: {key!r} must be a list of symbols")
            if len(set(tickers)) < len(tickers):
                raise ConfigError(f"universe: {key!r} must be a list without duplicates")

    @classmethod
    def from_dict(cls, params: dict) -> "BacktestConfig":
        """Vérifie les dates et copie les paramètres fournis."""
        if not isinstance(params, dict):
            raise ConfigError("Expected a configuration dictionary")
        try:
            values = deepcopy(params)
            for key in ("start_date", "end_date"):
                text = values[key]
                parsed = date.fromisoformat(text)
                if text != parsed.isoformat():
                    raise ConfigError(f"{key} must be YYYY-MM-DD")
                values[key] = pd.Timestamp(parsed)
            return cls(**values)
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ConfigError(f"Invalid configuration: {error}") from error
