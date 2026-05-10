from __future__ import annotations

import csv
from pathlib import Path

from .data import DailyBar, MarketData


QLIB_FIELDS = ["symbol", "date", "open", "close", "high", "low", "volume", "factor"]


def export_qlib_csv(data: MarketData, output_dir: str | Path) -> list[Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    exported: list[Path] = []

    for symbol in data.symbols:
        qlib_symbol = to_qlib_symbol(symbol)
        path = destination / f"{qlib_symbol}.csv"
        rows = [data.get_bar(date, symbol) for date in data.dates if data.has_bar(date, symbol)]
        _write_symbol_csv(path, qlib_symbol, rows)
        exported.append(path)
    return sorted(exported, key=lambda path: path.name)


def to_qlib_symbol(symbol: str) -> str:
    normalized = symbol.strip().upper()
    if normalized.endswith(".XSHE"):
        return f"sz{normalized[:6]}"
    if normalized.endswith(".XSHG"):
        return f"sh{normalized[:6]}"
    if normalized.endswith(".SZ"):
        return f"sz{normalized[:6]}"
    if normalized.endswith(".SH"):
        return f"sh{normalized[:6]}"
    return normalized.lower()


def _write_symbol_csv(path: Path, qlib_symbol: str, rows: list[DailyBar]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=QLIB_FIELDS)
        writer.writeheader()
        for bar in rows:
            writer.writerow(
                {
                    "symbol": qlib_symbol,
                    "date": bar.date.isoformat(),
                    "open": str(bar.open),
                    "close": str(bar.close),
                    "high": str(bar.high),
                    "low": str(bar.low),
                    "volume": str(bar.volume),
                    "factor": "1.0",
                }
            )

