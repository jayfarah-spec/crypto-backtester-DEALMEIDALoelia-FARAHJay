"""Relit les données locales sans connexion."""

from pathlib import Path

import pandas as pd

from crypto_backtester.config import COINS_FILE, LISTINGS_FILE, MARKET_CAPS_FILE, PRICES_FILE
from crypto_backtester.exceptions import MissingDataError
from crypto_backtester.market_data.csv_io import read_coin_ids, read_table
from crypto_backtester.market_data.data_source import DATA_SOURCES, DataSource
from crypto_backtester.utils import register


@register(DATA_SOURCES, "csv")
class CsvDataSource(DataSource):
    """Vérifie les symboles si le fichier de correspondance existe."""

    def __init__(self, folder: str):
        self.folder = Path(folder)

    def load_prices(self, tickers, start, end):
        mapping = self.folder / COINS_FILE
        if mapping.exists():
            known = read_coin_ids(mapping)
            unknown = [symbol for symbol in tickers if symbol not in known]
            if unknown:
                raise MissingDataError(f"No CoinGecko identifier in {mapping} for {unknown}")
        return self._load_table(PRICES_FILE, tickers, start, end)

    def load_market_caps(self, tickers, start, end):
        return self._load_table(MARKET_CAPS_FILE, tickers, start, end)

    def load_theme_tickers(self, theme):
        # Ce choix est réservé aux études rétrospectives explicites.
        history = self.load_theme_history(theme)
        return history[max(history)]

    def _load_table(self, filename, tickers, start, end):
        path = self.folder / filename
        table = read_table(path)
        missing = [ticker for ticker in tickers if ticker not in table.columns]
        if missing:
            raise MissingDataError(f"{path} has no column for {missing}")
        daily = table[tickers].reindex(pd.date_range(start, end, name="date"))
        if filename == PRICES_FILE:
            # Une série vide sur la période peut correspondre à une cotation plus tardive.
            # Aucun prix futur ne sert à calculer les poids.
            for symbol in daily.columns[daily.iloc[0].isna()]:
                first = table[symbol].first_valid_index()
                if first is None:
                    # Une date confirmée par Binance suffit pour justifier l’absence de cours.
                    if self._listed_after(symbol, end):
                        continue
                    raise MissingDataError(f"Aucun cours de {symbol} dans {path}")
                if first < start:
                    raise MissingDataError(f"Missing price for {symbol} on {start.date()} in {path}")
        return daily

    def _listed_after(self, symbol, end):
        """Une réponse vide, sans preuve de cotation tardive, reste une erreur."""
        path = self.folder / LISTINGS_FILE
        if not path.exists():
            return False
        dates = read_table(path, ["ticker", "date"])
        matches = dates.loc[dates["ticker"] == symbol, "date"]
        if len(matches) != 1:
            return False
        try:
            return pd.to_datetime(matches.iloc[0], format="%Y-%m-%d") > end
        except ValueError as error:
            raise MissingDataError(f"Date de cotation invalide pour {symbol}") from error
