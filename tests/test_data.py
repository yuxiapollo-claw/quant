import csv
import datetime as dt

import pytest

from quant_platform.data import DataValidationError, load_daily_bars_csv


HEADER = [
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


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)


def base_row(**overrides):
    row = {
        "date": "2026-01-05",
        "symbol": "000001.XSHE",
        "open": "10",
        "high": "10.6",
        "low": "9.9",
        "close": "10.5",
        "volume": "1000000",
        "amount": "10500000",
        "pre_close": "10",
        "paused": "false",
        "is_st": "false",
        "limit_up": "11",
        "limit_down": "9",
    }
    row.update(overrides)
    return row


def test_load_daily_bars_normalizes_types_and_orders_by_date_symbol(tmp_path):
    csv_path = tmp_path / "bars.csv"
    write_rows(
        csv_path,
        [
            base_row(date="2026-01-06", symbol="600000.XSHG", close="8.2"),
            base_row(date="2026-01-05", symbol="000001.XSHE", close="10.5"),
        ],
    )

    market_data = load_daily_bars_csv(csv_path)

    assert market_data.dates == [dt.date(2026, 1, 5), dt.date(2026, 1, 6)]
    assert market_data.symbols == ["000001.XSHE", "600000.XSHG"]
    first = market_data.get_bar(dt.date(2026, 1, 5), "000001.XSHE")
    assert first.close == 10.5
    assert first.paused is False
    assert first.is_st is False


def test_load_daily_bars_accepts_utf8_sig_header(tmp_path):
    csv_path = tmp_path / "bars.csv"
    csv_path.write_text(
        "date,symbol,open,high,low,close,volume,amount,pre_close,paused,is_st,limit_up,limit_down\n"
        "2026-01-05,000001.XSHE,10,10.6,9.9,10.5,1000000,10500000,10,false,false,11,9\n",
        encoding="utf-8-sig",
    )

    market_data = load_daily_bars_csv(csv_path)

    assert market_data.get_bar(dt.date(2026, 1, 5), "000001.XSHE").close == 10.5


def test_load_daily_bars_rejects_missing_required_columns(tmp_path):
    csv_path = tmp_path / "bars.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[name for name in HEADER if name != "limit_up"])
        writer.writeheader()
        writer.writerow({key: value for key, value in base_row().items() if key != "limit_up"})

    with pytest.raises(DataValidationError, match="limit_up"):
        load_daily_bars_csv(csv_path)


def test_load_daily_bars_rejects_duplicate_date_symbol(tmp_path):
    csv_path = tmp_path / "bars.csv"
    write_rows(csv_path, [base_row(), base_row()])

    with pytest.raises(DataValidationError, match="duplicate"):
        load_daily_bars_csv(csv_path)


def test_load_daily_bars_rejects_invalid_price(tmp_path):
    csv_path = tmp_path / "bars.csv"
    write_rows(csv_path, [base_row(close="0")])

    with pytest.raises(DataValidationError, match="positive"):
        load_daily_bars_csv(csv_path)
