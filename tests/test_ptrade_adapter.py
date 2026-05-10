import csv
import datetime as dt

from quant_platform.data import load_daily_bars_csv
from quant_platform.minute_data import load_minute_bars_csv
from quant_platform.ptrade_adapter import (
    PTradeFieldMapping,
    normalize_ptrade_daily_csv,
    normalize_ptrade_minute_csv,
)


def test_normalize_ptrade_daily_csv_maps_common_get_price_fields(tmp_path):
    raw = tmp_path / "ptrade_daily_raw.csv"
    output = tmp_path / "canonical_daily.csv"
    with raw.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "time",
                "code",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "money",
                "preclose",
                "paused",
                "is_st",
                "high_limit",
                "low_limit",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "time": "2026-01-05",
                "code": "000001.SZ",
                "open": "10",
                "high": "10.5",
                "low": "9.8",
                "close": "10.2",
                "volume": "1200",
                "money": "12240",
                "preclose": "10",
                "paused": "0",
                "is_st": "0",
                "high_limit": "11",
                "low_limit": "9",
            }
        )

    rows = normalize_ptrade_daily_csv(raw, output, PTradeFieldMapping.common_daily())

    assert rows == 1
    data = load_daily_bars_csv(output)
    bar = data.get_bar(dt.date(2026, 1, 5), "000001.XSHE")
    assert bar.amount == 12240
    assert bar.limit_up == 11


def test_normalize_ptrade_daily_csv_accepts_utf8_sig_header(tmp_path):
    raw = tmp_path / "ptrade_daily_raw.csv"
    output = tmp_path / "canonical_daily.csv"
    raw.write_text(
        "time,code,open,high,low,close,volume,money,preclose,paused,is_st,high_limit,low_limit\n"
        "2026-01-05,000001.SZ,10,10.5,9.8,10.2,1200,12240,10,0,0,11,9\n",
        encoding="utf-8-sig",
    )

    rows = normalize_ptrade_daily_csv(raw, output, PTradeFieldMapping.common_daily())

    assert rows == 1


def test_normalize_ptrade_minute_csv_maps_common_get_price_fields(tmp_path):
    raw = tmp_path / "ptrade_1m_raw.csv"
    output = tmp_path / "canonical_1m.csv"
    with raw.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["time", "code", "open", "high", "low", "close", "volume", "money"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "time": "2026-01-05 09:30:00",
                "code": "000001.SZ",
                "open": "10",
                "high": "10.1",
                "low": "9.9",
                "close": "10.1",
                "volume": "1000",
                "money": "10100",
            }
        )

    rows = normalize_ptrade_minute_csv(raw, output, PTradeFieldMapping.common_minute())

    assert rows == 1
    data = load_minute_bars_csv(output)
    bar = data.get_bar(dt.datetime(2026, 1, 5, 9, 30), "000001.XSHE")
    assert bar.amount == 10100


def test_ptrade_export_script_template_exists():
    path = "scripts/ptrade_export_template.py"
    with open(path, encoding="utf-8") as handle:
        script = handle.read()
    assert "def export_daily" in script
    assert "def export_minute" in script
    assert "order(" not in script
    assert "buy(" not in script
    assert "sell(" not in script
