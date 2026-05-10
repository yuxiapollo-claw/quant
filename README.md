# A-Share Quant Platform Skeleton

This directory contains the first runnable skeleton for a local A-share quant
research and backtesting platform. It is intentionally small: the goal is to
lock down the platform contracts before adding Qlib, RQAlpha, AKShare, TuShare,
vn.py, or QMT adapters.

## What Works Now

- Canonical daily A-share CSV loader.
- Data validation for required fields, duplicates, prices, and booleans.
- Deterministic daily equal-weight backtest.
- A-share rule checks for board lots, suspended stocks, limit-up buys,
  limit-down sells, and T+1 selling.
- Markdown performance report and JSON equity curve export.
- TuShare-style CSV normalization into the canonical schema.
- Optional JQData daily-bar ingestion into the canonical schema.
- Optional AKShare daily-bar ingestion into the canonical schema.
- PTrade exported daily/minute CSV normalization.
- Minute-level backtest for normalized PTrade-style minute bars.
- Qlib staging CSV export by symbol.
- Unit tests for the core behavior.

## Data Format

Input CSV files must contain these columns:

```text
date,symbol,open,high,low,close,volume,amount,pre_close,paused,is_st,limit_up,limit_down
```

Prices should already use one consistent adjustment policy. The platform does
not guess whether the data is raw, forward-adjusted, or backward-adjusted.

## Run The Sample

From this directory:

```bash
uv run --no-project python -m quant_platform run --data examples/sample_daily_bars.csv --output-dir outputs/sample --cash 100000
```

Outputs:

- `outputs/sample/backtest_report.md`
- `outputs/sample/equity_curve.json`

## Normalize Vendor CSV

The `normalize` command converts a known vendor layout into the platform's
canonical daily schema. The first built-in mapping is for common TuShare-style
daily fields:

```bash
uv run --no-project python -m quant_platform normalize --source examples/sample_tushare_daily.csv --output outputs/canonical_from_tushare.csv --mapping tushare
```

The output can be fed directly into the backtest command.

## Fetch From JQData

If `jqdatasdk` is installed and you have valid JQData credentials, fetch daily
bars directly into the canonical schema:

```bash
set JQDATA_USERNAME=your_username
set JQDATA_PASSWORD=your_password
uv run --no-project --with jqdatasdk python -m quant_platform fetch-jqdata --symbols 000001.XSHE 600000.XSHG --start 2026-01-05 --end 2026-01-30 --output outputs/jqdata_daily.csv --fq pre
```

Supported `--fq` values are `pre`, `post`, and `none`. Use one adjustment mode
consistently across research, Qlib export, and backtests.

## Fetch From AKShare

AKShare can be used as a free supplemental source for daily bars:

```bash
uv run --no-project --with akshare python -m quant_platform fetch-akshare --symbols 000001.XSHE 600000.XSHG --start 2026-01-05 --end 2026-01-30 --output outputs/akshare_daily.csv --adjust qfq
```

Supported `--adjust` values are `qfq`, `hfq`, and `none`. AKShare's historical
daily endpoint does not provide a complete canonical rule surface for every
field. This adapter sets `paused=false`, infers `pre_close` from `close-涨跌额`,
and estimates limit prices from `pre_close`. Prefer JQData or QMT fields when
you need authoritative suspension, ST, and limit-price metadata.

## Import From PTrade

The platform includes a data-only PTrade workflow for accounts such as Shanxi
Securities PTrade. Do not put broker credentials in this repository.

1. Copy [ptrade_export_template.py](D:/OneDrive/work/JQData/quant20260510/scripts/ptrade_export_template.py) into the official PTrade environment.
2. Edit `context.export_symbols`, `context.start_date`, `context.end_date`, and output paths inside PTrade.
3. Run the template in PTrade to write raw CSV files.
4. Normalize the raw files locally:

```bash
uv run --no-project python -m quant_platform normalize-ptrade --source ptrade_daily_raw.csv --output outputs/ptrade_daily.csv --frequency 1d

uv run --no-project python -m quant_platform normalize-ptrade --source ptrade_1m_raw.csv --output outputs/ptrade_1m.csv --frequency 1m
```

Daily output uses the canonical daily schema and can feed the current backtest.
Minute output uses `datetime,symbol,open,high,low,close,volume,amount`; it is
validated and can feed the minute backtest engine.

## Run A Minute Backtest

The minute engine consumes normalized minute CSV files and supports A-share
trading-session filtering, 100-share board lots, T+1 sellability, commission,
stamp tax, and configurable slippage:

```bash
uv run --no-project python -m quant_platform run-minute --data outputs/ptrade_1m.csv --output-dir outputs/minute_sample --cash 100000 --slippage-bps 2
```

Outputs:

- `outputs/minute_sample/minute_backtest_report.md`
- `outputs/minute_sample/minute_equity_curve.json`

The current minute strategy is still a smoke-test equal-weight target strategy;
it is a framework check, not an alpha model.

## Export Qlib Staging CSV

The `export-qlib` command writes one CSV per symbol using the layout expected by
Qlib's CSV-to-bin dump workflow: `symbol,date,open,close,high,low,volume,factor`.

```bash
uv run --no-project python -m quant_platform export-qlib --data examples/sample_daily_bars.csv --output-dir outputs/qlib_csv
```

To convert those files into Qlib binary format later, install Qlib separately
and run its official `dump_bin.py` against `outputs/qlib_csv`.

## Run Tests

Use an isolated temporary environment so this subproject does not depend on the
parent repository virtual environment:

```bash
uv run --no-project --with pytest --with pygments python -m pytest -q
```

## Recommended Next Steps

1. Add real minute strategy interfaces: signal CSV, moving-average signals, and
   custom Python strategy hooks.
2. Add QMT adapters into a staging area that writes the canonical CSV/schema.
3. Add a Qlib installation profile and smoke test for Alpha158/Alpha360
   training data.
4. Add an RQAlpha adapter or compatibility test for richer A-share daily
   strategy semantics.
5. Add factor evaluation reports using Alphalens-style IC and group-return
   calculations.
6. Add a QMT/vn.py paper-trading adapter only after the research and backtest
   outputs are stable.
