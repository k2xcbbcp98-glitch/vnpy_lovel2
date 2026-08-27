from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from vnpy_lovel2.models import MarketSnapshot, OrderEvent, TransactionEvent
from vnpy_lovel2.parser import Lovel2ParseError, iter_jsonl, normalize_symbol, parse_line

FIXTURE = Path(__file__).parents[1] / "examples" / "synthetic_l2.jsonl"


def test_synthetic_fixture_parses_all_channels() -> None:
    events = list(iter_jsonl(FIXTURE))

    assert [type(event) for event in events] == [MarketSnapshot, OrderEvent, TransactionEvent]
    market = events[0]
    assert market.symbol == "600000"
    assert market.exchange == "SSE"
    assert market.last_price == 10.15
    assert market.ask_prices[0] == 10.16
    assert market.bid_prices[-1] == 10.05
    assert market.trade_amount_raw == 304_500_000
    assert market.datetime.isoformat() == "2026-08-28T09:30:00.123000+08:00"

    order = events[1]
    assert order.price == 10.15
    assert order.volume == 200

    transaction = events[2]
    assert transaction.price == 10.15
    assert transaction.amount_raw == 10_150_000


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("600000.SH", ("600000", "SSE")),
        ("SH600000", ("600000", "SSE")),
        ("000001.SZ", ("000001", "SZSE")),
        ("SZ000001", ("000001", "SZSE")),
    ],
)
def test_normalize_symbol(source: str, expected: tuple[str, str]) -> None:
    assert normalize_symbol(source) == expected


def test_multiple_payload_records_can_inherit_packet_number() -> None:
    first = "2,600000.SH,600000,20260828,093000124,9001,101500,200,A,B,0,10001,1"
    second_without_packet = "600000.SH,600000,20260828,093000126,9002,101600,300,A,S,0,10002,1"
    row = {
        "schema": "L2_CUSTOMER_RECORD_V2",
        "channel": "order",
        "symbol": "600000.SH",
        "trading_day": "20260828",
        "payload_base64": base64.b64encode(f"{first}#{second_without_packet}".encode()).decode(),
    }

    events = parse_line(json.dumps(row))
    assert len(events) == 2
    assert events[1].packet_number == 2
    assert events[1].order_number == "9002"


def test_invalid_schema_is_rejected() -> None:
    with pytest.raises(Lovel2ParseError, match="unsupported schema"):
        parse_line('{"schema":"unknown","channel":"market"}')


def test_iter_jsonl_filters_symbol_and_channel() -> None:
    events = list(iter_jsonl(FIXTURE, symbols=["600000.SSE"], channels=["tran"]))
    assert len(events) == 1
    assert isinstance(events[0], TransactionEvent)

