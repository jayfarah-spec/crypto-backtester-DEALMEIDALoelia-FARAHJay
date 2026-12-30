"""Complète les données des exemples. Les colonnes déjà disponibles sont conservées."""

import pandas as pd

from crypto_backtester.config import MARKET_CAPS_FILE, PRICES_FILE, THEMES_FILE
from crypto_backtester.market_data import ApiDataSource
from crypto_backtester.market_data.csv_io import read_table
from crypto_backtester.scenarios import AI, DEFI, LARGE_COINS_2024, LARGE_COINS_2026, LAYER_1

FOLDER = "data"
START = pd.Timestamp("2023-07-01")
END = pd.Timestamp("2026-12-27")


def saved_columns(source: ApiDataSource, filename: str) -> list[str]:
    """Repère les séries déjà téléchargées pour pouvoir reprendre la collecte."""
    path = source.folder / filename
    if not path.exists():
        return []
    table = read_table(path)
    first = START if filename == PRICES_FILE else END - pd.Timedelta(days=364)
    if table.index.min() > first or table.index.max() < END:
        return []
    dates = pd.date_range(first, END)
    window = table.reindex(dates)
    available = window.notna().any()
    if filename == PRICES_FILE:
        gaps = window.notna().cummax() & window.isna()
        available &= ~gaps.any()
    return available.index[available].tolist()


def saved_themes(source: ApiDataSource) -> dict[str, list[str]]:
    """Retrouve les actifs de chaque thème déjà enregistré."""
    path = source.folder / THEMES_FILE
    if not path.exists():
        return {}
    saved = read_table(path, ["theme", "ticker"])
    # Seule la composition la plus récente sert à compléter le dernier relevé.
    themes = {}
    for theme in saved["theme"].unique():
        history = source.load_theme_history(theme)
        themes[theme] = history[max(history)]
    return themes


def main() -> None:
    source = ApiDataSource(FOLDER)
    themes = saved_themes(source)
    for theme in (LAYER_1, AI, DEFI):
        if theme not in themes:
            themes[theme] = source.load_theme_tickers(theme)

    tickers = set(LARGE_COINS_2024 + LARGE_COINS_2026 + themes[LAYER_1] + themes[AI] + themes[DEFI])
    for ticker in sorted(tickers - set(saved_columns(source, PRICES_FILE))):
        print(f"Prix de {ticker}")
        source.load_prices([ticker], START, END)
    for ticker in sorted(tickers - set(saved_columns(source, MARKET_CAPS_FILE))):
        print(f"Capitalisations de {ticker}")
        source.load_market_caps([ticker], END - pd.Timedelta(days=364), END)


if __name__ == "__main__":
    main()
