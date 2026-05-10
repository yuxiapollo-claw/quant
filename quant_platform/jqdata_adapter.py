from __future__ import annotations

import csv
import datetime as dt
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Protocol

from .data import DailyBar


CANONICAL_HEADER = [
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
]

JQDATA_PRICE_FIELDS = [
    "open",
    "close",
    "high",
    "low",
    "volume",
    "money",
    "pre_close",
    "paused",
    "high_limit",
    "low_limit",
]


class JQDataSdk(Protocol):
    def auth(self, username: str, password: str) -> Any:
        ...

    def get_price(
        self,
        securities: list[str],
        start_date: str,
        end_date: str,
        frequency: str,
        fields: list[str],
        fq: str,
        panel: bool,
    ) -> Any:
        ...

    def get_extras(self, field: str, securities: list[str], start_date: str, end_date: str, df: bool) -> Any:
        ...


@dataclass(slots=True)
class JQDataDailyClient:
    username: str
    password: str
    sdk: JQDataSdk | None = None
    _authenticated: bool = False

    def fetch_daily_bars(
        self,
        symbols: Iterable[str],
        start: dt.date,
        end: dt.date,
        *,
        fq: str = "pre",
    ) -> list[DailyBar]:
        symbol_list = [symbol.strip().upper() for symbol in symbols if symbol.strip()]
        if not symbol_list:
            return []
        sdk = self._sdk()
        price_data = sdk.get_price(
            symbol_list,
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="daily",
            fields=JQDATA_PRICE_FIELDS,
            fq=fq,
            panel=False,
        )
        st_data = sdk.get_extras("is_st", symbol_list, start.isoformat(), end.isoformat(), df=False)
        bars: list[DailyBar] = []
        for symbol in symbol_list:
            frame = _extract_symbol_frame(price_data, symbol)
            for index, row in frame.iterrows():
                bar_date = _coerce_date(row.get("date", index))
                bars.append(_row_to_bar(symbol, bar_date, row, _lookup_extra(st_data, symbol, bar_date)))
        return sorted(bars, key=lambda bar: (bar.date, bar.symbol))

    def _sdk(self) -> JQDataSdk:
        sdk = self.sdk or load_jqdatasdk()
        if not self._authenticated:
            sdk.auth(self.username, self.password)
            self._authenticated = True
        return sdk


def export_jqdata_daily_to_canonical(
    client: JQDataDailyClient,
    symbols: Iterable[str],
    start: dt.date,
    end: dt.date,
    output_path: str | Path,
    *,
    fq: str = "pre",
) -> int:
    bars = client.fetch_daily_bars(symbols, start, end, fq=fq)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CANONICAL_HEADER)
        writer.writeheader()
        for bar in bars:
            writer.writerow(_bar_to_csv_row(bar))
    return len(bars)


def load_jqdatasdk() -> JQDataSdk:
    try:
        import jqdatasdk
    except ImportError as exc:
        raise RuntimeError("jqdatasdk is required for JQData ingestion") from exc
    return jqdatasdk


def _extract_symbol_frame(price_data: Any, symbol: str) -> Any:
    if isinstance(price_data, dict):
        return price_data[symbol]
    try:
        return price_data.loc[symbol]
    except Exception as exc:
        raise RuntimeError(f"cannot extract JQData price frame for {symbol}") from exc


def _row_to_bar(symbol: str, date: dt.date, row: Any, is_st: bool) -> DailyBar:
    return DailyBar(
        date=date,
        symbol=symbol,
        open=float(row["open"]),
        high=float(row["high"]),
        low=float(row["low"]),
        close=float(row["close"]),
        volume=float(row["volume"]),
        amount=float(row["money"]),
        pre_close=float(row["pre_close"]),
        paused=bool(row["paused"]),
        is_st=bool(is_st),
        limit_up=float(row["high_limit"]),
        limit_down=float(row["low_limit"]),
    )


def _lookup_extra(extra_data: Any, symbol: str, date: dt.date) -> bool:
    if extra_data is None:
        return False
    try:
        values = extra_data[symbol]
    except (KeyError, TypeError):
        return False
    if isinstance(values, dict):
        return bool(values.get(date, values.get(date.isoformat(), False)))
    try:
        return bool(values.loc[date])
    except Exception:
        return False


def _bar_to_csv_row(bar: DailyBar) -> dict[str, str]:
    values = asdict(bar)
    values["date"] = bar.date.isoformat()
    values["paused"] = "true" if bar.paused else "false"
    values["is_st"] = "true" if bar.is_st else "false"
    return {field: values[field] for field in CANONICAL_HEADER}


def _coerce_date(value: Any) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value)[:10])

