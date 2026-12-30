"""Applique les limites prévues après le calcul des poids."""

from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtester.exceptions import ConfigError, ConstraintError
from crypto_backtester.utils import register

CONSTRAINTS = {}
TOLERANCE = 1e-9  # Marge pour les erreurs d’arrondi.


class Constraint(ABC):
    """Définit la règle commune aux contraintes."""

    @abstractmethod
    def apply(self, weights: pd.Series) -> pd.Series:
        """Renvoie des poids positifs ou nuls dont la somme vaut un."""


@register(CONSTRAINTS, "max_weight")
class MaxWeight(Constraint):
    """Répartit l’excédent entre les autres actifs au prorata de leur poids."""

    def __init__(self, max_weight: float):
        if type(max_weight) not in (int, float) or not 0 < max_weight <= 1:
            raise ConfigError(f"max_weight must be between 0 and 1, got {max_weight}")
        self.max_weight = max_weight

    def apply(self, weights):
        # Un actif de poids nul ne peut pas recevoir une part proportionnelle.
        active = (weights > 0).sum()
        if self.max_weight * active < 1 - TOLERANCE:
            raise ConstraintError(f"{active} active assets capped at {self.max_weight:.0%} cannot reach 100%")
        weights = weights.astype(float).copy()
        capped = pd.Series(False, index=weights.index)
        # Après redistribution, un autre actif peut dépasser le plafond.
        while (weights > self.max_weight + TOLERANCE).any():
            capped = capped | (weights > self.max_weight)
            weights[capped] = self.max_weight
            remaining = 1 - weights[capped].sum()
            weights[~capped] *= remaining / weights[~capped].sum()
        return weights


if __name__ == "__main__":
    demo_weights = pd.Series({"BTC": 0.50, "ETH": 0.30, "SOL": 0.12, "ADA": 0.08})
    print(MaxWeight(0.35).apply(demo_weights))  # Poids attendus en pourcentage : 35, 35, 18 et 12.
