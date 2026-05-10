from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .data import DataValidationError


MINUTE_REQUIRED_COLUMNS = {"datetime", "symbol", "open", "high", "low", "close", "volume", "amount"}
MINUTE_PRICE_COLUMNS = ("open", "high", "low", "close")


@dataclass(frozen=True, slots=True)
class MinuteBar:
    datetime: dt.datetime
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float


class MinuteMarketData:
    def __init__(self, bars: Iterable[MinuteBar]):
        ordered = sorted(bars, key=lambda item: (item.datetime, item.symbol))
        self._bars: dict[tuple[dt.datetime, str], MinuteBar] = {}
        for bar in ordered:
            key = (bar.datetime, bar.symbol)
            if key in self._bars:
                raise DataValidationError(f"duplicate datetime-symbol row: {bar.datetime} {bar.symbol}")
            self._validate_bar(bar)
            self._bars[key] = bar
        self.datetimes = sorted({bar.datetime for bar in ordered})
        self.symbols = sorted({bar.symbol for bar in ordered})

    def get_bar(self, timestamp: dt.datetime, symbol: str) -> MinuteBar:
        return self._bars[(timestamp, symbol)]

    @staticmethod
    def _validate_bar(bar: MinuteBar) -> None:
        for name in MINUTE_PRICE_COLUMNS:
            if getattr(bar, name) <= 0:
                raise DataValidationError(f"{name} must be positive for {bar.datetime} {bar.symbol}")
        if bar.volume < 0:
            raise DataValidationError(f"volume cannot be negative for {bar.datetime} {bar.symbol}")
        if bar.amount < 0:
            raise DataValidationError(f"amount cannot be negative for {bar.datetime} {bar.symbol}")
        if not bar.symbol:
            raise DataValidationError("symbol cannot be empty")


def load_minute_bars_csv(path: str | Path) -> MinuteMarketData:
    csv_path = Path(path)
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = MINUTE_REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise DataValidationError(f"missing required columns: {', '.join(sorted(missing))}")
        return MinuteMarketData(_parse_row(row, index + 2) for index, row in enumerate(reader))


def _parse_row(row: dict[str, str], line_number: int) -> MinuteBar:
    try:
        return MinuteBar(
            datetime=_parse_datetime(row["datetime"]),
            symbol=row["symbol"].strip(),
            open=_parse_float(row["open"], "open", line_number),
            high=_parse_float(row["high"], "high", line_number),
            low=_parse_float(row["low"], "low", line_number),
            close=_parse_float(row["close"], "close", line_number),
            volume=_parse_float(row["volume"], "volume", line_number),
            amount=_parse_float(row["amount"], "amount", line_number),
        )
    except KeyError as exc:
        raise DataValidationError(f"missing field on line {line_number}: {exc.args[0]}") from exc


def _parse_datetime(value: str) -> dt.datetime:
    text = value.strip().replace("T", " ")
    if len(text) == 16:
        text = f"{text}:00"
    return dt.datetime.fromisoformat(text)


def _parse_float(value: str, name: str, line_number: int) -> float:
    try:
        return float(value)
    except ValueError as exc:
        raise DataValidationError(f"{name} is not numeric on line {line_number}") from exc
