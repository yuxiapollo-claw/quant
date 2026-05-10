from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .adapters import normalize_a_share_symbol, normalize_bool_text
from .data import REQUIRED_COLUMNS, DataValidationError
from .jqdata_adapter import CANONICAL_HEADER
from .minute_data import MINUTE_REQUIRED_COLUMNS


Transform = Callable[[str], str]
MINUTE_HEADER = ["datetime", "symbol", "open", "high", "low", "close", "volume", "amount"]


@dataclass(frozen=True, slots=True)
class PTradeFieldMapping:
    columns: Mapping[str, str]
    transforms: Mapping[str, Transform]

    @classmethod
    def common_daily(cls) -> "PTradeFieldMapping":
        return cls(
            columns={
                "date": "time",
                "symbol": "code",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
                "amount": "money",
                "pre_close": "preclose",
                "paused": "paused",
                "is_st": "is_st",
                "limit_up": "high_limit",
                "limit_down": "low_limit",
            },
            transforms={
                "date": normalize_ptrade_date,
                "symbol": normalize_a_share_symbol,
                "paused": normalize_bool_text,
                "is_st": normalize_bool_text,
            },
        )

    @classmethod
    def common_minute(cls) -> "PTradeFieldMapping":
        return cls(
            columns={
                "datetime": "time",
                "symbol": "code",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
                "amount": "money",
            },
            transforms={
                "datetime": normalize_ptrade_datetime,
                "symbol": normalize_a_share_symbol,
            },
        )


def normalize_ptrade_daily_csv(
    source_path: str | Path,
    destination_path: str | Path,
    mapping: PTradeFieldMapping,
) -> int:
    return _normalize_csv(source_path, destination_path, mapping, CANONICAL_HEADER, REQUIRED_COLUMNS)


def normalize_ptrade_minute_csv(
    source_path: str | Path,
    destination_path: str | Path,
    mapping: PTradeFieldMapping,
) -> int:
    return _normalize_csv(source_path, destination_path, mapping, MINUTE_HEADER, MINUTE_REQUIRED_COLUMNS)


def normalize_ptrade_date(value: str) -> str:
    text = value.strip()
    if len(text) >= 10:
        return dt.date.fromisoformat(text[:10]).isoformat()
    if len(text) == 8 and text.isdigit():
        return dt.date(int(text[:4]), int(text[4:6]), int(text[6:8])).isoformat()
    return dt.date.fromisoformat(text).isoformat()


def normalize_ptrade_datetime(value: str) -> str:
    text = value.strip().replace("T", " ")
    if len(text) == 8 and text.isdigit():
        raise DataValidationError("minute datetime requires time, got date only")
    if len(text) == 16:
        text = f"{text}:00"
    return dt.datetime.fromisoformat(text).strftime("%Y-%m-%d %H:%M:%S")


def _normalize_csv(
    source_path: str | Path,
    destination_path: str | Path,
    mapping: PTradeFieldMapping,
    output_header: list[str],
    required_columns: set[str],
) -> int:
    source = Path(source_path)
    destination = Path(destination_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open(newline="", encoding="utf-8-sig") as input_handle:
        reader = csv.DictReader(input_handle)
        fieldnames = set(reader.fieldnames or [])
        missing = [source_column for source_column in mapping.columns.values() if source_column not in fieldnames]
        if missing:
            raise DataValidationError(f"missing source column: {', '.join(sorted(missing))}")
        if set(output_header) != required_columns:
            raise DataValidationError("output header does not match required columns")
        with destination.open("w", newline="", encoding="utf-8") as output_handle:
            writer = csv.DictWriter(output_handle, fieldnames=output_header)
            writer.writeheader()
            count = 0
            for row in reader:
                writer.writerow(_normalize_row(row, mapping, output_header))
                count += 1
    return count


def _normalize_row(row: Mapping[str, str], mapping: PTradeFieldMapping, output_header: list[str]) -> dict[str, str]:
    normalized = {}
    for canonical_name in output_header:
        source_name = mapping.columns[canonical_name]
        value = row[source_name]
        transform = mapping.transforms.get(canonical_name, strip_text)
        normalized[canonical_name] = transform(value)
    return normalized


def strip_text(value: str) -> str:
    return value.strip()
