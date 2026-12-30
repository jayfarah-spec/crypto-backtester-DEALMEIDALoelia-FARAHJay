"""Depuis la racine du projet, lancer python -m crypto_backtester."""

from pathlib import Path

import pandas as pd

from crypto_backtester.analytics import plot_track_records
from crypto_backtester.backtest import run_backtest
from crypto_backtester.scenarios import BENCHMARKS, SCENARIOS


def main(output_folder: str = "output") -> None:
    """Lance les scénarios, exporte les résultats et trace les courbes."""
    comparison = {}
    track_records = {}  # On compare les stratégies sur les mêmes dates.
    for name, params in SCENARIOS.items():
        result = run_backtest(params)
        result.to_csv(f"{output_folder}/{name}")
        start, end = params["start_date"], params["end_date"]
        mode = result.universe_mode
        comparison[name] = {"start": start, "end": end, "universe": mode, **result.metrics}
        track_records.setdefault((start, end), {})[name] = result.track_record
        print(f"\n=== {name} ===\n{result}")
    print("\n=== Comparaison ===")
    table = pd.DataFrame.from_dict(comparison, orient="index")
    table.to_csv(Path(output_folder) / "comparison.csv", index_label="scenario")
    print(table.round(3).to_string())
    for (start, end), group in track_records.items():
        benchmarks = [name for name in group if name in BENCHMARKS]
        path = Path(output_folder) / f"track_records_{start}_{end}.png"
        retrospective = [name for name in group if comparison[name]["universe"] == "snapshot"]
        plot_track_records(pd.DataFrame(group), benchmarks, path, retrospective)


if __name__ == "__main__":
    main()
