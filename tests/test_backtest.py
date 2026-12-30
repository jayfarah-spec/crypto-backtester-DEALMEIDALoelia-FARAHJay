"""Vérifie le moteur de bout en bout avec des données simples."""

import pandas as pd
import pytest

from crypto_backtester import BacktestResult, run_backtest
from crypto_backtester.backtest.engine import rebalancing_dates
from crypto_backtester.exceptions import MarketCapHistoryError, MissingDataError
from crypto_backtester.strategy import SIGNALS, Signal
from crypto_backtester.utils import register

MARKET_INDEX = {
    "filters": [{"signal": {"name": "market_cap"}, "top_n": 2}],
    "weighting": {"name": "market_cap"},
    "constraints": [{"name": "max_weight", "max_weight": 0.60}],
}


def test_track_record_starts_at_the_initial_value_and_is_daily(params):
    result = run_backtest({**params, "initial_value": 1000})
    assert result.track_record.iloc[0] == pytest.approx(1000)
    assert len(result.track_record) == 30


def test_weights_are_positive_and_sum_to_one(params):
    result = run_backtest(params)
    for weights in (result.target_weights, result.effective_weights):
        assert (weights >= 0).all().all()
        assert weights.sum(axis=1).tolist() == pytest.approx([1] * len(weights))


def test_effective_weights_equal_target_weights_on_rebalancing_dates(params):
    result = run_backtest(params)
    effective = result.effective_weights.loc[result.target_weights.index, result.target_weights.columns]
    pd.testing.assert_frame_equal(effective, result.target_weights)


def test_metrics_use_365_days_and_the_risk_free_rate(params):
    result = run_backtest({**params, "risk_free_rate": 0.05})
    values, metrics = result.track_record, result.metrics
    assert metrics["annualised_return"] == pytest.approx((values.iloc[-1] / values.iloc[0]) ** (365 / 29) - 1)
    assert metrics["annualised_volatility"] == pytest.approx(values.pct_change().std() * 365 ** 0.5)
    daily = values.pct_change().dropna()
    daily_rf = (1 + 0.05) ** (1 / 365) - 1
    assert metrics["sharpe_ratio"] == pytest.approx((daily.mean() - daily_rf) / daily.std() * 365 ** 0.5)


def test_fees_reduce_the_total_return(params):
    """Pour un seul achat, le rendement doit inclure les frais initiaux."""
    params["universe"] = {"tickers": ["UP"]}
    without_fees = run_backtest(params).track_record
    with_fees = run_backtest({**params, "fee_rate": 0.01}).track_record
    assert with_fees.iloc[0] == without_fees.iloc[0] == 100
    assert with_fees.iloc[-1] == pytest.approx(0.99 * without_fees.iloc[-1])


def test_no_look_ahead(params, data_folder):
    """Modifier les prix futurs ne doit pas changer une décision passée."""
    before = run_backtest(params).target_weights
    cut = pd.Timestamp("2026-01-29")
    prices = pd.read_csv(data_folder / "prices.csv", index_col="date", parse_dates=True)
    prices.loc[prices.index > cut, "DOWN"] *= 50
    prices.to_csv(data_folder / "prices.csv")
    after = run_backtest(params).target_weights
    pd.testing.assert_frame_equal(before.loc[:cut], after.loc[:cut, before.columns])
    assert after.loc["2026-02-02", "DOWN"] == pytest.approx(0.5)  # La variation ne joue que sur la décision suivante.


def test_late_asset_enters_after_the_minimum_history(params):
    """LATE termine ses cinq jours d’historique le 26 janvier."""
    weights = run_backtest({**params, "rebalancing": "daily"}).target_weights["LATE"]
    assert (weights.loc[:"2026-01-26"] == 0).all()
    assert weights.loc["2026-01-27"] == pytest.approx(0.5)


def test_market_index_is_weighted_by_market_cap_with_a_maximum(params):
    result = run_backtest({**params, "strategy": MARKET_INDEX})
    # Avant le plafond, les poids sont de 62,5 % et 37,5 %.
    assert result.target_weights.iloc[0].to_dict() == pytest.approx({"UP": 0.60, "DOWN": 0.40})


def test_market_index_refuses_to_start_before_the_market_cap_history(params):
    with pytest.raises(MarketCapHistoryError, match="2026-01-06"):
        run_backtest({**params, "strategy": MARKET_INDEX, "start_date": "2026-01-05", "min_history_days": 0})


def test_theme_and_exclusions(params):
    result = run_backtest({**params, "universe": {"theme": "demo", "exclude": ["WAVE"]}})
    assert result.target_weights.columns.tolist() == ["UP"]


def test_no_eligible_asset(params):
    with pytest.raises(MissingDataError):
        run_backtest({**params, "min_history_days": 20})


def test_asset_without_market_cap_is_not_eligible_on_that_date(params, data_folder):
    """La capitalisation de UP manque le 25 janvier."""
    market_caps = pd.read_csv(data_folder / "market_caps.csv", index_col="date", parse_dates=True)
    market_caps.loc["2026-01-25", "UP"] = 0  # Un zéro indique ici une donnée indisponible.
    market_caps.to_csv(data_folder / "market_caps.csv")
    with pytest.raises(MissingDataError, match="2026-01-25.*UP"):
        run_backtest({**params, "strategy": MARKET_INDEX})
    result = run_backtest({**params, "strategy": MARKET_INDEX, "missing_market_cap": "exclude"})
    skipped = result.exclusions.query("reason == 'missing_market_cap'")
    assert skipped["ticker"].tolist() == ["UP"]
    assert skipped["date"].tolist() == [pd.Timestamp("2026-01-25")]
    held = result.target_weights["UP"] > 0
    assert held.loc["2026-01-19":"2026-02-02"].tolist() == [True, False, True]


def test_requested_ticker_without_any_data(params, data_folder):
    prices = pd.read_csv(data_folder / "prices.csv", index_col="date")
    prices.assign(EMPTY=None).to_csv(data_folder / "prices.csv")
    with pytest.raises(MissingDataError, match="EMPTY"):
        run_backtest({**params, "universe": {"tickers": ["UP", "EMPTY"]}})


def test_rebalancing_dates():
    dates = pd.date_range("2026-01-15", "2026-04-10")
    monthly = rebalancing_dates(dates, "monthly").strftime("%Y-%m-%d").tolist()
    assert monthly == ["2026-01-15", "2026-02-01", "2026-03-01", "2026-04-01"]
    assert len(rebalancing_dates(dates, "quarterly")) == 2


def test_export_and_display(params, tmp_path):
    result = run_backtest(params)
    result.to_csv(tmp_path / "result")
    files = sorted(path.name for path in (tmp_path / "result").iterdir())
    assert files == ["effective_weights.csv", "exclusions.csv", "metrics.csv", "target_weights.csv", "track_record.csv"]
    assert isinstance(result, BacktestResult)
    assert "Ratio de Sharpe" in str(result)


def test_a_new_signal_is_only_a_new_class(params, monkeypatch):
    """Le moteur doit accepter un nouveau signal sans être modifié."""
    monkeypatch.setattr("crypto_backtester.strategy.strategy.SIGNALS", dict(SIGNALS))
    from crypto_backtester.strategy.strategy import SIGNALS as TEST_SIGNALS

    @register(TEST_SIGNALS, "cheapest")
    class CheapestSignal(Signal):
        def generate_signals(self, data):
            return -data.prices.iloc[-1]

    params["strategy"] = {"filters": [{"signal": {"name": "cheapest"}, "top_n": 1}],
                          "weighting": {"name": "equal"}}
    assert run_backtest(params).target_weights.iloc[0].to_dict() == {"DOWN": 1.0}


def test_order_uses_previous_close(params, data_folder):
    """Un bond du cours le jour de l’achat doit attendre le prochain ordre."""
    params["rebalancing"] = "daily"
    before = run_backtest(params)
    path = data_folder / "prices.csv"
    prices = pd.read_csv(path, index_col="date")
    prices.loc["2026-01-11", "DOWN"] *= 10
    prices.to_csv(path)
    after = run_backtest(params)
    pd.testing.assert_series_equal(before.target_weights.iloc[0],
                                   after.target_weights.iloc[0].reindex(before.target_weights.columns))
    assert after.target_weights.loc["2026-01-11", "DOWN"] == 0
    assert after.target_weights.loc["2026-01-12", "DOWN"] == 0.5
    assert after.track_record.iloc[1] == pytest.approx(before.track_record.iloc[1])


def test_historical_theme_includes_departed_asset(params, data_folder):
    """On garde les membres sortis jusqu’à leur vente, même si leurs prix s’arrêtent ensuite."""
    params.update(universe={"theme": "demo"}, rebalancing="daily")
    path = data_folder / "themes.csv"
    path.write_text("date,theme,ticker\n2026-01-10,demo,UP\n2026-01-12,demo,DOWN\n")
    prices = pd.read_csv(data_folder / "prices.csv", index_col="date")
    prices.loc["2026-01-14":, "UP"] = float("nan")
    prices.to_csv(data_folder / "prices.csv")
    result = run_backtest(params)
    assert result.target_weights["UP"].iloc[:4].tolist() == [1, 1, 0, 0]
    assert result.target_weights["DOWN"].iloc[:4].tolist() == [0, 0, 1, 1]
    # La nouvelle composition ne doit pas changer le début de l’historique.
    path.write_text(path.read_text() + "2026-01-25,demo,WAVE\n")
    later = run_backtest(params)
    pd.testing.assert_series_equal(result.track_record.loc[:"2026-01-25"],
                                   later.track_record.loc[:"2026-01-25"])
    assert later.target_weights.loc["2026-01-26", "WAVE"] == 1


def test_future_theme_requires_explicit_choice(params, data_folder):
    """Un relevé postérieur à la simulation ne permet pas de reconstituer le passé."""
    params["universe"] = {"theme": "demo"}
    (data_folder / "themes.csv").write_text("date,theme,ticker\n2026-03-01,demo,UP\n")
    with pytest.raises(MissingDataError, match="2026-01-10"):
        run_backtest(params)
    params["universe"]["membership"] = "snapshot"
    assert run_backtest(params).target_weights["UP"].eq(1).all()


def test_signal_of_first_order_requires_history(params):
    """La capitalisation du jour de départ ne peut pas remplacer celle de la veille."""
    params.update(strategy=MARKET_INDEX, start_date="2026-01-06", min_history_days=0)
    with pytest.raises(MarketCapHistoryError, match="2026-01-05"):
        run_backtest(params)
