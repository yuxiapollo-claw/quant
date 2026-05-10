# A-Share Quant Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a tested local daily A-share quant platform skeleton under `quant20260510`.

**Architecture:** Implement a small pure-Python package with data, rules,
backtesting, reporting, and CLI modules. Keep optional integrations such as
Qlib, RQAlpha, AKShare, TuShare, vn.py, and QMT behind future adapters.

**Tech Stack:** Python 3.12+, pytest, standard library only for the first
milestone.

---

### Task 1: Canonical Data Layer

**Files:**

- Create: `quant_platform/data.py`
- Test: `tests/test_data.py`

- [ ] Write failing tests for CSV loading, type normalization, and validation.
- [ ] Run `python -m pytest tests/test_data.py -q` and confirm failures are due to missing implementation.
- [ ] Implement `DailyBar`, `MarketData`, `load_daily_bars_csv`, and `DataValidationError`.
- [ ] Re-run the data tests until they pass.

### Task 2: A-Share Backtest Rules

**Files:**

- Create: `quant_platform/backtest.py`
- Test: `tests/test_backtest.py`

- [ ] Write failing tests for board lots, suspended/limit-up rejection, and T+1 sell behavior.
- [ ] Run `python -m pytest tests/test_backtest.py -q` and confirm failures are due to missing implementation.
- [ ] Implement a deterministic daily backtest engine with cash, positions, orders, trades, and equity curve.
- [ ] Re-run the backtest tests until they pass.

### Task 3: Reporting

**Files:**

- Create: `quant_platform/reporting.py`
- Test: `tests/test_reporting.py`

- [ ] Write failing tests for metrics and Markdown report content.
- [ ] Run `python -m pytest tests/test_reporting.py -q` and confirm failures are due to missing implementation.
- [ ] Implement metrics and Markdown/JSON report writers.
- [ ] Re-run the reporting tests until they pass.

### Task 4: CLI and Examples

**Files:**

- Create: `quant_platform/__main__.py`
- Create: `examples/sample_daily_bars.csv`
- Create: `README.md`
- Test: `tests/test_cli.py`

- [ ] Write failing CLI test for running a sample backtest.
- [ ] Implement `python -m quant_platform run`.
- [ ] Document usage and future integration path.
- [ ] Run the full test suite.

### Task 5: Vendor Normalization and Qlib Staging Export

**Files:**

- Create: `quant_platform/adapters.py`
- Create: `quant_platform/qlib_export.py`
- Modify: `quant_platform/__main__.py`
- Create: `examples/sample_tushare_daily.csv`
- Test: `tests/test_adapters.py`
- Test: `tests/test_qlib_export.py`

- [ ] Write failing tests for TuShare-style CSV normalization into canonical daily bars.
- [ ] Write failing tests for Qlib per-symbol staging CSV export.
- [ ] Run targeted tests and confirm missing module/command failures.
- [ ] Implement adapter normalization and Qlib export.
- [ ] Add CLI commands `normalize` and `export-qlib`.
- [ ] Re-run targeted tests and the full suite.

### Task 6: JQData Daily Ingestion

**Files:**

- Create: `quant_platform/jqdata_adapter.py`
- Modify: `quant_platform/__main__.py`
- Test: `tests/test_jqdata_adapter.py`
- Test: `tests/test_cli.py`

- [ ] Write failing tests with a fake JQData SDK for daily bar conversion.
- [ ] Write failing CLI test for missing JQData credentials.
- [ ] Implement injectable `JQDataDailyClient`.
- [ ] Implement canonical CSV export from fetched JQData bars.
- [ ] Add CLI command `fetch-jqdata`.
- [ ] Document required environment variables and adjustment mode.
- [ ] Re-run targeted tests and the full suite.

### Task 7: AKShare Daily Ingestion

**Files:**

- Create: `quant_platform/akshare_adapter.py`
- Modify: `quant_platform/__main__.py`
- Test: `tests/test_akshare_adapter.py`
- Test: `tests/test_cli.py`

- [ ] Write failing tests with a fake AKShare SDK for Chinese daily bar fields.
- [ ] Write failing CLI test for `--adjust none` conversion.
- [ ] Implement injectable `AKShareDailyClient`.
- [ ] Implement canonical CSV export from fetched AKShare bars.
- [ ] Add CLI command `fetch-akshare`.
- [ ] Document AKShare field limitations and adjustment mode.
- [ ] Re-run targeted tests and the full suite.

### Task 8: PTrade Data Export Import

**Files:**

- Create: `quant_platform/minute_data.py`
- Create: `quant_platform/ptrade_adapter.py`
- Create: `scripts/ptrade_export_template.py`
- Modify: `quant_platform/__main__.py`
- Test: `tests/test_minute_data.py`
- Test: `tests/test_ptrade_adapter.py`
- Test: `tests/test_cli.py`

- [ ] Write failing tests for minute CSV loading and validation.
- [ ] Write failing tests for PTrade daily CSV normalization.
- [ ] Write failing tests for PTrade minute CSV normalization.
- [ ] Write failing test proving the PTrade template is data-only.
- [ ] Implement minute data model and loader.
- [ ] Implement PTrade daily/minute normalization.
- [ ] Add CLI command `normalize-ptrade`.
- [ ] Document the broker-environment export workflow and safety boundary.
- [ ] Re-run targeted tests and the full suite.

### Task 9: Minute Backtest Engine

**Files:**

- Create: `quant_platform/minute_backtest.py`
- Modify: `quant_platform/__main__.py`
- Modify: `README.md`
- Test: `tests/test_minute_backtest.py`
- Test: `tests/test_cli.py`

- [ ] Write failing tests for A-share trading-session filtering.
- [ ] Write failing tests for board-lot minute buys with slippage.
- [ ] Write failing tests for T+1 minute sell restriction.
- [ ] Write failing CLI test for `run-minute` report generation.
- [ ] Implement minute target-weight strategy and backtest engine.
- [ ] Implement minute Markdown/JSON report writer.
- [ ] Add CLI command `run-minute`.
- [ ] Document minute backtest limitations and command usage.
- [ ] Re-run targeted tests and the full suite.
