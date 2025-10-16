"""BMF ingestion and filtering helpers."""
from __future__ import annotations

import csv
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Sequence, Set

try:  # pragma: no cover - optional dependency
    import pandas as pd  # type: ignore

    _HAS_PANDAS = True
except Exception:  # pragma: no cover - pandas missing
    pd = None  # type: ignore
    _HAS_PANDAS = False

from .ntee_codes import is_target_ntee, priority

logger = logging.getLogger(__name__)


REQUIRED_COLUMNS = {
    "EIN": "EIN",
    "PRIMARY_NAME": "NAME",
    "NAME": "NAME",
    "CITY": "CITY",
    "STATE": "STATE",
    "STATE_ABBREV": "STATE",
    "NTEE_CD": "NTEECD",
    "NTEE": "NTEECD",
    "NTEECD": "NTEECD",
}


RENAMED_COLUMNS = {
    "PRIMARY_NAME": "NAME",
    "NTEE_CD": "NTEECD",
    "STATE_ABBREV": "STATE",
}


DEFAULT_COLUMNS = ["EIN", "NAME", "CITY", "STATE", "NTEECD"]


@dataclass
class SimpleSeries(Mapping[str, str]):
    """Lightweight stand-in for a pandas Series."""

    data: dict

    def __getitem__(self, item: str) -> str:
        return self.data[item]

    def get(self, item: str, default: str | None = None) -> str | None:  # pragma: no cover
        return self.data.get(item, default)

    def __iter__(self):  # pragma: no cover - not used in tests
        return iter(self.data)

    def __len__(self) -> int:  # pragma: no cover - trivial
        return len(self.data)


class SimpleDataFrame:
    """Minimal subset of the pandas DataFrame API used in this project."""

    def __init__(self, rows: Sequence[dict]):
        self._rows: List[dict] = [dict(row) for row in rows]

    def head(self, n: Optional[int] = None) -> "SimpleDataFrame":
        if n is None:
            return SimpleDataFrame(self._rows)
        return SimpleDataFrame(self._rows[: max(n, 0)])

    def iterrows(self) -> Iterator[tuple[int, SimpleSeries]]:
        for idx, row in enumerate(self._rows):
            yield idx, SimpleSeries(row)

    def __len__(self) -> int:  # pragma: no cover - trivial
        return len(self._rows)

    def to_rows(self) -> List[dict]:
        return [dict(row) for row in self._rows]


def load_bmf(path: str | Path):
    """Load the IRS EO BMF CSV and normalize core columns."""

    path = Path(path)

    if _HAS_PANDAS:
        df = pd.read_csv(path, dtype=str)
        df = _normalize_columns(df)
        logger.info("Loaded %s rows from %s", len(df), path)
        return df

    logger.warning(
        "pandas not installed; using simplified CSV loader for %s", path
    )
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [_normalize_row(row) for row in reader if row]
    logger.info("Loaded %s rows from %s (simple parser)", len(rows), path)
    return SimpleDataFrame(rows)


def _normalize_columns(df: "pd.DataFrame") -> "pd.DataFrame":
    cols = {col: col for col in df.columns}
    for src, dst in RENAMED_COLUMNS.items():
        if src in df.columns:
            cols[src] = dst
    df = df.rename(columns=cols)

    missing = [col for col in DEFAULT_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = df[DEFAULT_COLUMNS].copy()
    df["EIN"] = df["EIN"].str.zfill(9)
    for col in ["NAME", "CITY", "STATE", "NTEECD"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    return df


def _normalize_row(row: dict) -> dict:
    normalized = {col: "" for col in DEFAULT_COLUMNS}
    for src, dst in REQUIRED_COLUMNS.items():
        if src in row and not normalized[dst]:
            normalized[dst] = (row.get(src) or "").strip()
    normalized["EIN"] = normalized["EIN"].zfill(9)
    return normalized


def filter_by_ntee(
    df,
    states: Optional[Iterable[str]] = None,
) -> object:
    """Filter dataframe by target NTEE codes and optional states."""
    states_set: Set[str] = set(s.strip().upper() for s in states or [] if s)
    if _HAS_PANDAS and isinstance(df, pd.DataFrame):
        mask_ntee = df["NTEECD"].apply(is_target_ntee)
        if states_set:
            mask_state = df["STATE"].str.upper().isin(states_set)
        else:
            mask_state = True
        filtered = df[mask_ntee & mask_state].copy()
        filtered["NTEE_PRIORITY"] = filtered["NTEECD"].apply(priority)
        filtered = filtered.sort_values("NTEE_PRIORITY", ascending=False)
        logger.info(
            "Filtered to %s rows (states=%s)",
            len(filtered),
            ",".join(sorted(states_set)) if states_set else "ALL",
        )
        return filtered

    rows = []
    for row in _iter_rows(df):
        ntee = row.get("NTEECD", "")
        state = row.get("STATE", "").upper()
        if not is_target_ntee(ntee):
            continue
        if states_set and state not in states_set:
            continue
        normalized = dict(row)
        normalized["NTEE_PRIORITY"] = priority(ntee)
        rows.append(normalized)

    rows.sort(key=lambda r: r.get("NTEE_PRIORITY", 0), reverse=True)
    result = SimpleDataFrame(rows)
    logger.info(
        "Filtered to %s rows (states=%s) [simple parser]",
        len(result),
        ",".join(sorted(states_set)) if states_set else "ALL",
    )
    return result


def _iter_rows(df) -> Iterator[dict]:
    if isinstance(df, SimpleDataFrame):
        for row in df.to_rows():
            yield row
    elif isinstance(df, list):  # pragma: no cover - defensive
        for row in df:
            yield dict(row)
    else:  # pragma: no cover - unexpected type
        raise TypeError("Unsupported dataframe type without pandas installed")


__all__ = ["load_bmf", "filter_by_ntee"]
