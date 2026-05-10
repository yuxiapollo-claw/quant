# A-Share Quant Platform Design

## Goal

Build a local-first A-share research and backtesting platform skeleton in this
directory. The first release focuses on a reproducible daily research loop and
does not send real orders.

## Architecture

The platform is intentionally layered:

- Data layer: load canonical OHLCV bars from local CSV files, then validate
  required A-share fields.
- Adapter layer: normalize vendor-specific CSV layouts into the canonical daily
  schema before any research, export, or backtest step.
- JQData ingestion: fetch daily bars through `jqdatasdk` when credentials are
  available, but keep the SDK boundary injectable for tests.
- AKShare ingestion: fetch free daily bars through AKShare as a supplemental
  source, with explicit best-effort defaults for fields not exposed by the
  endpoint.
- PTrade import: normalize raw daily and minute CSV files exported from the
  broker-controlled PTrade environment. The platform never stores broker
  credentials or places orders.
- Rules layer: model common A-share constraints including T+1 sell restriction,
  board-lot order sizing, suspended days, limit-up buys, and limit-down sells.
- Backtest layer: run deterministic daily close-price strategies over the
  canonical data.
- Minute backtest layer: run deterministic target-weight strategies over
  normalized minute bars with trading-session filtering and simple slippage.
- Reporting layer: compute portfolio metrics and write a plain Markdown report.
- CLI layer: expose the workflow through `python -m quant_platform`.

External projects such as Qlib, RQAlpha, AKShare, TuShare, vn.py, and QMT should
be connected later through adapters behind these internal interfaces. This keeps
the core schema and tests under local control.

## First Milestone Scope

In scope:

- A small canonical data model for daily A-share bars.
- CSV import with schema validation.
- Equal-weight signal strategy for smoke testing.
- Daily broker simulator with cash, holdings, T+1 lot accounting, commission,
  stamp duty, limit price checks, and suspension checks.
- Basic metrics: total return, annualized return, max drawdown, volatility,
  Sharpe ratio, win rate, and turnover.
- Markdown report and JSON equity-curve export.
- TuShare-style CSV normalization and Qlib staging CSV export.
- Optional JQData daily-bar ingestion to canonical CSV.
- Optional AKShare daily-bar ingestion to canonical CSV.
- PTrade daily and minute CSV normalization.
- Minute-level backtest over normalized minute bars.
- Unit tests for the core trading constraints.

Out of scope:

- Intraday or tick backtests.
- Real-time trading.
- Portfolio optimization.
- ML training.
- Web dashboard.

## Data Contract

The canonical daily CSV must include:

`date,symbol,open,high,low,close,volume,amount,pre_close,paused,is_st,limit_up,limit_down`

The loader normalizes dates to `datetime.date`, booleans to Python booleans, and
numeric columns to floats. Input data should already be adjusted consistently.
The platform will not silently guess whether prices are forward-adjusted,
backward-adjusted, or raw.

Qlib staging export writes one CSV per symbol with:

`symbol,date,open,close,high,low,volume,factor`

The initial factor is fixed to `1.0` because the canonical data is assumed to
already use a consistent adjustment policy.

## Error Handling

The platform fails fast on missing columns, invalid booleans, duplicate
date-symbol rows, non-positive prices, and negative volume or amount. Backtest
rules reject invalid orders rather than silently filling them.

## Testing Strategy

Tests target behavior instead of implementation:

- Data validation rejects malformed canonical input.
- Backtest buys only board lots and never buys suspended or limit-up stocks.
- T+1 prevents selling shares acquired on the same trading day.
- Reporting metrics are deterministic for a known equity curve.
