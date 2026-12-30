"""Récupère les cours sur Binance et les données de référence sur CoinGecko."""

import math
import time
from pathlib import Path

import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from pycoingecko import CoinGeckoAPI
from requests.exceptions import RequestException

from crypto_backtester import config
from crypto_backtester.exceptions import ApiError, MarketCapHistoryError, MissingDataError, RateLimitError
from crypto_backtester.market_data.csv_io import read_coin_ids, read_table, save_table
from crypto_backtester.market_data.data_source import DATA_SOURCES, DataSource
from crypto_backtester.utils import register, retry


@register(DATA_SOURCES, "api")
class ApiDataSource(DataSource):
    """Conserve les données reçues dans des fichiers CSV réutilisables."""

    def __init__(self, folder: str):
        self.folder = Path(folder)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise MissingDataError(f"Cannot create data folder {self.folder}") from error
        self._active_pairs = None
        self.coin_gecko_api = CoinGeckoAPI(retries=0)
        self.binance_client = Client(ping=False)  # On attend la première requête avant de contacter Binance.

    def check_market_cap_start(self, start: pd.Timestamp) -> None:
        """Vérifie la période avant de télécharger la liste des actifs."""
        today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
        earliest = today - pd.Timedelta(days=config.COIN_GECKO_HISTORY_DAYS)
        if start < earliest:
            raise MarketCapHistoryError(
                f"CoinGecko limite son historique à 365 jours. Premier signal possible le {earliest.date()} "
                "ou utiliser des fichiers CSV datés."
            )

    def load_prices(self, tickers, start, end):
        """Distingue une cotation tardive d’un historique manquant."""
        columns = []
        for ticker in tickers:
            values = self._fetch_prices(ticker, start, end)
            if values.empty:
                first = self._first_listing(ticker)
                if first <= end:
                    raise MissingDataError(f"Aucun cours reçu pour {ticker} malgré sa cotation.")
                # On garde la date de première cotation, jamais un cours futur.
                self._save_listing(ticker, first)
            columns.append(self._save_column(config.PRICES_FILE, ticker, values, start, end))
        return pd.concat(columns, axis=1)

    @retry(attempts=config.API_ATTEMPTS, wait_seconds=config.API_RETRY_WAIT)
    def _first_listing(self, ticker):
        """Vérifie la première date sur Binance si la période demandée est vide."""
        try:
            rows = self.binance_client.get_klines(
                symbol=ticker + config.QUOTE_CURRENCY, interval=Client.KLINE_INTERVAL_1DAY,
                startTime=0, limit=1)
            if not rows:
                raise MissingDataError(f"Première cotation inconnue pour {ticker}")
            timestamp = rows[0][0]
            if type(timestamp) is not int or timestamp <= 0:
                raise ValueError("Horodatage invalide")
            return pd.Timestamp(timestamp, unit="ms").normalize()
        except (BinanceAPIException, BinanceRequestException, RequestException,
                ValueError, TypeError, IndexError, KeyError, OverflowError) as error:
            raise binance_error(ticker, error) from error

    def _save_listing(self, ticker, first):
        """Permet de reproduire une exclusion même si le fichier de prix est vide pour cet actif."""
        path = self.folder / config.LISTINGS_FILE
        row = pd.DataFrame({"ticker": [ticker], "date": [str(first.date())]})
        if path.exists():
            saved = read_table(path, ["ticker", "date"])
            row = pd.concat([saved[saved["ticker"] != ticker], row])
        save_table(row, path)

    def load_market_caps(self, tickers, start, end):
        coin_ids = self.load_coin_ids()
        missing = [ticker for ticker in tickers if ticker not in coin_ids]
        if missing:
            raise MissingDataError(f"Not listed on Binance against {config.QUOTE_CURRENCY}: {missing}")
        columns = [self._save_column(config.MARKET_CAPS_FILE, ticker, self._fetch_market_caps(coin_ids[ticker]),
                                     start, end) for ticker in tickers]
        return pd.concat(columns, axis=1)

    def load_theme_tickers(self, theme):
        if theme not in self.load_theme_list():
            raise MissingDataError(f"Unknown theme {theme!r}: see {self.folder / config.THEME_LIST_FILE}")
        members = self._fetch_all_pages(self.coin_gecko_api.get_coins_markets,
                                        vs_currency="usd", category=theme, per_page=250)
        # Un même symbole peut désigner deux projets. On compare donc les identifiants.
        member_ids = {required_text(member, "id") for member in members}
        tickers = [ticker for ticker, coin_id in self._current_pairs().items() if coin_id in member_ids]
        if not tickers:
            raise MissingDataError(f"No member of {theme!r} is listed on Binance")
        self._save_theme(theme, tickers)
        return tickers

    def load_theme_list(self) -> list[str]:
        """Récupère les identifiants des catégories de CoinGecko."""
        items = self._call_coin_gecko(self.coin_gecko_api.get_coins_categories_list)
        if not items:
            raise ApiError("CoinGecko returned no categories")
        for item in items:
            required_text(item, "category_id")
        themes = pd.DataFrame(items)
        save_table(themes, self.folder / config.THEME_LIST_FILE)
        return themes["category_id"].tolist()

    def load_coin_ids(self) -> dict[str, str]:
        """Associe chaque symbole coté en USDT à son identifiant CoinGecko."""
        path = self.folder / config.COINS_FILE
        if not path.exists():
            return self._current_pairs()
        return read_coin_ids(path)

    def _current_pairs(self):
        """Actualise les paires une fois par collecte et conserve les anciens identifiants."""
        if self._active_pairs is not None:
            return self._active_pairs
        path = self.folder / config.COINS_FILE
        archive = read_coin_ids(path) if path.exists() else {}
        pairs = self._fetch_all_pages(self.coin_gecko_api.get_exchanges_tickers_by_id,
                                      key="tickers", id="binance")
        active = {}
        for pair in pairs:
            if required_text(pair, "target") != config.QUOTE_CURRENCY:
                continue
            ticker = required_text(pair, "base")
            coin_id = required_text(pair, "coin_id")
            if ticker in archive and archive[ticker] != coin_id:
                raise ApiError(f"Identifiant CoinGecko ambigu pour {ticker}")
            archive[ticker] = active[ticker] = coin_id
        if not active:
            raise MissingDataError("Aucune paire en USDT sur Binance")
        save_table(pd.DataFrame(sorted(archive.items()), columns=["ticker", "coin_id"]), path)
        self._active_pairs = active
        return active

    @retry(attempts=config.API_ATTEMPTS, wait_seconds=config.API_RETRY_WAIT)
    def _fetch_prices(self, ticker, start, end):
        # Inclure toute la dernière journée permet de lire une cotation unique.
        try:
            candles = self.binance_client.get_historical_klines(
                symbol=ticker + config.QUOTE_CURRENCY, interval=Client.KLINE_INTERVAL_1DAY,
                start_str=str(start.date()), end_str=int((end + pd.Timedelta(days=1)).value // 1_000_000) - 1)
        except (BinanceAPIException, BinanceRequestException, RequestException,
                ValueError, TypeError, IndexError, KeyError) as error:
            raise binance_error(ticker, error) from error
        # La première case donne la date en millisecondes et la cinquième le cours de clôture.
        try:
            quotes = {}
            for candle in candles:
                if not isinstance(candle, (list, tuple)):
                    raise ValueError("Invalid candle format")
                timestamp, price = candle[0], float(candle[4])
                if not isinstance(timestamp, int) or not math.isfinite(price) or price <= 0:
                    raise ValueError(f"Bad candle timestamp or price: {timestamp}, {price}")
                if timestamp in quotes:
                    raise ValueError(f"Duplicate candle at {timestamp}")
                quotes[timestamp] = price
            return daily_series(quotes).loc[start:end]
        except (IndexError, KeyError, TypeError, ValueError, OverflowError) as error:
            raise ApiError(f"Invalid Binance candle for {ticker}") from error

    def _fetch_market_caps(self, coin_id):
        market_caps = self._call_coin_gecko(self.coin_gecko_api.get_coin_market_chart_by_id, key="market_caps",
                                            id=coin_id, vs_currency="usd", days=config.COIN_GECKO_HISTORY_DAYS)
        try:
            history = {}
            for timestamp, value in market_caps:
                if not isinstance(timestamp, int):
                    raise ValueError("Invalid market cap date")
                history[timestamp] = float(value) if value is not None else math.nan
            return daily_series(history)
        except (TypeError, ValueError, OverflowError) as error:
            raise ApiError(f"Invalid CoinGecko market caps for {coin_id}") from error

    def _fetch_all_pages(self, method, key=None, **params):
        """Lit les pages successives jusqu’à la première page vide."""
        items, page = [], 1
        previous = None
        while True:
            page_items = self._call_coin_gecko(method, key, page=page, **params)
            if not page_items:
                return items
            if page_items == previous:
                raise ApiError(f"CoinGecko répète la page {page - 1}.")
            previous = page_items
            items += page_items
            page += 1

    @retry(attempts=config.API_ATTEMPTS, wait_seconds=config.API_RETRY_WAIT)
    def _call_coin_gecko(self, method, key=None, **params):
        """Extrait la liste demandée de la réponse de CoinGecko."""
        time.sleep(config.COIN_GECKO_PAUSE)
        try:
            answer = method(**params)
        except (RequestException, ValueError, TypeError, KeyError) as error:
            response = getattr(error, "response", None)
            # La bibliothèque peut masquer le code HTTP dans l’exception initiale.
            if response is None:
                response = getattr(error.__context__, "response", None)
            if getattr(response, "status_code", None) == 429:
                raise RateLimitError(f"CoinGecko call limit reached: {error}") from error
            raise ApiError(f"CoinGecko failed: {error}") from error
        items = answer
        if key is not None:
            items = answer.get(key) if isinstance(answer, dict) else None
        if not isinstance(items, list):
            raise ApiError(f"Unexpected answer from CoinGecko: {answer}")
        return items

    def _save_column(self, filename, ticker, values, start, end):
        """Sauvegarde chaque actif séparément pour conserver les progrès en cas de panne."""
        table = pd.DataFrame({ticker: values}).reindex(pd.date_range(start, end, name="date"))
        path = self.folder / filename
        if path.exists():
            # On complète uniquement les valeurs du même actif à la même date.
            merged = table.combine_first(read_table(path))
            save_table(merged, path, index=True)
            return merged.loc[table.index, [ticker]]
        save_table(table, path, index=True)
        return table

    def _save_theme(self, theme, tickers):
        """Met à jour un thème sans effacer les autres."""
        # Une collecte apporte une observation à sa date réelle, sans réécrire le passé.
        today = str(pd.Timestamp.now(tz="UTC").date())
        members = pd.DataFrame({"date": today, "theme": theme, "ticker": tickers})
        path = self.folder / config.THEMES_FILE
        if path.exists():
            saved = read_table(path, ["date", "theme", "ticker"])
            same = (saved["theme"] == theme) & (saved["date"] == today)
            members = pd.concat([saved[~same], members])
        save_table(members, path)


def binance_error(ticker, error):
    """Seule une limite de débit justifie une nouvelle tentative automatique."""
    if getattr(error, "status_code", None) == 429:
        return RateLimitError(f"Limite Binance atteinte pour {ticker} : {error}")
    return ApiError(f"Erreur Binance pour {ticker} : {error}")


def required_text(record: dict, key: str) -> str:
    """Vérifie les identifiants avant de les enregistrer."""
    value = record.get(key) if isinstance(record, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f"Invalid or missing CoinGecko field {key!r}")
    return value.strip()


def daily_series(values_by_ms: dict[int, float]) -> pd.Series:
    """Garde la première observation de chaque journée en temps universel."""
    series = pd.Series(values_by_ms, dtype=float).sort_index()
    series.index = pd.to_datetime(series.index, unit="ms", utc=True).tz_localize(None).normalize()
    return series[~series.index.duplicated()]
