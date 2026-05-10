import csv

from quant_platform.data import load_daily_bars_csv
from quant_platform.qlib_export import export_qlib_csv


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


def write_sample(path):
    rows = [
        {
            "date": "2026-01-05",
            "symbol": "000001.XSHE",
            "open": "10",
            "high": "10.5",
            "low": "9.8",
            "close": "10.2",
            "volume": "1200",
            "amount": "12240",
            "pre_close": "10",
            "paused": "false",
            "is_st": "false",
            "limit_up": "11",
            "limit_down": "9",
        },
        {
            "date": "2026-01-05",
            "symbol": "600000.XSHG",
            "open": "8",
            "high": "8.2",
            "low": "7.9",
            "close": "8.1",
            "volume": "3000",
            "amount": "24300",
            "pre_close": "8",
            "paused": "false",
            "is_st": "false",
            "limit_up": "8.8",
            "limit_down": "7.2",
        },
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)


def test_export_qlib_csv_splits_files_by_symbol_and_adds_factor(tmp_path):
    canonical_path = tmp_path / "daily.csv"
    export_dir = tmp_path / "qlib_csv"
    write_sample(canonical_path)
    data = load_daily_bars_csv(canonical_path)

    files = export_qlib_csv(data, export_dir)

    assert [path.name for path in files] == ["sh600000.csv", "sz000001.csv"]
    exported = list(csv.DictReader((export_dir / "sz000001.csv").open(encoding="utf-8")))
    assert exported == [
        {
            "symbol": "sz000001",
            "date": "2026-01-05",
            "open": "10.0",
            "close": "10.2",
            "high": "10.5",
            "low": "9.8",
            "volume": "1200.0",
            "factor": "1.0",
        }
    ]

