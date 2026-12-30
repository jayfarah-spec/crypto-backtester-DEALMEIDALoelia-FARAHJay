"""Les deux sources utilisent le même format de fichier."""

import csv
from pathlib import Path

import pandas as pd

from crypto_backtester.exceptions import MissingDataError


def read_table(path: Path, columns: list[str] | None = None) -> pd.DataFrame:
    """Lit les identifiants ou les observations quotidiennes."""
    try:
        # Sans ce contrôle, pandas renommerait les colonnes en double.
        with path.open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream), [])
        if not header or len(header) != len(set(header)):
            raise ValueError("Missing or repeated column names")
        if columns is not None:
            rows = pd.read_csv(path, usecols=columns, dtype=str, keep_default_na=False)
            if rows.empty or any(rows[col].str.strip().eq("").any() for col in columns):
                raise ValueError("Empty identifier")
            return rows

        data = pd.read_csv(path, index_col="date", dtype=str)
        data.index = pd.to_datetime(data.index, format="%Y-%m-%d")
        if data.empty or data.index.hasnans or not data.index.is_unique:
            raise ValueError("Missing or repeated dates")
        return data.astype(float).sort_index()
    except (OSError, ValueError, TypeError, csv.Error, OverflowError) as error:
        raise MissingDataError(f"Cannot read {path}: {error}") from error


def read_coin_ids(path: Path) -> dict[str, str]:
    coins = read_table(path, ["ticker", "coin_id"])
    # Deux identifiants pour le même symbole rendraient la sélection ambiguë.
    if not coins["ticker"].is_unique:
        raise MissingDataError(f"Duplicate ticker in {path}")
    return dict(zip(coins["ticker"], coins["coin_id"]))


def save_table(data: pd.DataFrame, path: Path, *, index: bool = False) -> None:
    """Remplace l’ancien fichier une fois l’écriture terminée."""
    temporary = path.with_suffix(".csv.tmp")
    try:
        data.to_csv(temporary, index=index)
        temporary.replace(path)
    except (OSError, ValueError) as error:
        raise MissingDataError(f"Cannot save {path}: {error}") from error
