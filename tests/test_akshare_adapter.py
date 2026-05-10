import datetime as dt

from quant_platform.akshare_adapter import AKShareDailyClient, export_akshare_daily_to_canonical
from quant_platform.data import load_daily_bars_csv


class FakeFrame:
    def __init__(self, rows):
        self._rows = rows

    def iterrows(self):
        for index, row in enumerate(self._rows):
            yield index, row


class FakeAKShareSdk:
    def __init__(self):
        self.calls = []

    def stock_zh_a_hist(self, symbol, period, start_date, end_date, adjust):
        self.calls.append(
            {
                "symbol": symbol,
                "period": period,
                "start_date": start_date,
                "end_date": end_date,
                "adjust": adjust,
            }
        )
        return FakeFrame(
            [
                {
                    "日期": "2026-01-05",
                    "股票代码": "000001",
                    "开盘": 10.0,
                    "收盘": 10.2,
                    "最高": 10.5,
                    "最低": 9.8,
                    "成交量": 1200,
                    "成交额": 12240,
                    "涨跌额": 0.2,
                },
                {
                    "日期": "2026-01-06",
                    "股票代码": "000001",
                    "开盘": 10.4,
                    "收盘": 10.7,
                    "最高": 10.8,
                    "最低": 10.3,
                    "成交量": 1300,
                    "成交额": 13910,
                    "涨跌额": 0.5,
                },
            ]
        )


def test_akshare_daily_client_fetches_and_converts_daily_bars():
    sdk = FakeAKShareSdk()
    client = AKShareDailyClient(sdk=sdk)

    bars = client.fetch_daily_bars(["000001.XSHE"], dt.date(2026, 1, 5), dt.date(2026, 1, 6), adjust="qfq")

    assert sdk.calls == [
        {
            "symbol": "000001",
            "period": "daily",
            "start_date": "20260105",
            "end_date": "20260106",
            "adjust": "qfq",
        }
    ]
    assert [bar.date for bar in bars] == [dt.date(2026, 1, 5), dt.date(2026, 1, 6)]
    assert bars[0].symbol == "000001.XSHE"
    assert bars[0].pre_close == 10.0
    assert bars[0].limit_up == 11.0
    assert bars[0].limit_down == 9.0
    assert bars[0].paused is False
    assert bars[0].is_st is False


def test_export_akshare_daily_to_canonical_writes_loadable_csv(tmp_path):
    client = AKShareDailyClient(sdk=FakeAKShareSdk())
    output_path = tmp_path / "akshare_daily.csv"

    rows = export_akshare_daily_to_canonical(
        client,
        ["000001.XSHE"],
        dt.date(2026, 1, 5),
        dt.date(2026, 1, 6),
        output_path,
        adjust="",
    )

    assert rows == 2
    data = load_daily_bars_csv(output_path)
    assert data.get_bar(dt.date(2026, 1, 6), "000001.XSHE").close == 10.7
