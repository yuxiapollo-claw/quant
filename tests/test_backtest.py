import datetime as dt

from quant_platform.backtest import EqualWeightSignalStrategy, run_backtest
from quant_platform.data import DailyBar, MarketData


def bar(date, symbol, close=10.0, paused=False, limit_up=None, limit_down=None):
    return DailyBar(
        date=date,
        symbol=symbol,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1000000,
        amount=close * 1000000,
        pre_close=close,
        paused=paused,
        is_st=False,
        limit_up=limit_up if limit_up is not None else close * 1.1,
        limit_down=limit_down if limit_down is not None else close * 0.9,
    )


def test_backtest_buys_board_lots_only_and_keeps_cash_after_rounding():
    trade_date = dt.date(2026, 1, 5)
    data = MarketData([bar(trade_date, "000001.XSHE", close=10.0)])
    strategy = EqualWeightSignalStrategy({"000001.XSHE": 1.0})

    result = run_backtest(data, strategy, initial_cash=10_500, commission_rate=0, stamp_tax_rate=0)

    assert result.trades[0].quantity == 1000
    assert result.positions["000001.XSHE"].quantity == 1000
    assert result.cash == 500


def test_backtest_rejects_suspended_and_limit_up_buys():
    trade_date = dt.date(2026, 1, 5)
    data = MarketData(
        [
            bar(trade_date, "000001.XSHE", close=10.0, paused=True),
            bar(trade_date, "600000.XSHG", close=11.0, limit_up=11.0),
        ]
    )
    strategy = EqualWeightSignalStrategy({"000001.XSHE": 0.5, "600000.XSHG": 0.5})

    result = run_backtest(data, strategy, initial_cash=20_000, commission_rate=0, stamp_tax_rate=0)

    assert result.trades == []
    assert {event.reason for event in result.rejections} == {"paused", "limit_up"}


def test_backtest_enforces_t_plus_one_sell_restriction():
    day1 = dt.date(2026, 1, 5)
    day2 = dt.date(2026, 1, 6)
    data = MarketData(
        [
            bar(day1, "000001.XSHE", close=10.0),
            bar(day2, "000001.XSHE", close=12.0),
        ]
    )
    strategy = EqualWeightSignalStrategy(
        {
            (day1, "000001.XSHE"): 1.0,
            (day2, "000001.XSHE"): 0.0,
        }
    )

    result = run_backtest(data, strategy, initial_cash=10_000, commission_rate=0, stamp_tax_rate=0)

    assert [trade.side for trade in result.trades] == ["buy", "sell"]
    assert result.trades[0].date == day1
    assert result.trades[1].date == day2
    assert result.positions["000001.XSHE"].quantity == 0
    assert result.cash == 12_000


def test_backtest_does_not_sell_when_price_is_limit_down():
    day1 = dt.date(2026, 1, 5)
    day2 = dt.date(2026, 1, 6)
    data = MarketData(
        [
            bar(day1, "000001.XSHE", close=10.0),
            bar(day2, "000001.XSHE", close=9.0, limit_down=9.0),
        ]
    )
    strategy = EqualWeightSignalStrategy(
        {
            (day1, "000001.XSHE"): 1.0,
            (day2, "000001.XSHE"): 0.0,
        }
    )

    result = run_backtest(data, strategy, initial_cash=10_000, commission_rate=0, stamp_tax_rate=0)

    assert [trade.side for trade in result.trades] == ["buy"]
    assert result.positions["000001.XSHE"].quantity == 1000
    assert any(event.reason == "limit_down" for event in result.rejections)

