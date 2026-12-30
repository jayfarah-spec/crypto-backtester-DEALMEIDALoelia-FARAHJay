"""Regroupe les erreurs propres au projet."""


class BacktestError(Exception):
    """Permet d’intercepter toutes les erreurs du moteur."""


class ConfigError(BacktestError):
    """Un paramètre est absent ou invalide."""


class ApiError(BacktestError):
    """La réponse de Binance ou de CoinGecko est inutilisable."""


class RateLimitError(ApiError):
    """Le service a reçu trop de requêtes. On peut réessayer plus tard."""


class ConstraintError(BacktestError):
    """La répartition demandée est impossible."""


class MissingDataError(BacktestError):
    """Une observation ou un fichier manque ou ne peut pas être utilisé."""


class MarketCapHistoryError(MissingDataError):
    """La période commence avant les premières capitalisations disponibles."""
