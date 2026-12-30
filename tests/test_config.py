"""Vérifie que les paramètres incohérents sont refusés avant la simulation."""

import pandas as pd
import pytest

from crypto_backtester import run_backtest
from crypto_backtester.config import BacktestConfig
from crypto_backtester.exceptions import ConfigError


def test_default_values(params):
    del params["min_history_days"]
    config = BacktestConfig.from_dict(params)
    assert config.start_date == pd.Timestamp("2026-01-11")
    assert (config.initial_value, config.min_history_days, config.risk_free_rate, config.fee_rate) == (100, 90, 0.0, 0.0)


@pytest.mark.parametrize("change", [
    {"start_date": "not a date"},
    {"start_date": "2026-02-09"},                       # La date est identique à la fin.
    {"end_date": "2999-01-01"},                         # Cette date est dans le futur.
    {"rebalancing": "sometimes"},
    {"initial_value": 0},
    {"unknown_key": 1},
    {"universe": {}},
    {"universe": {"tickers": ["UP"], "theme": "demo"}},
    {"min_history_days": 4},                            # La fenêtre du signal exige cinq jours.
    {"data": {"name": "database"}},
    {"data": "csv"},                                    # On attend un dictionnaire.
    {"start_date": None},
    {"start_date": "11/01/2026"},                       # Le mois et le jour sont ambigus.
    {"start_date": "2026-01-11 12:00"},                 # Seules les dates sans heure sont acceptées.
    {"initial_value": float("nan")},
    {"min_history_days": 5.5},
    {"risk_free_rate": "2%"},
    {"risk_free_rate": -1},
    {"risk_free_rate": True},
    {"risk_free_rate": float("inf")},
    {"risk_free_rate": float("nan")},
    {"initial_value": True},
    {"fee_rate": False},
    {"missing_market_cap": "ignore"},
    {"universe": {"tickers": [1]}},
    {"universe": {"theme": ""}},
    {"start_date": "2026-1-2"},
    {"fee_rate": -0.001},
    {"fee_rate": 0.5},
    {"fee_rate": "0.1%"},
    {"universe": {"tickers": ["UP", "UP"]}},            # Le même symbole apparaît deux fois.
    {"universe": {"tickers": "UP"}},                    # On attend une liste.
    {"universe": {"tickers": []}},
    {"universe": {"theme": ["demo"]}},                  # On ne peut choisir qu’un seul thème.
    {"data": {"name": ["csv"]}},
    {"universe": {"tickers": ["UP"], "exclude": ["UP"]}},           # Il ne reste aucun actif.
    {"universe": {"tickers": ["UP", "DOWN"], "exclude": ["DWON"]}}, # Le symbole à exclure est mal orthographié.
])
def test_invalid_configuration(params, change):
    with pytest.raises(ConfigError):
        run_backtest({**params, **change})


@pytest.mark.parametrize("change", [
    {"filters": [{"signal": {"name": "crystal_ball"}, "top_n": 1}]},
    {"filters": [{"signal": {"name": "momentum"}, "top_n": 1}]},                 # Il manque la durée du calcul.
    {"filters": [{"signal": {"name": "momentum", "lookback": -5}, "top_n": 1}]},
    {"filters": [{"signal": {"name": "momentum", "lookback": 5}, "top_n": 0}]},
    {"filters": [{"signal": {"name": "momentum", "lookback": 5}, "top_n": True}]},
    {"filters": [{"signal": "momentum", "top_n": 1}]},                           # On attend un dictionnaire.
    {"filters": {"signal": {"name": "market_cap"}, "top_n": 1}},                 # On attend une liste.
    {"weighting": "equal"},
    {"constraint": []},                                 # La clé attendue est « constraints ».
])
def test_invalid_strategy(params, change):
    params["strategy"].update(change)
    with pytest.raises(ConfigError):
        run_backtest(params)


def test_missing_key(params):
    del params["universe"]
    with pytest.raises(ConfigError):
        run_backtest(params)


def test_configuration_copies_nested_user_values(params):
    cfg = BacktestConfig.from_dict(params)
    params["universe"]["tickers"].clear()
    params["strategy"]["filters"][0]["top_n"] = 0
    assert cfg.universe["tickers"] == ["UP", "DOWN", "WAVE", "LATE"]
    assert cfg.strategy["filters"][0]["top_n"] == 2
