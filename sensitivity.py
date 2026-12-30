"""Mesure l’effet des paramètres du momentum. On affiche aussi les essais défavorables."""

import pandas as pd

from crypto_backtester import run_backtest
from crypto_backtester.config import REBALANCING_FREQUENCIES
from crypto_backtester.scenarios import EQUAL_WEIGHT_2024, MOMENTUM

LOOKBACKS = [30, 60, 90]
TOP_NS = [3, 5, 10]


def total_return(params: dict) -> float:
    return run_backtest(params).metrics["total_return"]


def momentum_return(lookback: int, top_n: int) -> float:
    """Recalcule le rendement en changeant la fenêtre et le nombre de titres."""
    filters = [{"signal": {"name": "momentum", "lookback": lookback}, "top_n": top_n}]
    return total_return({**MOMENTUM, "strategy": {**MOMENTUM["strategy"], "filters": filters}})


def period_effect() -> pd.DataFrame:
    """Isole la contribution du dernier trimestre de 2024."""
    start, end = "2024-10-01", "2024-12-31"
    rows = {}
    for frequency in ("monthly", "quarterly"):
        result = run_backtest({**MOMENTUM, "rebalancing": frequency})
        levels = result.track_record
        # Les facteurs de croissance se multiplient entre les sous-périodes.
        growth = levels.loc[end] / levels.loc[start]
        rows[frequency] = {"Du 1er oct. au 31 déc. 2024": growth - 1,
                           "Reste de la période": (levels.iloc[-1] / levels.iloc[0]) / growth - 1}
    return pd.DataFrame.from_dict(rows, orient="index")


def main() -> None:
    parameters = pd.DataFrame({f"top {top_n}": [momentum_return(lookback, top_n) for lookback in LOOKBACKS]
                               for top_n in TOP_NS}, index=[f"{lookback} jours" for lookback in LOOKBACKS])
    strategies = {"momentum": MOMENTUM, "momentum sans frais": {**MOMENTUM, "fee_rate": 0.0},
                  "équipondéré": EQUAL_WEIGHT_2024}
    frequencies = pd.DataFrame({
        name: [total_return({**params, "rebalancing": frequency}) for frequency in REBALANCING_FREQUENCIES]
        for name, params in strategies.items()
    }, index=list(REBALANCING_FREQUENCIES))
    tables = {"fenêtre et nombre d’actifs": parameters, "fréquence de rééquilibrage": frequencies,
              "sous-période": period_effect()}
    for title, table in tables.items():
        print(f"\nRendement total par {title}")
        print(table.map("{:.1%}".format).to_string())


if __name__ == "__main__":
    main()
