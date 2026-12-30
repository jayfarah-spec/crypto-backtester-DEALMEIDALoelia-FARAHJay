"""Définit les méthodes communes aux sources de données."""

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

from crypto_backtester.config import THEMES_FILE
from crypto_backtester.exceptions import MissingDataError
from crypto_backtester.market_data.csv_io import read_table

DATA_SOURCES = {}


class DataSource(ABC):
    """Fournit les prix, les capitalisations et les membres d’un thème."""

    folder: Path

    def load_theme_history(self, theme: str) -> dict[pd.Timestamp, list[str]]:
        """Relit les compositions archivées sans consulter la liste actuelle."""
        path = self.folder / THEMES_FILE
        rows = read_table(path, ["date", "theme", "ticker"])
        rows = rows.loc[rows["theme"] == theme].copy()
        try:
            rows["date"] = pd.to_datetime(rows["date"], format="%Y-%m-%d")
        except (ValueError, TypeError) as error:
            raise MissingDataError(f"Date de composition invalide dans {path}") from error
        if rows.empty or rows["date"].isna().any() or rows.duplicated().any():
            raise MissingDataError(f"Composition absente ou répétée pour {theme} dans {path}")
        return rows.groupby("date")["ticker"].apply(list).to_dict()

    def check_market_cap_start(self, start: pd.Timestamp) -> None:
        """Vérifie la profondeur de l’historique si la source impose une limite."""

    @abstractmethod
    def load_prices(self, tickers: list[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        """Renvoie les clôtures en USDT, dates de début et de fin comprises."""

    @abstractmethod
    def load_market_caps(self, tickers: list[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        """Renvoie les capitalisations quotidiennes en dollars."""

    @abstractmethod
    def load_theme_tickers(self, theme: str) -> list[str]:
        """Liste les membres du thème cotés en USDT sur Binance."""
