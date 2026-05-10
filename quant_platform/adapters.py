from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .data import REQUIRED_COLUMNS, DataValidationError


Transform = Callable[[str], str]


@dataclass(frozen=True, slots=True)
class FieldMapping:
    columns: Mapping[str, str]
    transforms: Mapping[str, Transform]

    @classmethod
    def tushare_daily(cls) -> "FieldMapping":
        return cls(
            columns={
                "date": "trade_date",
                "symbol": "ts_code",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "vol",
                "amount": "amount",
                "pre_close": "pre_close",
                "paused": "paused",
                "is_st": "is_st",
                "limit_up": "up_limit",
                "limit_down": "down_limit",
            },
            transforms={
                "date": normalize_date,
                "symbol": normalize_a_share_symbol,
                "paused": normalize_bool_text,
                "is_st": normalize_bool_text,
            },
        )

    @classmethod
    def canonical(cls) -> "FieldMapping":
        return cls(
            columns={column: column for column in REQUIRED_COLUMNS},
            transforms={
                "date": normalize_date,
                "symbol": normalize_a_share_symbol,
                "paused": normalize_bool_text,
                "is_st": normalize_bool_text,
            },
        )


def normalize_csv_to_canonical(
    source_path: str | Path,
    destination_path: str | Path,
    mapping: FieldMapping,
) -> int:
    source = Path(source_path)
    destination = Path(destination_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with source.open(newline="", encoding="utf-8") as input_handle:
        reader = csv.DictReader(input_handle)
        fieldnames = set(reader.fieldnames or [])
        missing = [source_column for source_column in mapping.columns.values() if source_column not in fieldnames]
        if missing:
            raise DataValidationError(f"missing source column: {', '.join(sorted(missing))}")

        with destination.open("w", newline="", encoding="utf-8") as output_handle:
            writer = csv.DictWriter(output_handle, fieldnames=sorted(REQUIRED_COLUMNS))
            writer.writeheader()
            rows_written = 0
            for row in reader:
                writer.writerow(_normalize_row(row, mapping))
                rows_written += 1
    return rows_written


def _normalize_row(row: Mapping[str, str], mapping: FieldMapping) -> dict[str, str]:
    normalized = {}
    for canonical_name in sorted(REQUIRED_COLUMNS):
        source_name = mapping.columns[canonical_name]
        value = row[source_name]
        transform = mapping.transforms.get(canonical_name, strip_text)
        normalized[canonical_name] = transform(value)
    return normalized


def normalize_date(value: str) -> str:
    text = value.strip()
    if len(text) == 8 and text.isdigit():
        return dt.date(int(text[:4]), int(text[4:6]), int(text[6:8])).isoformat()
    return dt.date.fromisoformat(text).isoformat()


def normalize_a_share_symbol(value: str) -> str:
    text = value.strip().upper()
    if text.endswith(".SZ"):
        return f"{text[:6]}.XSHE"
    if text.endswith(".SH"):
        return f"{text[:6]}.XSHG"
    return text


def normalize_bool_text(value: str) -> str:
    text = value.strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return "true"
    if text in {"0", "false", "no", "n", ""}:
        return "false"
    raise DataValidationError(f"invalid boolean value: {value}")


def strip_text(value: str) -> str:
    return value.strip()

