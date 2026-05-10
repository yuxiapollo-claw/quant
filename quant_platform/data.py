from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class DataValidationError(ValueError):
    """Raised when canonical market data is malformed."""


REQUIRED_COLUMNS = {
    "date",
    "symbol",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "pre_close",
    "paused",
    "is_st",
    "limit_up",
    "limit_down",
}

PRICE_COLUMNS = ("open", "high", "low", "close", "pre_close", "limit_up", "limit_down")


@dataclass(frozen=True, slots=True)
class DailyBar:
    date: dt.date
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float
    pre_close: float
    paused: bool
    is_st: bool
    limit_up: float
    limit_down: float


class MarketData:
    def __init__(self, bars: Iterable[DailyBar]):
        ordered = sorted(bars, key=lambda item: (item.date, item.symbol))
        self._bars: dict[tuple[dt.date, str], DailyBar] = {}
        for bar in ordered:
            key = (bar.date, bar.symbol)
            if key in self._bars:
                raise DataValidationError(f"duplicate date-symbol row: {bar.date} {bar.symbol}")
            self._validate_bar(bar)
            self._bars[key] = bar

        self.dates = sorted({bar.date for bar in ordered})
        self.symbols = sorted({bar.symbol for bar in ordered})

    def get_bar(self, date: dt.date, symbol: str) -> DailyBar:
        return self._bars[(date, symbol)]

    def bars_for_date(self, date: dt.date) -> list[DailyBar]:
        return [bar for (bar_date, _), bar in self._bars.items() if bar_date == date]

    def has_bar(self, date: dt.date, symbol: str) -> bool:
        return (date, symbol) in self._bars

    @staticmethod
    def _validate_bar(bar: DailyBar) -> None:
        for name in PRICE_COLUMNS:
            if getattr(bar, name) <= 0:
                raise DataValidationError(f"{name} must be positive for {bar.date} {bar.symbol}")
        if bar.volume < 0:
            raise DataValidationError(f"volume cannot be negative for {bar.date} {bar.symbol}")
        if bar.amount < 0:
            raise DataValidationError(f"amount cannot be negative for {bar.date} {bar.symbol}")
        if not bar.symbol:
            raise DataValidationError("symbol cannot be empty")


def load_daily_bars_csv(path: str | Path) -> MarketData:
    csv_path = Path(path)
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise DataValidationError(f"missing required columns: {', '.join(sorted(missing))}")
        return MarketData(_parse_row(row, index + 2) for index, row in enumerate(reader))


def _parse_row(row: dict[str, str], line_number: int) -> DailyBar:
    try:
        return DailyBar(
            date=dt.date.fromisoformat(row["date"]),
            symbol=row["symbol"].strip(),
            open=_parse_float(row["open"], "open", line_number),
            high=_parse_float(row["high"], "high", line_number),
            low=_parse_float(row["low"], "low", line_number),
            close=_parse_float(row["close"], "close", line_number),
            volume=_parse_float(row["volume"], "volume", line_number),
            amount=_parse_float(row["amount"], "amount", line_number),
            pre_close=_parse_float(row["pre_close"], "pre_close", line_number),
            paused=_parse_bool(row["paused"], "paused", line_number),
            is_st=_parse_bool(row["is_st"], "is_st", line_number),
            limit_up=_parse_float(row["limit_up"], "limit_up", line_number),
            limit_down=_parse_float(row["limit_down"], "limit_down", line_number),
        )
    except KeyError as exc:
        raise DataValidationError(f"missing field on line {line_number}: {exc.args[0]}") from exc
    except ValueError as exc:
        raise DataValidationError(f"invalid row on line {line_number}: {exc}") from exc


def _parse_float(value: str, name: str, line_number: int) -> float:
    try:
        return float(value)
    except ValueError as exc:
        raise DataValidationError(f"{name} is not numeric on line {line_number}") from exc


def _parse_bool(value: str, name: str, line_number: int) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y"}:
        return True
    if normalized in {"0", "false", "no", "n"}:
        return False
    raise DataValidationError(f"{name} is not boolean on line {line_number}")
