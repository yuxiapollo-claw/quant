from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from pathlib import Path

from .adapters import FieldMapping, normalize_csv_to_canonical
from .akshare_adapter import AKShareDailyClient, export_akshare_daily_to_canonical
from .backtest import EqualWeightSignalStrategy, run_backtest
from .data import load_daily_bars_csv
from .jqdata_adapter import JQDataDailyClient, export_jqdata_daily_to_canonical
from .minute_backtest import MinuteTargetWeightStrategy, run_minute_backtest, write_minute_report
from .minute_data import load_minute_bars_csv
from .ptrade_adapter import PTradeFieldMapping, normalize_ptrade_daily_csv, normalize_ptrade_minute_csv
from .qlib_export import export_qlib_csv
from .reporting import write_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quant_platform")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="Run a sample equal-weight daily backtest.")
    run_parser.add_argument("--data", required=True, help="Path to canonical daily bars CSV.")
    run_parser.add_argument("--output-dir", default="outputs", help="Directory for report artifacts.")
    run_parser.add_argument("--cash", type=float, default=1_000_000.0, help="Initial cash.")
    run_parser.add_argument(
        "--symbols",
        nargs="*",
        default=None,
        help="Symbols to include. Defaults to every symbol in the data.",
    )
    minute_run_parser = subparsers.add_parser("run-minute", help="Run a sample equal-weight minute backtest.")
    minute_run_parser.add_argument("--data", required=True, help="Path to normalized minute bars CSV.")
    minute_run_parser.add_argument("--output-dir", default="outputs/minute", help="Directory for report artifacts.")
    minute_run_parser.add_argument("--cash", type=float, default=1_000_000.0, help="Initial cash.")
    minute_run_parser.add_argument("--slippage-bps", type=float, default=0.0, help="Per-trade slippage in basis points.")
    minute_run_parser.add_argument(
        "--symbols",
        nargs="*",
        default=None,
        help="Symbols to include. Defaults to every symbol in the data.",
    )
    normalize_parser = subparsers.add_parser("normalize", help="Normalize vendor CSV into canonical daily bars CSV.")
    normalize_parser.add_argument("--source", required=True, help="Source CSV path.")
    normalize_parser.add_argument("--output", required=True, help="Canonical CSV output path.")
    normalize_parser.add_argument(
        "--mapping",
        choices=["tushare", "canonical"],
        default="tushare",
        help="Known source field mapping.",
    )
    export_parser = subparsers.add_parser("export-qlib", help="Export canonical daily bars as Qlib staging CSV files.")
    export_parser.add_argument("--data", required=True, help="Path to canonical daily bars CSV.")
    export_parser.add_argument("--output-dir", required=True, help="Directory for Qlib staging CSV files.")
    jq_parser = subparsers.add_parser("fetch-jqdata", help="Fetch daily bars from JQData into canonical CSV.")
    jq_parser.add_argument("--symbols", nargs="+", required=True, help="JQData symbols such as 000001.XSHE.")
    jq_parser.add_argument("--start", required=True, help="Start date, YYYY-MM-DD.")
    jq_parser.add_argument("--end", required=True, help="End date, YYYY-MM-DD.")
    jq_parser.add_argument("--output", required=True, help="Canonical CSV output path.")
    jq_parser.add_argument("--fq", choices=["pre", "post", "none"], default="pre", help="JQData adjustment mode.")
    jq_parser.add_argument("--username", default=None, help="JQData username. Defaults to JQDATA_USERNAME.")
    jq_parser.add_argument("--password", default=None, help="JQData password. Defaults to JQDATA_PASSWORD.")
    ak_parser = subparsers.add_parser("fetch-akshare", help="Fetch daily bars from AKShare into canonical CSV.")
    ak_parser.add_argument("--symbols", nargs="+", required=True, help="A-share symbols such as 000001.XSHE.")
    ak_parser.add_argument("--start", required=True, help="Start date, YYYY-MM-DD.")
    ak_parser.add_argument("--end", required=True, help="End date, YYYY-MM-DD.")
    ak_parser.add_argument("--output", required=True, help="Canonical CSV output path.")
    ak_parser.add_argument(
        "--adjust",
        choices=["qfq", "hfq", "none"],
        default="qfq",
        help="AKShare adjustment mode: qfq, hfq, or none.",
    )
    ptrade_parser = subparsers.add_parser("normalize-ptrade", help="Normalize PTrade exported CSV files.")
    ptrade_parser.add_argument("--source", required=True, help="Raw PTrade CSV path.")
    ptrade_parser.add_argument("--output", required=True, help="Canonical output CSV path.")
    ptrade_parser.add_argument(
        "--frequency",
        choices=["1d", "daily", "1m", "5m", "15m", "30m", "60m", "120m"],
        required=True,
        help="PTrade source frequency.",
    )

    args = parser.parse_args(argv)
    if args.command == "run":
        return _run(args)
    if args.command == "run-minute":
        return _run_minute(args)
    if args.command == "normalize":
        return _normalize(args)
    if args.command == "export-qlib":
        return _export_qlib(args)
    if args.command == "fetch-jqdata":
        return _fetch_jqdata(args, parser)
    if args.command == "fetch-akshare":
        return _fetch_akshare(args)
    if args.command == "normalize-ptrade":
        return _normalize_ptrade(args)
    parser.error(f"unknown command: {args.command}")
    return 2


def _run(args: argparse.Namespace) -> int:
    market_data = load_daily_bars_csv(Path(args.data))
    symbols = args.symbols or market_data.symbols
    weight = 1.0 / len(symbols) if symbols else 0.0
    strategy = EqualWeightSignalStrategy({symbol: weight for symbol in symbols})
    result = run_backtest(market_data, strategy, initial_cash=args.cash)
    report_path, curve_path = write_report(result, Path(args.output_dir), title="A-Share Equal Weight Backtest")
    print(f"Report: {report_path}")
    print(f"Equity curve: {curve_path}")
    print(f"Trades: {len(result.trades)}")
    print(f"Rejections: {len(result.rejections)}")
    return 0


def _run_minute(args: argparse.Namespace) -> int:
    minute_data = load_minute_bars_csv(Path(args.data))
    symbols = args.symbols or minute_data.symbols
    weight = 1.0 / len(symbols) if symbols else 0.0
    strategy = MinuteTargetWeightStrategy({symbol: weight for symbol in symbols})
    result = run_minute_backtest(minute_data, strategy, initial_cash=args.cash, slippage_bps=args.slippage_bps)
    report_path, curve_path = write_minute_report(result, Path(args.output_dir))
    print(f"Minute report: {report_path}")
    print(f"Minute equity curve: {curve_path}")
    print(f"Trades: {len(result.trades)}")
    print(f"Rejections: {len(result.rejections)}")
    return 0


def _normalize(args: argparse.Namespace) -> int:
    mapping = FieldMapping.tushare_daily() if args.mapping == "tushare" else FieldMapping.canonical()
    rows = normalize_csv_to_canonical(Path(args.source), Path(args.output), mapping)
    print(f"Canonical rows written: {rows}")
    print(f"Output: {args.output}")
    return 0


def _export_qlib(args: argparse.Namespace) -> int:
    market_data = load_daily_bars_csv(Path(args.data))
    files = export_qlib_csv(market_data, Path(args.output_dir))
    print(f"Exported Qlib CSV files: {len(files)}")
    print(f"Output directory: {args.output_dir}")
    return 0


def _fetch_jqdata(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    username = (args.username or os.getenv("JQDATA_USERNAME", "")).strip()
    password = (args.password or os.getenv("JQDATA_PASSWORD", "")).strip()
    if not username or not password:
        parser.error("fetch-jqdata requires --username/--password or JQDATA_USERNAME/JQDATA_PASSWORD")

    fq = None if args.fq == "none" else args.fq
    client = JQDataDailyClient(username, password)
    rows = export_jqdata_daily_to_canonical(
        client,
        args.symbols,
        dt.date.fromisoformat(args.start),
        dt.date.fromisoformat(args.end),
        Path(args.output),
        fq=fq,
    )
    print(f"JQData rows written: {rows}")
    print(f"Output: {args.output}")
    return 0


def _fetch_akshare(args: argparse.Namespace) -> int:
    adjust = "" if args.adjust == "none" else args.adjust
    client = AKShareDailyClient()
    try:
        rows = export_akshare_daily_to_canonical(
            client,
            args.symbols,
            dt.date.fromisoformat(args.start),
            dt.date.fromisoformat(args.end),
            Path(args.output),
            adjust=adjust,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"AKShare rows written: {rows}")
    print(f"Output: {args.output}")
    return 0


def _normalize_ptrade(args: argparse.Namespace) -> int:
    if args.frequency in {"1d", "daily"}:
        rows = normalize_ptrade_daily_csv(Path(args.source), Path(args.output), PTradeFieldMapping.common_daily())
    else:
        rows = normalize_ptrade_minute_csv(Path(args.source), Path(args.output), PTradeFieldMapping.common_minute())
    print(f"PTrade rows written: {rows}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
