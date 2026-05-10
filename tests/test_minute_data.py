import csv
import datetime as dt

import pytest

from quant_platform.data import DataValidationError
from quant_platform.minute_data import load_minute_bars_csv


HEADER = ["datetime", "symbol", "open", "high", "low", "close", "volume", "amount"]


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)


def test_load_minute_bars_normalizes_types_and_sorts(tmp_path):
    path = tmp_path / "minute.csv"
    write_rows(
        path,
        [
            {
                "datetime": "2026-01-05 09:31:00",
                "symbol": "000001.XSHE",
                "open": "10.1",
                "high": "10.2",
                "low": "10.0",
                "close": "10.2",
                "volume": "1200",
                "amount": "12240",
            },
            {
                "datetime": "2026-01-05 09:30:00",
                "symbol": "000001.XSHE",
                "open": "10",
                "high": "10.1",
                "low": "9.9",
                "close": "10.1",
                "volume": "1000",
                "amount": "10100",
            },
        ],
    )

    data = load_minute_bars_csv(path)

    assert data.datetimes == [dt.datetime(2026, 1, 5, 9, 30), dt.datetime(2026, 1, 5, 9, 31)]
    assert data.symbols == ["000001.XSHE"]
    assert data.get_bar(dt.datetime(2026, 1, 5, 9, 30), "000001.XSHE").close == 10.1


def test_load_minute_bars_accepts_utf8_sig_header(tmp_path):
    path = tmp_path / "minute.csv"
    path.write_text(
        "datetime,symbol,open,high,low,close,volume,amount\n"
        "2026-01-05 09:30:00,000001.XSHE,10,10.1,9.9,10.1,1000,10100\n",
        encoding="utf-8-sig",
    )

    data = load_minute_bars_csv(path)

    assert data.get_bar(dt.datetime(2026, 1, 5, 9, 30), "000001.XSHE").close == 10.1


def test_load_minute_bars_rejects_duplicate_datetime_symbol(tmp_path):
    path = tmp_path / "minute.csv"
    row = {
        "datetime": "2026-01-05 09:30:00",
        "symbol": "000001.XSHE",
        "open": "10",
        "high": "10.1",
        "low": "9.9",
        "close": "10.1",
        "volume": "1000",
        "amount": "10100",
    }
    write_rows(path, [row, row])

    with pytest.raises(DataValidationError, match="duplicate"):
        load_minute_bars_csv(path)
