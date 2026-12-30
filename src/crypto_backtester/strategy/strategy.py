"""La stratégie sélectionne les actifs, calcule leurs poids et applique les contraintes."""

import math
from dataclasses import dataclass

import pandas as pd

from crypto_backtester.exceptions import ConfigError, ConstraintError
from crypto_backtester.market_data import MarketData
from crypto_backtester.strategy.constraints import CONSTRAINTS, Constraint
from crypto_backtester.strategy.signals import SIGNALS, Signal
from crypto_backtester.strategy.weightings import WEIGHTINGS, Weighting
from crypto_backtester.utils import check_integer, check_keys, create


@dataclass(frozen=True)
class Filter:
    """Garde les actifs les mieux classés par le signal."""

    signal: Signal
    top_n: int

    def __post_init__(self):
        check_integer("top_n", self.top_n, minimum=1)

    @classmethod
    def from_config(cls, params: dict) -> "Filter":
        """Construit un filtre à partir de ses paramètres."""
        check_keys("filter", params, {"signal", "top_n"}, set())
        return cls(create(SIGNALS, params["signal"]), params["top_n"])

    def select(self, data: MarketData) -> MarketData:
        """Limite les données aux actifs retenus."""
        signals = self.signal.generate_signals(data)
        if (not isinstance(signals, pd.Series) or not signals.index.is_unique
                or set(signals.index) != set(data.prices.columns)
                or signals.dtype.kind not in "iuf" or signals.isna().any()
                or not signals.map(math.isfinite).all()):
            raise ConstraintError("Expected a finite signal for every eligible ticker")
        # En cas d’égalité, on départage les symboles par ordre alphabétique.
        selected = signals.sort_index().nlargest(self.top_n).index.tolist()
        return data.restrict_to(selected)


class Strategy:
    """Applique les filtres dans l’ordre avant de répartir le capital."""

    def __init__(self, filters: list[Filter], weighting: Weighting, constraints: list[Constraint]):
        self.filters = filters
        self.weighting = weighting
        self.constraints = constraints

    @classmethod
    def from_config(cls, params: dict) -> "Strategy":
        """Construit la stratégie décrite dans le dictionnaire."""
        check_keys("strategy", params, {"filters", "weighting"}, {"constraints"})
        constraints = params.get("constraints", [])
        if not isinstance(params["filters"], list) or not isinstance(constraints, list):
            raise ConfigError("strategy: 'filters' and 'constraints' must be lists")
        return cls(
            filters=[Filter.from_config(item) for item in params["filters"]],
            weighting=create(WEIGHTINGS, params["weighting"]),
            constraints=[create(CONSTRAINTS, constraint) for constraint in constraints],
        )

    @property
    def data_bricks(self) -> list[Signal | Weighting]:
        """Réunit les signaux et la règle de pondération qui utilisent les données."""
        return [item.signal for item in self.filters] + [self.weighting]

    @property
    def lookback(self) -> int:
        """Retient la plus longue fenêtre de calcul."""
        return max(brick.lookback for brick in self.data_bricks)

    @property
    def needs_market_cap(self) -> bool:
        """Vérifie si une étape exige les capitalisations."""
        return any(brick.needs_market_cap for brick in self.data_bricks)

    def compute_weights(self, data: MarketData) -> pd.Series:
        """Calcule les poids cibles à partir des seules données disponibles."""
        # Chaque filtre travaille sur les actifs retenus à l’étape précédente.
        for item in self.filters:
            data = item.select(data)
        weights = self.weighting.compute_weights(data)
        validate_weights(weights, data.prices.columns)
        for constraint in self.constraints:
            weights = constraint.apply(weights)
            validate_weights(weights, data.prices.columns)
        return weights


def validate_weights(weights: pd.Series, tickers: pd.Index) -> None:
    """Vérifie les poids à chaque étape, y compris pour les nouvelles classes."""
    if not isinstance(weights, pd.Series) or not weights.index.is_unique:
        raise ConstraintError("Expected one weight per ticker")
    if not weights.index.isin(tickers).all():
        raise ConstraintError("A weight refers to an asset outside the selection")
    if weights.dtype.kind not in "iuf" or weights.isna().any():
        raise ConstraintError("Expected numerical weights with no missing values")
    if not weights.map(math.isfinite).all() or (weights < 0).any():
        raise ConstraintError("Expected finite non-negative weights")
    if not math.isclose(weights.sum(), 1.0, abs_tol=1e-9):
        raise ConstraintError("Weights must sum to one")
