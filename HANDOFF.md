# Quant Platform Handoff

This document is for continuing the project on another computer.

## Repository

GitHub repository:

```text
https://github.com/yuxiapollo-claw/quant.git
```

Clone:

```bash
git clone https://github.com/yuxiapollo-claw/quant.git
cd quant
```

## Environment

Python 3.12+ is recommended. The project has no required runtime dependency for
the core CSV, daily backtest, minute backtest, and report workflows.

Install test tooling with uv:

```bash
uv run --no-project --with pytest --with pygments python -m pytest -q
```

Expected result at handoff:

```text
38 passed
```

## Project Map

- `quant_platform/data.py`: canonical daily A-share CSV loader and validation.
- `quant_platform/minute_data.py`: normalized minute-bar CSV loader.
- `quant_platform/backtest.py`: daily A-share target-weight backtest.
- `quant_platform/minute_backtest.py`: minute-level target-weight backtest.
- `quant_platform/adapters.py`: TuShare-style CSV normalization.
- `quant_platform/jqdata_adapter.py`: optional JQData daily ingestion.
- `quant_platform/akshare_adapter.py`: optional AKShare daily ingestion.
- `quant_platform/ptrade_adapter.py`: PTrade daily/minute CSV normalization.
- `quant_platform/qlib_export.py`: Qlib staging CSV export.
- `scripts/ptrade_export_template.py`: data-only PTrade export template.
- `docs/platform-design.md`: architecture and scope.
- `docs/implementation-plan.md`: implementation history and next tasks.

## Core Commands

Run the sample daily backtest:

```bash
uv run --no-project python -m quant_platform run --data examples/sample_daily_bars.csv --output-dir outputs/sample --cash 100000
```

Normalize TuShare-style CSV:

```bash
uv run --no-project python -m quant_platform normalize --source examples/sample_tushare_daily.csv --output outputs/canonical_from_tushare.csv --mapping tushare
```

Export Qlib staging CSV:

```bash
uv run --no-project python -m quant_platform export-qlib --data examples/sample_daily_bars.csv --output-dir outputs/qlib_csv
```

## JQData Workflow

Use valid JQData credentials on the target machine:

```bash
set JQDATA_USERNAME=your_username
set JQDATA_PASSWORD=your_password

uv run --no-project --with jqdatasdk python -m quant_platform fetch-jqdata --symbols 000001.XSHE 600000.XSHG --start 2026-01-05 --end 2026-01-30 --output outputs/jqdata_daily.csv --fq pre
```

Do not commit credentials or downloaded proprietary data.

## AKShare Workflow

AKShare is a supplemental free data source:

```bash
uv run --no-project --with akshare python -m quant_platform fetch-akshare --symbols 000001.XSHE 600000.XSHG --start 2026-01-05 --end 2026-01-30 --output outputs/akshare_daily.csv --adjust qfq
```

AKShare daily data does not provide authoritative suspension, ST, and limit
price fields in this adapter. Prefer JQData or PTrade/QMT metadata for strict
rule backtests.

## PTrade Workflow

The PTrade integration is data-only.

1. Open the official broker PTrade environment on the computer that has access.
2. Copy `scripts/ptrade_export_template.py` into PTrade.
3. Edit the symbols, dates, and output paths in `initialize`.
4. Run the template to export raw CSV files.
5. Normalize locally:

```bash
uv run --no-project python -m quant_platform normalize-ptrade --source ptrade_daily_raw.csv --output outputs/ptrade_daily.csv --frequency 1d

uv run --no-project python -m quant_platform normalize-ptrade --source ptrade_1m_raw.csv --output outputs/ptrade_1m.csv --frequency 1m
```

Run minute backtest:

```bash
uv run --no-project python -m quant_platform run-minute --data outputs/ptrade_1m.csv --output-dir outputs/minute_sample --cash 100000 --slippage-bps 2
```

## Safety Boundary

This project currently does not place orders. Do not add broker order APIs until
research data, replay tests, and risk controls are stable.

## Known Gaps

- Strategy layer is still a smoke-test target-weight strategy.
- Minute engine has simple close-price execution with configurable slippage, not
  queue simulation or order-book matching.
- No database/data lake layer yet.
- No web UI or scheduler yet.
- Qlib export stops at staging CSV and does not run `dump_bin.py`.

## Recommended Next Tasks

1. Add signal-CSV driven daily and minute strategies.
2. Add DuckDB/Parquet storage for canonical daily and minute data.
3. Add Qlib installation profile and Alpha158/Alpha360 smoke test.
4. Add richer transaction cost and slippage models.
5. Add dashboard/report viewer after the research loop is stable.

