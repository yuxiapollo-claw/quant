import csv

import pytest

from quant_platform.adapters import FieldMapping, normalize_csv_to_canonical
from quant_platform.data import DataValidationError, load_daily_bars_csv


def test_normalize_csv_to_canonical_maps_common_vendor_fields(tmp_path):
    raw_path = tmp_path / "raw.csv"
    canonical_path = tmp_path / "canonical.csv"
    with raw_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "trade_date",
                "ts_code",
                "open",
                "high",
                "low",
                "close",
                "vol",
                "amount",
                "pre_close",
                "paused",
                "is_st",
                "up_limit",
                "down_limit",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "trade_date": "20260105",
                "ts_code": "000001.SZ",
                "open": "10",
                "high": "10.5",
                "low": "9.8",
                "close": "10.2",
                "vol": "1200",
                "amount": "12240",
                "pre_close": "10",
                "paused": "0",
                "is_st": "0",
                "up_limit": "11",
                "down_limit": "9",
            }
        )

    written = normalize_csv_to_canonical(raw_path, canonical_path, FieldMapping.tushare_daily())

    assert written == 1
    data = load_daily_bars_csv(canonical_path)
    bar = data.get_bar(data.dates[0], "000001.XSHE")
    assert bar.date.isoformat() == "2026-01-05"
    assert bar.volume == 1200
    assert bar.limit_up == 11


def test_normalize_csv_to_canonical_rejects_missing_source_column(tmp_path):
    raw_path = tmp_path / "raw.csv"
    canonical_path = tmp_path / "canonical.csv"
    raw_path.write_text("date,symbol,open\n2026-01-05,000001.XSHE,10\n", encoding="utf-8")

    with pytest.raises(DataValidationError, match="source column"):
        normalize_csv_to_canonical(raw_path, canonical_path, FieldMapping.tushare_daily())

