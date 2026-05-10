from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .backtest import BOARD_LOT, Position, _clean_money, _round_lot
from .minute_data import MinuteBar, MinuteMarketData


@dataclass(frozen=True, slots=True)
class MinuteTrade:
    timestamp: dt.datetime
    symbol: str
    side: str
    quantity: int
    price: float
    value: float
    fee: float
    tax: float


@dataclass(frozen=True, slots=True)
class MinuteRejection:
    timestamp: dt.datetime
    symbol: str
    side: str
    reason: str


@dataclass(frozen=True, slots=True)
class MinuteEquityPoint:
    timestamp: dt.datetime
    equity: float
    cash: float
    market_value: float


@dataclass(slots=True)
class MinuteBacktestResult:
    initial_cash: float
    cash: float
    positions: dict[str, Position]
    trades: list[MinuteTrade]
    rejections: list[MinuteRejection]
    equity_curve: list[MinuteEquityPoint]


class MinuteTargetWeightStrategy:
    def __init__(self, weights: Mapping[object, float]):
        self._weights = dict(weights)

    def target_weights(self, timestamp: dt.datetime, symbols: list[str]) -> dict[str, float]:
        dated = {
            symbol: float(self._weights.get((timestamp, symbol), 0.0))
            for symbol in symbols
            if (timestamp, symbol) in self._weights
        }
        if dated:
            return dated
        return {symbol: float(self._weights.get(symbol, 0.0)) for symbol in symbols}


def is_a_share_trading_minute(timestamp: dt.datetime) -> bool:
    current = timestamp.time()
    return dt.time(9, 30) <= current <= dt.time(11, 30) or dt.time(13, 0) <= current <= dt.time(15, 0)


def run_minute_backtest(
    data: MinuteMarketData,
    strategy: MinuteTargetWeightStrategy,
    *,
    initial_cash: float = 1_000_000.0,
    commission_rate: float = 0.0003,
    stamp_tax_rate: float = 0.001,
    slippage_bps: float = 0.0,
) -> MinuteBacktestResult:
    cash = float(initial_cash)
    positions: dict[str, Position] = {}
    buy_dates: dict[str, dt.date] = {}
    trades: list[MinuteTrade] = []
    rejections: list[MinuteRejection] = []
    equity_curve: list[MinuteEquityPoint] = []
    last_bars: dict[str, MinuteBar] = {}
    current_date: dt.date | None = None

    for timestamp in data.datetimes:
        if not is_a_share_trading_minute(timestamp):
            continue
        if current_date != timestamp.date():
            current_date = timestamp.date()
            for symbol, position in positions.items():
                position.sellable_quantity = 0 if buy_dates.get(symbol) == current_date else position.quantity

        bars = {symbol: data.get_bar(timestamp, symbol) for symbol in data.symbols if _has_bar(data, timestamp, symbol)}
        if not bars:
            continue
        last_bars.update(bars)
        equity_before = cash + _market_value(positions, last_bars)
        targets = strategy.target_weights(timestamp, sorted(bars))

        for symbol in sorted(bars):
            position = positions.get(symbol)
            current_quantity = position.quantity if position else 0
            target_value = equity_before * max(targets.get(symbol, 0.0), 0.0)
            current_value = current_quantity * bars[symbol].close
            delta_value = target_value - current_value
            if delta_value < 0:
                cash = _sell_to_target(
                    cash,
                    positions,
                    trades,
                    rejections,
                    timestamp,
                    bars[symbol],
                    -delta_value,
                    commission_rate,
                    stamp_tax_rate,
                    slippage_bps,
                )

        cash_after_sells = cash
        for symbol in sorted(bars):
            position = positions.get(symbol)
            current_quantity = position.quantity if position else 0
            target_value = equity_before * max(targets.get(symbol, 0.0), 0.0)
            current_value = current_quantity * bars[symbol].close
            delta_value = target_value - current_value
            if delta_value > 0:
                cash = _buy_to_target(
                    cash,
                    cash_after_sells,
                    positions,
                    buy_dates,
                    trades,
                    rejections,
                    timestamp,
                    bars[symbol],
                    delta_value,
                    commission_rate,
                    slippage_bps,
                )

        market_value = _market_value(positions, last_bars)
        equity_curve.append(MinuteEquityPoint(timestamp, cash + market_value, cash, market_value))

    return MinuteBacktestResult(initial_cash, cash, positions, trades, rejections, equity_curve)


def write_minute_report(result: MinuteBacktestResult, output_dir: str | Path) -> tuple[Path, Path]:
    import json

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_path = output_path / "minute_backtest_report.md"
    curve_path = output_path / "minute_equity_curve.json"
    total_return = result.equity_curve[-1].equity / result.initial_cash - 1 if result.equity_curve else 0.0
    report_path.write_text(
        "\n".join(
            [
                "# A-Share Minute Backtest",
                "",
                "## Metrics",
                "",
                f"- Total Return: {total_return:.2%}",
                "",
                "## Execution",
                "",
                f"- Trades: {len(result.trades)}",
                f"- Rejections: {len(result.rejections)}",
                f"- Final Cash: {result.cash:.2f}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    curve_path.write_text(
        json.dumps(
            [
                {
                    "timestamp": point.timestamp.isoformat(sep=" "),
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


def _buy_to_target(
    cash: float,
    available_cash: float,
    positions: dict[str, Position],
    buy_dates: dict[str, dt.date],
    trades: list[MinuteTrade],
    rejections: list[MinuteRejection],
    timestamp: dt.datetime,
    bar: MinuteBar,
    delta_value: float,
    commission_rate: float,
    slippage_bps: float,
) -> float:
    price = _apply_slippage(bar.close, "buy", slippage_bps)
    max_value = min(delta_value, available_cash)
    quantity = _round_lot(int(max_value / (price * (1 + commission_rate))))
    if quantity <= 0:
        rejections.append(MinuteRejection(timestamp, bar.symbol, "buy", "insufficient_cash"))
        return cash
    value = quantity * price
    fee = value * commission_rate
    total_cost = value + fee
    if total_cost > cash:
        quantity = _round_lot(int(cash / (price * (1 + commission_rate))))
        value = quantity * price
        fee = value * commission_rate
        total_cost = value + fee
    if quantity <= 0:
        rejections.append(MinuteRejection(timestamp, bar.symbol, "buy", "insufficient_cash"))
        return cash

    position = positions.setdefault(bar.symbol, Position(bar.symbol))
    previous_cost = position.average_cost * position.quantity
    position.quantity += quantity
    position.average_cost = (previous_cost + value) / position.quantity
    position.sellable_quantity = 0
    buy_dates[bar.symbol] = timestamp.date()
    cash -= total_cost
    trades.append(MinuteTrade(timestamp, bar.symbol, "buy", quantity, price, value, fee, 0.0))
    return _clean_money(cash)


def _sell_to_target(
    cash: float,
    positions: dict[str, Position],
    trades: list[MinuteTrade],
    rejections: list[MinuteRejection],
    timestamp: dt.datetime,
    bar: MinuteBar,
    delta_value: float,
    commission_rate: float,
    stamp_tax_rate: float,
    slippage_bps: float,
) -> float:
    position = positions.get(bar.symbol)
    if not position or position.quantity <= 0:
        return cash
    price = _apply_slippage(bar.close, "sell", slippage_bps)
    desired_quantity = _round_lot(int(delta_value / price))
    quantity = min(desired_quantity, position.sellable_quantity)
    quantity = _round_lot(quantity)
    if quantity <= 0:
        rejections.append(MinuteRejection(timestamp, bar.symbol, "sell", "t_plus_one"))
        return cash
    value = quantity * price
    fee = value * commission_rate
    tax = value * stamp_tax_rate
    cash += value - fee - tax
    position.quantity -= quantity
    position.sellable_quantity -= quantity
    if position.quantity == 0:
        position.average_cost = 0.0
    trades.append(MinuteTrade(timestamp, bar.symbol, "sell", quantity, price, value, fee, tax))
    return _clean_money(cash)


def _apply_slippage(price: float, side: str, slippage_bps: float) -> float:
    rate = slippage_bps / 10_000
    adjusted = price * (1 + rate if side == "buy" else 1 - rate)
    return round(adjusted, 4)


def _market_value(positions: dict[str, Position], bars: dict[str, MinuteBar]) -> float:
    total = 0.0
    for symbol, position in positions.items():
        bar = bars.get(symbol)
        if bar is not None:
            total += position.quantity * bar.close
    return total


def _has_bar(data: MinuteMarketData, timestamp: dt.datetime, symbol: str) -> bool:
    try:
        data.get_bar(timestamp, symbol)
    except KeyError:
        return False
    return True

