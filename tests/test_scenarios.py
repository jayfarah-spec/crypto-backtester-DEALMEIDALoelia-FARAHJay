"""Vérifie les scénarios et les exemples du guide sur les données fournies."""

import re
import shutil
from pathlib import Path

import pandas as pd
import pytest

from crypto_backtester import run_backtest
from crypto_backtester.__main__ import main
from crypto_backtester.scenarios import (
    AI, DEFI, EQUAL_WEIGHT_2024, LARGE_COINS_2024, LARGE_COINS_2026, LAYER_1,
    MARKET_INDEX, MOMENTUM, SCENARIOS,
)

PROJECT_FOLDER = Path(__file__).parent.parent
README_EXAMPLES = re.findall(r"```python\n(.*?)```", (PROJECT_FOLDER / "README.md").read_text(encoding="utf-8"), re.DOTALL)


def test_every_scenario_runs_and_is_exported(monkeypatch, tmp_path):
    monkeypatch.chdir(PROJECT_FOLDER)  # Les simulations lisent le dossier data.
    main(str(tmp_path))
    summary = pd.read_csv(tmp_path / "comparison.csv", index_col="scenario")
    assert set(summary.index) == set(SCENARIOS)
    for name, config in SCENARIOS.items():
        folder = tmp_path / name
        weights = pd.read_csv(folder / "target_weights.csv", index_col=0)
        daily = pd.read_csv(folder / "effective_weights.csv", index_col=0)
        track = pd.read_csv(folder / "track_record.csv", index_col=0).iloc[:, 0]
        metrics = pd.read_csv(folder / "metrics.csv", index_col=0)["value"]
        assert track.index.tolist() == pd.date_range(config["start_date"], config["end_date"]).strftime("%Y-%m-%d").tolist()
        assert track.iat[0] == config.get("initial_value", 100)
        assert track.index.equals(daily.index)
        for table in (weights, daily):
            assert (table >= 0).all().all()
            assert table.sum(axis=1).tolist() == pytest.approx([1.0] * len(table))
        assert metrics["total_return"] == pytest.approx(track.iat[-1] / track.iat[0] - 1)
        assert metrics["max_drawdown"] == pytest.approx((1 - track / track.cummax()).max())
        assert (folder / "exclusions.csv").exists()
    periods = {(p["start_date"], p["end_date"]) for p in SCENARIOS.values()}
    assert len(list(tmp_path.glob("*.png"))) == len(periods)


@pytest.mark.parametrize("theme", [LAYER_1, AI, DEFI])
def test_every_theme_can_be_weighted_by_market_cap(monkeypatch, theme):
    """Chaque thème dispose de prix et de capitalisations pour ses membres."""
    monkeypatch.chdir(PROJECT_FOLDER)
    result = run_backtest({**MARKET_INDEX, "universe": {"theme": theme, "membership": "snapshot"}, "missing_market_cap": "exclude"})
    assert (result.target_weights > 0).sum(axis=1).tolist() == [10] * 12


@pytest.mark.parametrize("example", README_EXAMPLES)
def test_readme_examples_run(monkeypatch, tmp_path, example):
    # On isole les fichiers créés par les exemples du guide.
    shutil.copytree(PROJECT_FOLDER / "data", tmp_path / "data")
    monkeypatch.chdir(tmp_path)
    exec(example, {})


def test_dated_coingecko_universe():
    folder = PROJECT_FOLDER / "data"
    coins = pd.read_csv(folder / "coins.csv", keep_default_na=False).set_index("ticker")
    prices = pd.read_csv(folder / "prices.csv", nrows=0)
    caps = pd.read_csv(folder / "market_caps.csv", index_col="date")
    assert set(LARGE_COINS_2024 + LARGE_COINS_2026) <= set(coins.index)
    assert set(caps.columns) == set(prices.columns) - {"date"}
    assert set(caps.columns) <= set(coins.index)
    assert caps.loc["2025-12-31"].nlargest(24).index.tolist() == LARGE_COINS_2026


def test_a_shorter_period_does_not_change_the_past(monkeypatch):
    monkeypatch.chdir(PROJECT_FOLDER)
    short = run_backtest({**MOMENTUM, "end_date": "2024-12-31"})
    full = run_backtest(MOMENTUM)
    pd.testing.assert_series_equal(short.track_record, full.track_record.loc[:"2024-12-31"])
    assert "GRAM" in short.exclusions["ticker"].values


def test_benchmark_holds_only_eligible_assets(monkeypatch):
    monkeypatch.chdir(PROJECT_FOLDER)
    counts = run_backtest(EQUAL_WEIGHT_2024).target_weights.gt(0).sum(axis=1)
    changes = counts[counts.diff() != 0]
    assert changes.tolist() == [22, 23, 24]
    assert changes.index.strftime("%Y-%m-%d").tolist() == ["2024-01-01", "2025-01-01", "2026-10-01"]
