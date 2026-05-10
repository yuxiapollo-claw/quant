from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from .backtest import BacktestResult


@dataclass(frozen=True, slots=True)
class PerformanceMetrics:
    total_return: float
    annualized_return: float
    max_drawdown: float
    volatility: float
    sharpe_ratio: float
    win_rate: float
    turnover: float


def calculate_metrics(result: BacktestResult) -> PerformanceMetrics:
    equities = [point.equity for point in result.equity_curve]
    if not equities:
        return PerformanceMetrics(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    returns = [
        equities[index] / equities[index - 1] - 1
        for index in range(1, len(equities))
        if equities[index - 1] != 0
    ]
    total_return = equities[-1] / result.initial_cash - 1 if result.initial_cash else 0.0
    annualized_return = (1 + total_return) ** (252 / max(len(equities), 1)) - 1
    max_drawdown = _max_drawdown(equities)
    volatility = _sample_std(returns) * math.sqrt(252) if len(returns) > 1 else 0.0
    mean_return = sum(returns) / len(returns) if returns else 0.0
    daily_std = _sample_std(returns) if len(returns) > 1 else 0.0
    sharpe_ratio = mean_return / daily_std * math.sqrt(252) if daily_std else 0.0
    win_rate = sum(1 for value in returns if value > 0) / len(returns) if returns else 0.0
    traded_value = sum(trade.value for trade in result.trades)
    average_equity = sum(equities) / len(equities)
    turnover = traded_value / average_equity if average_equity else 0.0
    return PerformanceMetrics(
        total_return,
        annualized_return,
        max_drawdown,
        volatility,
        sharpe_ratio,
        win_rate,
        turnover,
    )


def write_report(result: BacktestResult, output_dir: str | Path, *, title: str = "A-Share Backtest") -> tuple[Path, Path]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    metrics = calculate_metrics(result)
    report_path = output_path / "backtest_report.md"
    curve_path = output_path / "equity_curve.json"

    report_path.write_text(_render_markdown(title, metrics, result), encoding="utf-8")
    curve_path.write_text(
        json.dumps(
            [
                {
                    "date": point.date.isoformat(),
                    "equity": point.equity,
                    "cash": point.cash,
                    "market_value": point.market_value,
                }
                for point in result.equity_curve
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return report_path, curve_path


def _render_markdown(title: str, metrics: PerformanceMetrics, result: BacktestResult) -> str:
    return "\n".join(
        [
            f"# {title}",
            "",
            "## Metrics",
            "",
            f"- Total Return: {_format_percent(metrics.total_return)}",
            f"- Annualized Return: {_format_percent(metrics.annualized_return)}",
            f"- Max Drawdown: {_format_percent(metrics.max_drawdown)}",
            f"- Volatility: {_format_percent(metrics.volatility)}",
            f"- Sharpe Ratio: {metrics.sharpe_ratio:.4f}",
            f"- Win Rate: {_format_percent(metrics.win_rate)}",
            f"- Turnover: {metrics.turnover:.4f}",
            "",
            "## Execution",
            "",
            f"- Trades: {len(result.trades)}",
            f"- Rejections: {len(result.rejections)}",
            f"- Final Cash: {result.cash:.2f}",
            "",
        ]
    )


def _max_drawdown(equities: list[float]) -> float:
    peak = equities[0]
    worst = 0.0
    for value in equities:
        peak = max(peak, value)
        if peak:
            worst = min(worst, value / peak - 1)
    return worst


def _sample_std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)


def _format_percent(value: float) -> str:
    return f"{value:.2%}"

