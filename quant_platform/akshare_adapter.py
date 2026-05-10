from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Protocol

from .data import DailyBar
from .jqdata_adapter import CANONICAL_HEADER, _bar_to_csv_row


class AKShareSdk(Protocol):
    def stock_zh_a_hist(self, symbol: str, period: str, start_date: str, end_date: str, adjust: str) -> Any:
        ...


@dataclass(slots=True)
class AKShareDailyClient:
    sdk: AKShareSdk | None = None

    def fetch_daily_bars(
        self,
        symbols: Iterable[str],
        start: dt.date,
        end: dt.date,
        *,
        adjust: str = "qfq",
    ) -> list[DailyBar]:
        sdk = self.sdk or load_akshare()
        bars: list[DailyBar] = []
        for symbol in [item.strip().upper() for item in symbols if item.strip()]:
            frame = sdk.stock_zh_a_hist(
                symbol=_to_akshare_symbol(symbol),
                period="daily",
                start_date=_format_akshare_date(start),
                end_date=_format_akshare_date(end),
                adjust=adjust,
            )
            for _, row in frame.iterrows():
                bars.append(_row_to_bar(symbol, row))
        return sorted(bars, key=lambda bar: (bar.date, bar.symbol))


def export_akshare_daily_to_canonical(
    client: AKShareDailyClient,
    symbols: Iterable[str],
    start: dt.date,
    end: dt.date,
    output_path: str | Path,
    *,
    adjust: str = "qfq",
) -> int:
    import csv

    bars = client.fetch_daily_bars(symbols, start, end, adjust=adjust)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CANONICAL_HEADER)
        writer.writeheader()
        for bar in bars:
            writer.writerow(_bar_to_csv_row(bar))
    return len(bars)


def load_akshare() -> AKShareSdk:
    try:
        import akshare
    except ImportError as exc:
        raise RuntimeError("akshare is required for AKShare ingestion") from exc
    return akshare


def _row_to_bar(symbol: str, row: Any) -> DailyBar:
    close = float(row["收盘"])
    change = float(row.get("涨跌额", 0.0) or 0.0)
    pre_close = close - change
    if pre_close <= 0:
        pre_close = close
    is_st = "ST" in str(row.get("股票简称", "")).upper()
    limit_rate = 0.05 if is_st else 0.10
    return DailyBar(
        date=_coerce_date(row["日期"]),
        symbol=symbol,
        open=float(row["开盘"]),
        high=float(row["最高"]),
        low=float(row["最低"]),
        close=close,
        volume=float(row["成交量"]),
        amount=float(row["成交额"]),
        pre_close=round(pre_close, 4),
        paused=False,
        is_st=is_st,
        limit_up=round(pre_close * (1 + limit_rate), 4),
        limit_down=round(pre_close * (1 - limit_rate), 4),
    )


def _to_akshare_symbol(symbol: str) -> str:
    normalized = symbol.strip().upper()
    if "." in normalized:
        return normalized.split(".", 1)[0]
    return normalized


def _format_akshare_date(value: dt.date) -> str:
    return value.strftime("%Y%m%d")


def _coerce_date(value: Any) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value)[:10])

