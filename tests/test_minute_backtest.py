import datetime as dt

from quant_platform.minute_backtest import (
    MinuteTargetWeightStrategy,
    is_a_share_trading_minute,
    run_minute_backtest,
)
from quant_platform.minute_data import MinuteBar, MinuteMarketData


def mbar(timestamp, close=10.0):
    return MinuteBar(
        datetime=timestamp,
        symbol="000001.XSHE",
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1000,
        amount=close * 1000,
    )


def test_is_a_share_trading_minute_filters_lunch_and_after_close():
    day = dt.date(2026, 1, 5)

    assert is_a_share_trading_minute(dt.datetime.combine(day, dt.time(9, 30))) is True
    assert is_a_share_trading_minute(dt.datetime.combine(day, dt.time(11, 30))) is True
    assert is_a_share_trading_minute(dt.datetime.combine(day, dt.time(11, 31))) is False
    assert is_a_share_trading_minute(dt.datetime.combine(day, dt.time(13, 0))) is True
    assert is_a_share_trading_minute(dt.datetime.combine(day, dt.time(15, 1))) is False


def test_minute_backtest_buys_with_slippage_and_filters_non_trading_minutes():
    day = dt.date(2026, 1, 5)
    data = MinuteMarketData(
        [
            mbar(dt.datetime.combine(day, dt.time(9, 0)), close=9.0),
            mbar(dt.datetime.combine(day, dt.time(9, 30)), close=10.0),
        ]
    )
    strategy = MinuteTargetWeightStrategy({(dt.datetime.combine(day, dt.time(9, 30)), "000001.XSHE"): 1.0})

    result = run_minute_backtest(data, strategy, initial_cash=10_500, commission_rate=0, stamp_tax_rate=0, slippage_bps=10)

    assert len(result.trades) == 1
    assert result.trades[0].price == 10.01
    assert result.trades[0].quantity == 1000
    assert result.cash == 490.0
    assert [point.timestamp.time() for point in result.equity_curve] == [dt.time(9, 30)]


def test_minute_backtest_enforces_t_plus_one_sell_restriction():
    day1 = dt.date(2026, 1, 5)
    day2 = dt.date(2026, 1, 6)
    ts1 = dt.datetime.combine(day1, dt.time(9, 30))
    ts2 = dt.datetime.combine(day1, dt.time(14, 0))
    ts3 = dt.datetime.combine(day2, dt.time(9, 30))
    data = MinuteMarketData([mbar(ts1, close=10.0), mbar(ts2, close=12.0), mbar(ts3, close=12.0)])
    strategy = MinuteTargetWeightStrategy(
        {
            (ts1, "000001.XSHE"): 1.0,
            (ts2, "000001.XSHE"): 0.0,
            (ts3, "000001.XSHE"): 0.0,
        }
    )

    result = run_minute_backtest(data, strategy, initial_cash=10_000, commission_rate=0, stamp_tax_rate=0)

    assert [trade.side for trade in result.trades] == ["buy", "sell"]
    assert result.trades[1].timestamp == ts3
    assert any(event.reason == "t_plus_one" and event.timestamp == ts2 for event in result.rejections)
    assert result.positions["000001.XSHE"].quantity == 0
    assert result.cash == 12_000
