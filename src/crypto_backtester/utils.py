"""Regroupe les contrôles, la création des objets et la gestion des nouvelles tentatives."""

import functools
import time

from crypto_backtester.exceptions import ConfigError, RateLimitError


def register(registry: dict, name: str):
    """Associe un nom de configuration à une classe."""
    def decorator(cls):
        if name in registry and registry[name] is not cls:
            raise ConfigError(f"Already registered: {name!r}")
        registry[name] = cls
        return cls
    return decorator


def create(registry: dict, params: dict):
    """Crée l’objet demandé avec les paramètres restants."""
    if not isinstance(params, dict):
        raise ConfigError(f"Expected a dictionary with a 'name', got {params!r}")
    name = params.get("name")
    if not isinstance(name, str) or name not in registry:
        raise ConfigError(f"Unknown name {name!r}. Available: {sorted(registry)}")
    arguments = {key: value for key, value in params.items() if key != "name"}
    try:
        return registry[name](**arguments)
    except TypeError as error:
        raise ConfigError(f"Invalid parameters for {name!r}: {error}") from error


def check_keys(section: str, params: dict, required: set, optional: set) -> None:
    """Détecte les clés manquantes et les fautes de frappe."""
    if not isinstance(params, dict):
        raise ConfigError(f"{section} must be a dictionary, got {params!r}")
    missing = required - set(params)
    unknown = set(params) - required - optional
    if missing or unknown:
        raise ConfigError(f"{section}: missing keys {sorted(missing)}, unknown keys {sorted(unknown)}")


def check_integer(name: str, value: int, minimum: int) -> None:
    """Vérifie que la valeur est un entier assez grand."""
    if type(value) is not int or value < minimum:  # Un contrôle avec isinstance accepterait aussi les booléens.
        raise ConfigError(f"{name} must be an integer >= {minimum}, got {value!r}")


def retry(attempts: int, wait_seconds: float):
    """Réessaie uniquement quand le service limite les appels."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for _ in range(attempts - 1):
                try:
                    return func(*args, **kwargs)
                except RateLimitError:
                    time.sleep(wait_seconds)
            return func(*args, **kwargs)  # La dernière erreur est transmise à l’appelant.
        return wrapper
    return decorator
