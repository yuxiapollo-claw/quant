"""PTrade data export template.

Run this inside the official PTrade strategy/research environment. It only
reads market data and writes CSV files; it does not place orders.

Adjust the API call names if your broker's PTrade build uses `get_history`
instead of `get_price`.
"""

import csv


DAILY_FIELDS = [
    "time",
    "code",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "money",
    "preclose",
    "paused",
    "is_st",
    "high_limit",
    "low_limit",
]

MINUTE_FIELDS = ["time", "code", "open", "high", "low", "close", "volume", "money"]


def initialize(context):
    # Edit these values in PTrade before running.
    context.export_symbols = ["000001.SZ", "600000.SH"]
    context.start_date = "20260105"
    context.end_date = "20260130"
    context.daily_output = "ptrade_daily_raw.csv"
    context.minute_output = "ptrade_1m_raw.csv"


def handle_data(context, data):
    export_daily(context.export_symbols, context.start_date, context.end_date, context.daily_output)
    export_minute(context.export_symbols, context.start_date, context.end_date, context.minute_output, frequency="1m")


def export_daily(symbols, start_date, end_date, output_path):
    rows = []
    for symbol in symbols:
        frame = get_price(symbol, start_date=start_date, end_date=end_date, frequency="1d", fields=DAILY_FIELDS)
        rows.extend(_frame_to_rows(frame, symbol, DAILY_FIELDS))
    _write_csv(output_path, DAILY_FIELDS, rows)


def export_minute(symbols, start_date, end_date, output_path, frequency="1m"):
    rows = []
    for symbol in symbols:
        frame = get_price(symbol, start_date=start_date, end_date=end_date, frequency=frequency, fields=MINUTE_FIELDS)
        rows.extend(_frame_to_rows(frame, symbol, MINUTE_FIELDS))
    _write_csv(output_path, MINUTE_FIELDS, rows)


def _frame_to_rows(frame, symbol, fields):
    rows = []
    for index, row in frame.iterrows():
        record = {field: row.get(field, "") for field in fields}
        record["code"] = record.get("code") or symbol
        record["time"] = record.get("time") or str(index)
        rows.append(record)
    return rows


def _write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

