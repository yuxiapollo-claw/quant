import datetime as dt
import json

from quant_platform.backtest import BacktestResult, EquityPoint
from quant_platform.reporting import calculate_metrics, write_report


def result_with_equity(values):
    return BacktestResult(
        initial_cash=100.0,
        cash=values[-1],
        positions={},
        trades=[],
        rejections=[],
        equity_curve=[
            EquityPoint(date=dt.date(2026, 1, 1 + index), equity=value, cash=value, market_value=0.0)
            for index, value in enumerate(values)
        ],
    )


def test_calculate_metrics_for_known_equity_curve():
    metrics = calculate_metrics(result_with_equity([100.0, 110.0, 105.0, 120.0]))

    assert round(metrics.total_return, 4) == 0.2
    assert round(metrics.max_drawdown, 4) == -0.0455
    assert round(metrics.win_rate, 4) == 0.6667


def test_write_report_outputs_markdown_and_json_curve(tmp_path):
    result = result_with_equity([100.0, 120.0])

    report_path, curve_path = write_report(result, tmp_path, title="Smoke Backtest")

    markdown = report_path.read_text(encoding="utf-8")
    assert "# Smoke Backtest" in markdown
    assert "Total Return" in markdown
    curve = json.loads(curve_path.read_text(encoding="utf-8"))
    assert curve[-1]["equity"] == 120.0

