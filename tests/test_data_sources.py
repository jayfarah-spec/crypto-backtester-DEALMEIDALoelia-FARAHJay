"""Simule les réponses HTTP pour vérifier les deux sources sans connexion."""

import re
import time

import pandas as pd
import pytest
import responses

from crypto_backtester.exceptions import ApiError, MarketCapHistoryError, MissingDataError
from crypto_backtester.market_data import ApiDataSource, CsvDataSource

BINANCE = re.compile(r"https://api\.binance\.com/api/v3/klines.*")
COIN_GECKO = "https://api.coingecko.com/api/v3/"
START, END = pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-03")
DAY_MS = 24 * 3600 * 1000
START_MS = int(START.timestamp() * 1000)


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Évite les pauses et remplace les réponses des services par des exemples."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    with responses.mock:
        yield ApiDataSource(str(tmp_path))


def add_candles(closes):
    candles = [[START_MS + day * DAY_MS, "0", "0", "0", str(close)] for day, close in enumerate(closes)]
    responses.get(BINANCE, json=candles)


def add_pages(path, pages):
    """Simule une réponse par page, suivie d’une page vide."""
    for number, page in enumerate(pages, start=1):
        responses.get(COIN_GECKO + path, json=page,
                      match=[responses.matchers.query_param_matcher({"page": number}, strict_match=False)])


def add_coins():
    """Sur les deux pages, seules les paires en USDT doivent être retenues."""
    pairs = [
        {"tickers": [{"base": "BTC", "target": "USDT", "coin_id": "bitcoin"},
                     {"base": "BTC", "target": "EUR", "coin_id": "bitcoin"}]},
        {"tickers": [{"base": "UNI", "target": "USDT", "coin_id": "uniswap"}]},
        {"tickers": []},
    ]
    add_pages("exchanges/binance/tickers", pairs)


def test_api_prices(api):
    add_candles([10, 11, 12])
    prices = api.load_prices(["BTC"], START, END)
    assert prices["BTC"].tolist() == [10, 11, 12]
    assert prices.index.tolist() == pd.date_range(START, END).tolist()


def test_api_and_csv_give_the_same_tables(api):
    add_candles([10, 11])  # Le dernier cours est absent.
    add_coins()
    responses.get(COIN_GECKO + "coins/bitcoin/market_chart",
                  json={"market_caps": [[START_MS, 500], [START_MS + DAY_MS, 600], [START_MS + DAY_MS + 999, 650]]})
    csv = CsvDataSource(str(api.folder))
    pd.testing.assert_frame_equal(api.load_prices(["BTC"], START, END), csv.load_prices(["BTC"], START, END))
    market_caps = api.load_market_caps(["BTC"], START, END)
    assert market_caps["BTC"].tolist()[:2] == [500, 600]  # On garde le premier point du jour.
    pd.testing.assert_frame_equal(market_caps, csv.load_market_caps(["BTC"], START, END))


def test_api_theme_keeps_the_members_listed_on_binance(api):
    add_coins()
    responses.get(COIN_GECKO + "coins/categories/list", json=[{"category_id": "defi", "name": "DeFi"}])
    add_pages("coins/markets", [[{"id": "uniswap"}], [{"id": "not-on-binance"}], []])
    assert api.load_theme_tickers("defi") == ["UNI"]
    assert CsvDataSource(str(api.folder)).load_theme_tickers("defi") == ["UNI"]


def test_api_unknown_theme(api):
    responses.get(COIN_GECKO + "coins/categories/list", json=[{"category_id": "defi", "name": "DeFi"}])
    with pytest.raises(MissingDataError):
        api.load_theme_tickers("unknown")


def test_api_saves_new_columns_without_losing_the_old_ones(api):
    add_candles([10, 11, 12])
    api.load_prices(["BTC"], START, END)
    api.load_prices(["ETH"], START, END)
    assert CsvDataSource(str(api.folder)).load_prices(["BTC", "ETH"], START, END).notna().all().all()


def test_binance_error(api):
    responses.get(BINANCE, status=400, json={"code": -1121, "msg": "Invalid symbol."})
    with pytest.raises(ApiError, match="Invalid symbol"):
        api.load_prices(["NOPE"], START, END)


def test_coin_gecko_error(api):
    responses.get(COIN_GECKO + "exchanges/binance/tickers", status=429, json={"status": {"error_code": 429}})
    with pytest.raises(ApiError, match="429"):
        api.load_market_caps(["BTC"], START, END)


def test_coin_gecko_is_called_again_only_when_the_call_limit_is_reached(api):
    url = COIN_GECKO + "exchanges/binance/tickers"
    responses.get(url, status=404, json={"error": "not found"})
    with pytest.raises(ApiError):
        api.load_coin_ids()
    assert len(responses.calls) == 1  # Inutile de redemander une page inexistante.
    responses.replace("GET", url, status=429, json={"status": {"error_code": 429}})
    with pytest.raises(ApiError):
        api.load_coin_ids()
    assert len(responses.calls) == 1 + 3


def test_coin_gecko_unexpected_answer(api):
    responses.get(COIN_GECKO + "exchanges/binance/tickers", json={"surprise": 1})
    with pytest.raises(ApiError, match="surprise"):
        api.load_coin_ids()


def test_api_keeps_the_assets_downloaded_before_an_error(api):
    responses.get(re.compile(BINANCE.pattern + "NOPE"), status=400, json={"code": -1121, "msg": "Invalid symbol."})
    add_candles([10, 11, 12])
    with pytest.raises(ApiError):
        api.load_prices(["BTC", "NOPE"], START, END)
    assert CsvDataSource(str(api.folder)).load_prices(["BTC"], START, END)["BTC"].tolist() == [10, 11, 12]


@pytest.mark.parametrize("content", [
    "",
    "day,UP\n2026-01-01,1\n",                      # La colonne des dates manque.
    "date,UP\n2026-01-01,1\n2026-01-01,2\n",       # La même date apparaît deux fois.
    "date,UP\n2026-01-01,hello\n",                 # Le cours contient du texte.
])
def test_csv_badly_written(tmp_path, content):
    (tmp_path / "prices.csv").write_text(content)
    with pytest.raises(MissingDataError, match="prices.csv"):
        CsvDataSource(str(tmp_path)).load_prices(["UP"], START, END)


def test_csv_missing_data(data_folder):
    source = CsvDataSource(str(data_folder))
    with pytest.raises(MissingDataError, match="NOPE"):
        source.load_prices(["UP", "NOPE"], START, END)
    with pytest.raises(MissingDataError):
        source.load_theme_tickers("unknown")
    with pytest.raises(MissingDataError):
        CsvDataSource("no_such_folder").load_prices(["UP"], START, END)


@pytest.mark.parametrize("candle", [[START_MS, "100"], [START_MS, 0, 0, 0, "bad"], [START_MS, 0, 0, 0, 0]])
def test_api_invalid_binance_candle(api, monkeypatch, candle):
    monkeypatch.setattr(api.binance_client, "get_historical_klines", lambda **kw: [candle])
    with pytest.raises(ApiError, match="BTC"):
        api.load_prices(["BTC"], START, END)
    assert not (api.folder / "prices.csv").exists()


def test_api_missing_category_identifier(api):
    responses.get(COIN_GECKO + "coins/categories/list", json=[{"name": "DeFi"}])
    with pytest.raises(ApiError, match="category_id"):
        api.load_theme_list()
    assert not (api.folder / "theme_list.csv").exists()


def test_api_missing_coin_identifier(api):
    add_pages("exchanges/binance/tickers",
              [{"tickers": [{"base": "BTC", "target": "USDT"}]}, {"tickers": []}])
    with pytest.raises(ApiError, match="coin_id"):
        api.load_coin_ids()


def test_api_malformed_cap_entry(api):
    add_coins()
    responses.get(COIN_GECKO + "coins/bitcoin/market_chart", json={"market_caps": [[START_MS]]})
    with pytest.raises(ApiError, match="bitcoin"):
        api.load_market_caps(["BTC"], START, END)


def test_second_download_matches_the_saved_csv(api, monkeypatch):
    days = pd.date_range(START, END, name="date")
    fresh = iter([pd.Series([100., 101., 102.], index=days), pd.Series([99., 100.], index=days[:2])])
    monkeypatch.setattr(api, "_fetch_prices", lambda *args: next(fresh))
    api.load_prices(["A"], START, END)
    live = api.load_prices(["A"], START, END)
    saved = CsvDataSource(str(api.folder)).load_prices(["A"], START, END)
    pd.testing.assert_frame_equal(live, saved, check_freq=False)
    assert live["A"].tolist() == [99, 100, 102]


def test_asset_first_quoted_after_end_is_not_an_unknown_symbol(data_folder):
    source = CsvDataSource(str(data_folder))
    assert source.load_prices(["LATE"], START, END)["LATE"].isna().all()
    with pytest.raises(MissingDataError, match="NOT_LISTED"):
        source.load_prices(["NOT_LISTED"], START, END)


def test_ticker_mapping_is_checked_when_present(data_folder):
    (data_folder / "coins.csv").write_text("ticker,coin_id\nUP,up\n")
    with pytest.raises(MissingDataError, match="DOWN"):
        CsvDataSource(str(data_folder)).load_prices(["DOWN"], START, END)


@pytest.mark.parametrize("content", [
    "date,UP,UP\n2026-01-01,10,20\n",
    "date,UP\nnot-a-date,1\n",
    "date,UP\n,1\n",
])
def test_csv_rejects_bad_headers_or_dates(tmp_path, content):
    (tmp_path / "prices.csv").write_text(content)
    with pytest.raises(MissingDataError, match="prices.csv"):
        CsvDataSource(str(tmp_path)).load_prices(["UP"], START, END)


def test_market_cap_outside_live_window_fails_before_download(api):
    with pytest.raises(MarketCapHistoryError, match="365 jours"):
        api.check_market_cap_start(pd.Timestamp.now().normalize() - pd.Timedelta(days=370))
    assert len(responses.calls) == 0


def test_gap_at_start_of_requested_window_is_not_a_late_listing(data_folder):
    table = pd.read_csv(data_folder / "prices.csv", index_col="date")
    table.loc["2026-01-02", "UP"] = None
    table.to_csv(data_folder / "prices.csv")
    with pytest.raises(MissingDataError, match="UP.*2026-01-02"):
        CsvDataSource(str(data_folder)).load_prices(["UP"], pd.Timestamp("2026-01-02"), END)


@pytest.mark.parametrize("status, message, attempts", [(429, "Slow down", 3), (404, "Unknown coin 429", 1)])
def test_retry_uses_http_status_instead_of_message(api, status, message, attempts):
    responses.get(COIN_GECKO + "exchanges/binance/tickers", status=status, json={"error": message})
    with pytest.raises(ApiError):
        api.load_coin_ids()
    assert len(responses.calls) == attempts


def test_api_late_listing_round_trip(api):
    """La première cotation arrive après la fin du test. Aucun prix futur ne doit apparaître."""
    first = START_MS + 10 * DAY_MS
    responses.get(BINANCE, json=[[first, "0", "0", "0", "123"]])
    prices = api.load_prices(["LATE"], START, END)
    assert prices["LATE"].isna().all()
    pd.testing.assert_frame_equal(prices, CsvDataSource(api.folder).load_prices(["LATE"], START, END))


def test_api_empty_period_for_existing_asset(api, monkeypatch):
    """Une panne ne doit pas faire passer un actif existant pour un nouvel entrant."""
    monkeypatch.setattr(api, "_fetch_prices", lambda *args: pd.Series(dtype=float))
    responses.get(BINANCE, json=[[START_MS]])
    with pytest.raises(MissingDataError, match="BTC"):
        api.load_prices(["BTC"], START, END)


def test_api_one_day(api):
    """Le dernier jour est inclus même s’il est le seul demandé."""
    add_candles([123])
    assert api.load_prices(["BTC"], START, START).iloc[0, 0] == 123


def test_binance_rate_limit(api):
    """Après une limitation temporaire, la deuxième tentative doit réussir."""
    responses.get(BINANCE, status=429, json={"code": -1003, "msg": "Limite atteinte"})
    add_candles([50, 51, 52])
    assert api.load_prices(["BTC"], START, END)["BTC"].tolist() == [50, 51, 52]


def test_repeated_page_stops_collection(api):
    """Une page répétée ne doit pas déclencher une boucle sans fin."""
    add_pages("exchanges/binance/tickers", [{"tickers": [1]}, {"tickers": [1]}])
    with pytest.raises(ApiError, match="répète"):
        api.load_coin_ids()


def test_theme_collection_keeps_old_members(api):
    """Les anciens membres restent disponibles pour les décisions passées."""
    path = api.folder / "themes.csv"
    path.write_text("date,theme,ticker\n2020-01-01,defi,OLD\n")
    api._save_theme("defi", ["BTC"])
    api._save_theme("defi", ["ETH"])
    source = CsvDataSource(api.folder)
    history = source.load_theme_history("defi")
    assert len(history) == 2
    assert history[pd.Timestamp("2020-01-01")] == ["OLD"]
    assert source.load_theme_tickers("defi") == ["ETH"]


def test_new_collection_separates_active_pairs_from_archive(api):
    """Un actif radié reste dans les archives sans rejoindre la nouvelle composition."""
    (api.folder / "coins.csv").write_text("ticker,coin_id\nOLD,ancien\n")
    responses.get(COIN_GECKO + "coins/categories/list", json=[{"category_id": "defi"}])
    add_pages("coins/markets", [[{"id": "ancien"}, {"id": "uniswap"}], []])
    add_coins()
    assert api.load_theme_tickers("defi") == ["UNI"]
    assert api.load_coin_ids()["OLD"] == "ancien"
