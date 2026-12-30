"""Ramène les courbes en base 100 pour faciliter la comparaison."""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

BENCHMARK_COLORS = ["#253749", "#778693"]
STRATEGY_COLORS = ["#006E68", "#CC5B24", "#4759B9", "#9B458B"]
LABELS = {
    "bitcoin_2024": "Bitcoin", "bitcoin_2026": "Bitcoin",
    "equal_weight_2024": "Équipondéré", "momentum": "Momentum",
    "moving_average": "Moyennes mobiles", "layer_1_low_volatility": "Layer 1 · Faible volatilité",
    "market_index": "Indice de marché", "ai_index": "Indice IA",
    "defi_equal_index": "DeFi · Équipondéré", "defi_momentum": "DeFi · Momentum",
}


def plot_track_records(track_records: pd.DataFrame, benchmarks: list[str], path: Path,
                       retrospective: list[str] | None = None) -> None:
    """Trace chaque portefeuille une seule fois, même sans indice de référence."""
    base = 100 * track_records / track_records.iloc[0]
    start, end = base.index[0], base.index[-1]
    figure, axis = plt.subplots(figsize=(12, 5.5))
    figure.subplots_adjust(left=0.075, right=0.69, top=0.79, bottom=0.14)
    figure.text(0.075, 0.9, "Évolution des portefeuilles", size=19, weight="bold", color="#163447")
    figure.text(0.075, 0.845, f"Base 100  ·  Du {start:%d/%m/%Y} au {end:%d/%m/%Y}", color="#526674")
    figure.text(0.725, 0.775, "RENDEMENT TOTAL", size=9, weight="bold", color="#526674")
    styles = {True: (BENCHMARK_COLORS, "--"), False: (STRATEGY_COLORS, "-")}
    counts = {True: 0, False: 0}
    step = min(0.115, 0.60 / len(base.columns))
    for row, name in enumerate(base.columns):
        reference = name in benchmarks
        colors, style = styles[reference]
        color = colors[counts[reference] % len(colors)]
        counts[reference] += 1
        # Les courbes en pointillés servent de références.
        axis.plot(base.index, base[name], color=color, linestyle=style, linewidth=1.5)
        level = 0.69 - step * row
        label = LABELS.get(name, str(name).replace("_", " ").capitalize())
        total = f"{base[name].iloc[-1] - 100:+.1f} %".replace(".", ",")
        figure.text(0.725, level, label, size=10, color=color, weight="bold")
        figure.text(0.97, level, total, size=10, color=color, ha="right")
        if reference:
            figure.text(0.725, level - step / 3, "Référence", size=8, color="#526674")

        elif retrospective and name in retrospective:
            figure.text(0.725, level - step / 3, "Thème fixe · étude rétrospective", size=8, color="#526674")

    axis.axhline(100, color="#8EA1AC", linewidth=0.8, zorder=0)
    axis.spines[:].set_visible(False)
    axis.grid(axis="y", color="#DCE5E9", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.set_xlim(start, end)
    axis.tick_params(length=0, pad=8, colors="#526674", labelsize=9)
    if (end - start).days < 7:
        axis.xaxis.set_major_locator(mdates.DayLocator())
    else:
        axis.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=7, interval_multiples=True))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y" if (end - start).days > 180 else "%d/%m"))
    figure.savefig(path, dpi=165, facecolor="white")
    plt.close(figure)
