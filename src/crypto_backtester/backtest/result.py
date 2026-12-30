"""Rassemble l’évolution du portefeuille, les poids et les indicateurs."""

import statistics
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from crypto_backtester.analytics import (
    annualised_return,
    annualised_vol,
    max_drawdown,
    sharpe_ratio,
    simple_returns,
    total_return,
)
from crypto_backtester.config import DAYS_PER_YEAR


@dataclass(frozen=True)
class BacktestResult:
    """Contient les résultats renvoyés par run_backtest."""

    track_record: pd.Series          # Une valeur par jour.
    target_weights: pd.DataFrame     # Une ligne par rééquilibrage et une colonne par actif.
    effective_weights: pd.DataFrame  # Une ligne par jour et une colonne par actif.
    risk_free_rate: float = 0.0
    exclusions: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=["date", "ticker", "reason"]))

    universe_mode: str = "fixed"

    @property
    def metrics(self) -> dict[str, float]:
        """Calcule les cinq indicateurs de performance."""
        values = self.track_record.tolist()
        yearly_return = annualised_return(values, DAYS_PER_YEAR)
        # Le Sharpe utilise la moyenne des rendements journaliers.
        daily = simple_returns(values)
        yearly_vol = annualised_vol(daily, DAYS_PER_YEAR)
        return {
            "total_return": total_return(values),
            "annualised_return": yearly_return,
            "annualised_volatility": yearly_vol,
            "sharpe_ratio": sharpe_ratio(statistics.mean(daily), statistics.stdev(daily),
                                         self.risk_free_rate, DAYS_PER_YEAR),
            "max_drawdown": max_drawdown(values),
        }

    def to_csv(self, folder: str) -> None:
        """Exporte les valeurs, les poids, les indicateurs et les exclusions datées."""
        path = Path(folder)
        path.mkdir(parents=True, exist_ok=True)
        self.track_record.to_csv(path / "track_record.csv")
        self.target_weights.to_csv(path / "target_weights.csv")
        self.effective_weights.to_csv(path / "effective_weights.csv")
        self.exclusions.to_csv(path / "exclusions.csv", index=False)
        pd.Series(self.metrics, name="value").to_csv(path / "metrics.csv", index_label="metric")

    def __str__(self) -> str:
        """Prépare le résumé affiché dans le terminal."""
        metrics = self.metrics
        last_weights = self.target_weights.iloc[-1]
        last_weights = last_weights[last_weights > 0].sort_values(ascending=False)
        notice = ["  Étude rétrospective avec une composition fixe du thème."] if self.universe_mode == "snapshot" else []
        return "\n".join([
            f"Simulation du {self.track_record.index[0].date()} au {self.track_record.index[-1].date()}",
            *notice,
            f"  Valeur finale            {self.track_record.iloc[-1]:>10.2f}",
            f"  Rendement total          {metrics['total_return']:>10.2%}",
            f"  Rendement annualisé      {metrics['annualised_return']:>10.2%}",
            f"  Volatilité annualisée    {metrics['annualised_volatility']:>10.2%}",
            f"  Ratio de Sharpe          {metrics['sharpe_ratio']:>10.2f}",
            f"  Perte maximale           {metrics['max_drawdown']:>10.2%}",
            f"  Rééquilibrages           {len(self.target_weights):>10}",
            f"  Exclusions pour capi.     {self.exclusions['reason'].eq('missing_market_cap').sum():>9}",
            "  Derniers poids cibles    " + ", ".join(f"{t} {w:.1%}" for t, w in last_weights.items()),
        ])
