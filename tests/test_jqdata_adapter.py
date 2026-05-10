import csv
import datetime as dt

from quant_platform.data import load_daily_bars_csv
from quant_platform.jqdata_adapter import JQDataDailyClient, export_jqdata_daily_to_canonical


class FakeFrame:
    def __init__(self, rows):
        self._rows = rows

    def iterrows(self):
        for row in self._rows:
            yield row["date"], row


class FakeJQDataSdk:
    def __init__(self):
        self.auth_calls = []
        self.price_calls = []
        self.extras_calls = []

    def auth(self, username, password):
        self.auth_calls.append((username, password))

    def get_price(self, securities, start_date, end_date, frequency, fields, fq, panel):
        self.price_calls.append(
            {
                "securities": securities,
                "start_date": start_date,
                "end_date": end_date,
                "frequency": frequency,
                "fields": fields,
                "fq": fq,
                "panel": panel,
            }
        )
        return {
            "000001.XSHE": FakeFrame(
                [
                    {
                        "date": dt.date(2026, 1, 5),
                        "open": 10,
                        "high": 10.5,
                        "low": 9.8,
                        "close": 10.2,
                        "volume": 1200,
                        "money": 12240,
                        "pre_close": 10,
                        "paused": 0,
                        "high_limit": 11,
                        "low_limit": 9,
                    }
                ]
            )
        }

    def get_extras(self, field, securities, start_date, end_date, df):
        self.extras_calls.append(
            {
                "field": field,
                "securities": securities,
                "start_date": start_date,
                "end_date": end_date,
                "df": df,
            }
        )
        return {
            "000001.XSHE": {
                dt.date(2026, 1, 5): False,
            }
        }


def test_jqdata_daily_client_fetches_and_converts_daily_bars():
    sdk = FakeJQDataSdk()
    client = JQDataDailyClient("user", "pass", sdk=sdk)

    bars = client.fetch_daily_bars(["000001.XSHE"], dt.date(2026, 1, 5), dt.date(2026, 1, 6), fq="pre")

    assert sdk.auth_calls == [("user", "pass")]
    assert sdk.price_calls[0]["fq"] == "pre"
    assert sdk.price_calls[0]["fields"] == [
        "open",
        "close",
        "high",
        "low",
        "volume",
        "money",
        "pre_close",
        "paused",
        "high_limit",
        "low_limit",
    ]
    assert len(bars) == 1
    assert bars[0].symbol == "000001.XSHE"
    assert bars[0].amount == 12240
    assert bars[0].is_st is False
    assert bars[0].limit_up == 11


def test_jqdata_daily_client_can_request_unadjusted_prices():
    sdk = FakeJQDataSdk()
    client = JQDataDailyClient("user", "pass", sdk=sdk)

    client.fetch_daily_bars(["000001.XSHE"], dt.date(2026, 1, 5), dt.date(2026, 1, 6), fq=None)

    assert sdk.price_calls[0]["fq"] is None


def test_export_jqdata_daily_to_canonical_writes_loadable_csv(tmp_path):
    sdk = FakeJQDataSdk()
    client = JQDataDailyClient("user", "pass", sdk=sdk)
    output_path = tmp_path / "jqdata_daily.csv"

    rows = export_jqdata_daily_to_canonical(
        client,
        ["000001.XSHE"],
        dt.date(2026, 1, 5),
        dt.date(2026, 1, 6),
        output_path,
    )

    assert rows == 1
    data = load_daily_bars_csv(output_path)
    bar = data.get_bar(dt.date(2026, 1, 5), "000001.XSHE")
    assert bar.close == 10.2
    assert bar.paused is False


def test_export_jqdata_daily_to_canonical_writes_stable_header(tmp_path):
    sdk = FakeJQDataSdk()
    client = JQDataDailyClient("user", "pass", sdk=sdk)
    output_path = tmp_path / "jqdata_daily.csv"

    export_jqdata_daily_to_canonical(client, ["000001.XSHE"], dt.date(2026, 1, 5), dt.date(2026, 1, 6), output_path)

    with output_path.open(encoding="utf-8") as handle:
        header = next(csv.reader(handle))
    assert header == [
        "date",
        "symbol",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "pre_close",
        "paused",
        "is_st",
        "limit_up",
        "limit_down",
    ]
