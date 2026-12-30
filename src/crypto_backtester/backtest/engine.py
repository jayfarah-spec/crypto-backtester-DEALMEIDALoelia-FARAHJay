"""Le moteur suit le portefeuille jour après jour, quelle que soit la stratégie."""

import math
from bisect import bisect_right

import pandas as pd

from crypto_backtester.backtest.portfolio import Portfolio
from crypto_backtester.backtest.result import BacktestResult
from crypto_backtester.config import REBALANCING_FREQUENCIES, BacktestConfig
from crypto_backtester.exceptions import ConfigError, MarketCapHistoryError, MissingDataError
from crypto_backtester.market_data import DATA_SOURCES, DataSource, MarketData
from crypto_backtester.strategy import Strategy
from crypto_backtester.utils import create


DAY = pd.Timedelta(days=1)


def run_backtest(params: dict) -> BacktestResult:
    """Transforme les paramètres en un résultat de simulation."""
    config = BacktestConfig.from_dict(params)
    strategy = Strategy.from_config(config.strategy)
    if strategy.lookback > config.min_history_days:
        raise ConfigError(f"min_history_days ({config.min_history_days}) is shorter than "
                          f"the longest lookback ({strategy.lookback})")
    source = create(DATA_SOURCES, config.data)
    dates = pd.date_range(config.start_date, config.end_date, name="date")
    orders = rebalancing_dates(dates, config.rebalancing)
    if strategy.needs_market_cap:
        source.check_market_cap_start(config.start_date - DAY)
    members = load_universe(source, config.universe, orders)
    data = load_market_data(source, config, strategy.needs_market_cap, members)
    return simulate(config, strategy, data, dates, members)


def load_market_data(source: DataSource, config: BacktestConfig, needs_market_cap: bool,
                     members: dict) -> MarketData:
    """Charge les prix et, si nécessaire, les capitalisations."""
    # Le premier ordre repose déjà sur un signal calculé la veille.
    first_signal = config.start_date - DAY
    first_day = first_signal - config.min_history_days * DAY
    tickers = list(dict.fromkeys(symbol for group in members.values() for symbol in group))
    prices = source.load_prices(tickers, first_day, config.end_date)
    invalid = prices.notna() & ~((prices > 0) & (prices < math.inf))
    if invalid.any().any():
        date, ticker = invalid.stack().idxmax()
        raise MissingDataError(f"Cours invalide pour {ticker} le {date.date()}: {prices.at[date, ticker]}")
    # Les cases vides avant la première cotation sont normales.
    gaps = prices.notna().cummax() & prices.isna()
    # Après la vente d’un actif sorti du thème, ses cours ne sont plus nécessaires.
    if "theme" in config.universe and config.universe.get("membership") != "snapshot":
        orders = list(members)
        last_needed = {}
        for day, sale in zip(orders, orders[1:] + [config.end_date]):
            for symbol in members[day]:
                last_needed[symbol] = sale
        for symbol, sale in last_needed.items():
            gaps.loc[gaps.index > sale, symbol] = False
    if gaps.any().any():
        date, ticker = gaps.stack().idxmax()
        raise MissingDataError(f"Cours manquant pour {ticker} le {date.date()} après sa première cotation")
    if not needs_market_cap:
        return MarketData(prices)
    market_caps = source.load_market_caps(tickers, first_signal, config.end_date - DAY)
    check_market_cap_history(market_caps[members[config.start_date]], first_signal)
    return MarketData(prices, market_caps)


def load_universe(source: DataSource, universe: dict, orders: pd.DatetimeIndex) -> dict:
    """Associe chaque ordre aux candidats connus à la clôture précédente."""
    if "tickers" in universe:
        groups = dict.fromkeys(orders, universe["tickers"])
    elif universe.get("membership") == "snapshot":
        groups = dict.fromkeys(orders, source.load_theme_tickers(universe["theme"]))
    else:
        history = source.load_theme_history(universe["theme"])
        observations = sorted(history)
        groups = {}
        for day in orders:
            # Chaque relevé décrit le thème entier. Un actif absent en sort.
            signal_day = day - DAY
            index = bisect_right(observations, signal_day) - 1
            if index < 0:
                raise MissingDataError(f"Aucune composition connue au {signal_day.date()} "
                                       f"pour le thème {universe['theme']}.")
            groups[day] = history[observations[index]]

    excluded = set(universe.get("exclude", []))
    unknown = excluded - {ticker for group in groups.values() for ticker in group}
    if unknown:
        raise ConfigError(f"Actifs à exclure absents de l’univers : {sorted(unknown)}")
    for day, group in groups.items():
        groups[day] = [ticker for ticker in group if ticker not in excluded]
        if not groups[day]:
            raise ConfigError(f"Univers vide au {day.date()}")
    return groups


def check_market_cap_history(market_caps: pd.DataFrame, start_date: pd.Timestamp) -> None:
    """Vérifie que les capitalisations sont disponibles dès la première décision."""
    valid = (market_caps > 0) & (market_caps < math.inf)
    known_dates = market_caps.index[valid.any(axis=1)]
    if known_dates.empty:
        raise MarketCapHistoryError("Aucune capitalisation utilisable sur cette période.")
    if start_date < known_dates[0]:
        raise MarketCapHistoryError(f"Capitalisation absente au {start_date.date()}: "
                                    f"première observation le {known_dates[0].date()}, ordres possibles dès le {(known_dates[0] + DAY).date()}")


def rebalancing_dates(dates: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    """Retient le premier jour du test, puis le début de chaque période civile."""
    periods = dates.to_period(REBALANCING_FREQUENCIES[frequency])
    return dates[~periods.duplicated()]


def simulate(config: BacktestConfig, strategy: Strategy, data: MarketData,
             dates: pd.DatetimeIndex, members: dict) -> BacktestResult:
    """Valorise les positions existantes avant de passer les nouveaux ordres."""
    portfolio = Portfolio(config.initial_value, config.fee_rate)
    exclusions = []
    for date in dates:
        prices = data.prices.loc[date]
        if date != dates[0]:  # Le premier jour, on ne détient encore aucun actif.
            portfolio.update_aum(date, prices)
        if date in members:
            # Le prix du jour sert à exécuter les ordres. Le signal est déjà fixé.
            signal_day = date - DAY
            known = data.until(signal_day).restrict_to(members[date])
            eligible, excluded = select_universe(known, config)
            exclusions.extend((signal_day, ticker, reason) for ticker, reason in excluded.items())
            weights = strategy.compute_weights(known.restrict_to(eligible))
            portfolio.rebalance_portfolio(date, weights, prices)
        portfolio.record(date, prices)
    mode = config.universe.get("membership", "historical") if "theme" in config.universe else "fixed"
    return build_result(portfolio, config.risk_free_rate, exclusions, mode)


def select_universe(data: MarketData, config: BacktestConfig) -> tuple[list[str], pd.Series]:
    """Applique les mêmes règles à tous les candidats et conserve les motifs de rejet."""
    date = data.prices.index[-1].date()
    reasons = data.eligibility(config.min_history_days)
    missing = reasons.index[reasons == "missing_market_cap"].tolist()
    if missing and config.missing_market_cap == "raise":
        raise MissingDataError(f"Capitalisation manquante au {date} pour {missing}")
    eligible = reasons.index[reasons == ""].tolist()
    if not eligible:
        raise MissingDataError(f"Aucun actif admissible au {date} après vérification des données")
    return eligible, reasons[reasons != ""]


def build_result(portfolio: Portfolio, risk_free_rate: float, exclusions: list, mode: str) -> BacktestResult:
    """Regroupe les historiques. Un actif absent du portefeuille a un poids nul."""
    return BacktestResult(
        track_record=pd.Series(portfolio.historical_aum, name="track_record").rename_axis("date"),
        target_weights=pd.DataFrame(portfolio.historical_target_weights).T.fillna(0).rename_axis("date"),
        effective_weights=pd.DataFrame(portfolio.historical_weights).T.fillna(0).rename_axis("date"),
        risk_free_rate=risk_free_rate,
        universe_mode=mode,
        exclusions=pd.DataFrame(exclusions, columns=["date", "ticker", "reason"]),
    )
