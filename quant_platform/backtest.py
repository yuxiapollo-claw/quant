from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Mapping

from .data import DailyBar, MarketData


BOARD_LOT = 100


@dataclass(slots=True)
class Position:
    symbol: str
    quantity: int = 0
    sellable_quantity: int = 0
    average_cost: float = 0.0


@dataclass(frozen=True, slots=True)
class Trade:
    date: dt.date
    symbol: str
    side: str
    quantity: int
    price: float
    value: float
    fee: float
    tax: float


@dataclass(frozen=True, slots=True)
class Rejection:
    date: dt.date
    symbol: str
    side: str
    reason: str


@dataclass(frozen=True, slots=True)
class EquityPoint:
    date: dt.date
    equity: float
    cash: float
    market_value: float


@dataclass(slots=True)
class BacktestResult:
    initial_cash: float
    cash: float
    positions: dict[str, Position]
    trades: list[Trade]
    rejections: list[Rejection]
    equity_curve: list[EquityPoint]


class EqualWeightSignalStrategy:
    """Simple target-weight strategy used for platform smoke tests."""

    def __init__(self, weights: Mapping[object, float]):
        self._weights = dict(weights)

    def target_weights(self, date: dt.date, symbols: list[str]) -> dict[str, float]:
        dated = {
            symbol: float(self._weights.get((date, symbol), 0.0))
            for symbol in symbols
            if (date, symbol) in self._weights
        }
        if dated:
            return dated
        return {symbol: float(self._weights.get(symbol, 0.0)) for symbol in symbols}


def run_backtest(
    data: MarketData,
    strategy: EqualWeightSignalStrategy,
    *,
    initial_cash: float = 1_000_000.0,
    commission_rate: float = 0.0003,
    stamp_tax_rate: float = 0.001,
) -> BacktestResult:
    cash = float(initial_cash)
    positions: dict[str, Position] = {}
    trades: list[Trade] = []
    rejections: list[Rejection] = []
    equity_curve: list[EquityPoint] = []

    for trade_date in data.dates:
        for position in positions.values():
            position.sellable_quantity = position.quantity

        bars = {bar.symbol: bar for bar in data.bars_for_date(trade_date)}
        equity_before = cash + _market_value(positions, bars)
        targets = strategy.target_weights(trade_date, sorted(bars))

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
                    trade_date,
                    bars[symbol],
                    -delta_value,
                    commission_rate,
                    stamp_tax_rate,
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
                    trades,
                    rejections,
                    trade_date,
                    bars[symbol],
                    delta_value,
                    commission_rate,
                )

        market_value = _market_value(positions, bars)
        equity_curve.append(EquityPoint(trade_date, cash + market_value, cash, market_value))

    return BacktestResult(initial_cash, cash, positions, trades, rejections, equity_curve)


def _buy_to_target(
    cash: float,
    available_cash: float,
    positions: dict[str, Position],
    trades: list[Trade],
    rejections: list[Rejection],
    date: dt.date,
    bar: DailyBar,
    delta_value: float,
    commission_rate: float,
) -> float:
    if bar.paused:
        rejections.append(Rejection(date, bar.symbol, "buy", "paused"))
        return cash
    if bar.close >= bar.limit_up:
        rejections.append(Rejection(date, bar.symbol, "buy", "limit_up"))
        return cash

    max_value = min(delta_value, available_cash)
    quantity = _round_lot(int(max_value / (bar.close * (1 + commission_rate))))
    if quantity <= 0:
        rejections.append(Rejection(date, bar.symbol, "buy", "insufficient_cash"))
        return cash

    value = quantity * bar.close
    fee = value * commission_rate
    total_cost = value + fee
    if total_cost > cash:
        quantity = _round_lot(int(cash / (bar.close * (1 + commission_rate))))
        value = quantity * bar.close
        fee = value * commission_rate
        total_cost = value + fee
    if quantity <= 0:
        rejections.append(Rejection(date, bar.symbol, "buy", "insufficient_cash"))
        return cash

    position = positions.setdefault(bar.symbol, Position(bar.symbol))
    previous_cost = position.average_cost * position.quantity
    position.quantity += quantity
    position.average_cost = (previous_cost + value) / position.quantity
    cash -= total_cost
    trades.append(Trade(date, bar.symbol, "buy", quantity, bar.close, value, fee, 0.0))
    return _clean_money(cash)


def _sell_to_target(
    cash: float,
    positions: dict[str, Position],
    trades: list[Trade],
    rejections: list[Rejection],
    date: dt.date,
    bar: DailyBar,
    delta_value: float,
    commission_rate: float,
    stamp_tax_rate: float,
) -> float:
    position = positions.get(bar.symbol)
    if not position or position.quantity <= 0:
        return cash
    if bar.paused:
        rejections.append(Rejection(date, bar.symbol, "sell", "paused"))
        return cash
    if bar.close <= bar.limit_down:
        rejections.append(Rejection(date, bar.symbol, "sell", "limit_down"))
        return cash

    desired_quantity = _round_lot(int(delta_value / bar.close))
    quantity = min(desired_quantity, position.sellable_quantity)
    quantity = _round_lot(quantity)
    if quantity <= 0:
        rejections.append(Rejection(date, bar.symbol, "sell", "t_plus_one"))
        return cash

    value = quantity * bar.close
    fee = value * commission_rate
    tax = value * stamp_tax_rate
    cash += value - fee - tax
    position.quantity -= quantity
    position.sellable_quantity -= quantity
    if position.quantity == 0:
        position.average_cost = 0.0
    trades.append(Trade(date, bar.symbol, "sell", quantity, bar.close, value, fee, tax))
    return _clean_money(cash)


def _market_value(positions: dict[str, Position], bars: dict[str, DailyBar]) -> float:
    total = 0.0
    for symbol, position in positions.items():
        bar = bars.get(symbol)
        if bar is not None:
            total += position.quantity * bar.close
    return total


def _round_lot(quantity: int) -> int:
    return max(quantity // BOARD_LOT * BOARD_LOT, 0)


def _clean_money(value: float) -> float:
    return round(value, 10)

