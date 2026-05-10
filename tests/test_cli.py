import csv
import datetime as dt
import subprocess
import sys

from quant_platform import __main__ as cli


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


def test_cli_run_creates_report(tmp_path):
    csv_path = tmp_path / "bars.csv"
    output_dir = tmp_path / "out"
    rows = [
        {
            "date": "2026-01-05",
            "symbol": "000001.XSHE",
            "open": "10",
            "high": "10",
            "low": "10",
            "close": "10",
            "volume": "1000000",
            "amount": "10000000",
            "pre_close": "10",
            "paused": "false",
            "is_st": "false",
            "limit_up": "11",
            "limit_down": "9",
        },
        {
            "date": "2026-01-06",
            "symbol": "000001.XSHE",
            "open": "11",
            "high": "11",
            "low": "11",
            "close": "11",
            "volume": "1000000",
            "amount": "11000000",
            "pre_close": "10",
            "paused": "false",
            "is_st": "false",
            "limit_up": "11",
            "limit_down": "9",
        },
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "quant_platform",
            "run",
            "--data",
            str(csv_path),
            "--output-dir",
            str(output_dir),
            "--cash",
            "10000",
        ],
        cwd=".",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert (output_dir / "backtest_report.md").exists()
    assert "Report:" in completed.stdout


def test_cli_export_qlib_creates_symbol_csv(tmp_path):
    csv_path = tmp_path / "bars.csv"
    output_dir = tmp_path / "qlib"
    rows = [
        {
            "date": "2026-01-05",
            "symbol": "000001.XSHE",
            "open": "10",
            "high": "10",
            "low": "10",
            "close": "10",
            "volume": "1000000",
            "amount": "10000000",
            "pre_close": "10",
            "paused": "false",
            "is_st": "false",
            "limit_up": "11",
            "limit_down": "9",
        }
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "quant_platform",
            "export-qlib",
            "--data",
            str(csv_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=".",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert (output_dir / "sz000001.csv").exists()
    assert "Exported Qlib CSV files: 1" in completed.stdout


def test_cli_fetch_jqdata_requires_credentials(tmp_path):
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "quant_platform",
            "fetch-jqdata",
            "--symbols",
            "000001.XSHE",
            "--start",
            "2026-01-05",
            "--end",
            "2026-01-06",
            "--output",
            str(tmp_path / "out.csv"),
        ],
        cwd=".",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 2
    assert "JQDATA_USERNAME" in completed.stderr


def test_cli_fetch_jqdata_converts_fq_none(monkeypatch, tmp_path):
    calls = {}

    class DummyClient:
        def __init__(self, username, password):
            self.username = username
            self.password = password

    def fake_export(client, symbols, start, end, output, *, fq):
        calls["client"] = client
        calls["symbols"] = symbols
        calls["start"] = start
        calls["end"] = end
        calls["output"] = output
        calls["fq"] = fq
        return 0

    monkeypatch.setenv("JQDATA_USERNAME", "user")
    monkeypatch.setenv("JQDATA_PASSWORD", "pass")
    monkeypatch.setattr(cli, "JQDataDailyClient", DummyClient)
    monkeypatch.setattr(cli, "export_jqdata_daily_to_canonical", fake_export)

    exit_code = cli.main(
        [
            "fetch-jqdata",
            "--symbols",
            "000001.XSHE",
            "--start",
            "2026-01-05",
            "--end",
            "2026-01-06",
            "--output",
            str(tmp_path / "out.csv"),
            "--fq",
            "none",
        ]
    )

    assert exit_code == 0
    assert calls["fq"] is None
    assert calls["start"] == dt.date(2026, 1, 5)


def test_cli_fetch_akshare_converts_adjust_none(monkeypatch, tmp_path):
    calls = {}

    class DummyClient:
        pass

    def fake_export(client, symbols, start, end, output, *, adjust):
        calls["client"] = client
        calls["symbols"] = symbols
        calls["start"] = start
        calls["end"] = end
        calls["output"] = output
        calls["adjust"] = adjust
        return 0

    monkeypatch.setattr(cli, "AKShareDailyClient", DummyClient)
    monkeypatch.setattr(cli, "export_akshare_daily_to_canonical", fake_export)

    exit_code = cli.main(
        [
            "fetch-akshare",
            "--symbols",
            "000001.XSHE",
            "--start",
            "2026-01-05",
            "--end",
            "2026-01-06",
            "--output",
            str(tmp_path / "out.csv"),
            "--adjust",
            "none",
        ]
    )

    assert exit_code == 0
    assert calls["adjust"] == ""
    assert calls["start"] == dt.date(2026, 1, 5)


def test_cli_fetch_akshare_reports_missing_dependency(monkeypatch, tmp_path, capsys):
    def fake_export(*args, **kwargs):
        raise RuntimeError("akshare is required for AKShare ingestion")

    monkeypatch.setattr(cli, "export_akshare_daily_to_canonical", fake_export)

    exit_code = cli.main(
        [
            "fetch-akshare",
            "--symbols",
            "000001.XSHE",
            "--start",
            "2026-01-05",
            "--end",
            "2026-01-06",
            "--output",
            str(tmp_path / "out.csv"),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "akshare is required" in captured.err


def test_cli_normalize_ptrade_minute_creates_minute_csv(tmp_path):
    raw = tmp_path / "ptrade_1m_raw.csv"
    output = tmp_path / "minute.csv"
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

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "quant_platform",
            "normalize-ptrade",
            "--source",
            str(raw),
            "--output",
            str(output),
            "--frequency",
            "1m",
        ],
        cwd=".",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert output.exists()
    assert "PTrade rows written: 1" in completed.stdout


def test_cli_run_minute_creates_report(tmp_path):
    csv_path = tmp_path / "minute.csv"
    output_dir = tmp_path / "out"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["datetime", "symbol", "open", "high", "low", "close", "volume", "amount"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "datetime": "2026-01-05 09:30:00",
                "symbol": "000001.XSHE",
                "open": "10",
                "high": "10",
                "low": "10",
                "close": "10",
                "volume": "1000",
                "amount": "10000",
            }
        )

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "quant_platform",
            "run-minute",
            "--data",
            str(csv_path),
            "--output-dir",
            str(output_dir),
            "--cash",
            "10000",
        ],
        cwd=".",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert (output_dir / "minute_backtest_report.md").exists()
    assert "Minute report:" in completed.stdout
