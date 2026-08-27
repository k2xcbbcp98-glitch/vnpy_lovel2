"""Parser for the credential-free output produced by the Lovel2 client."""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Iterable, Iterator, Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .models import Envelope, Lovel2Event, MarketSnapshot, OrderEvent, TransactionEvent

SCHEMA = "L2_CUSTOMER_RECORD_V2"
PRICE_SCALE = 10_000
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")
FIELD_COUNTS = {"market": 66, "order": 13, "tran": 14}


class Lovel2ParseError(ValueError):
    """Raised when a delivery record is malformed or unsupported."""


def _integer(value: Any, name: str) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError) as exc:
        raise Lovel2ParseError(f"{name} is not an integer") from exc


def _decimal(value: Any, name: str, *, scaled: bool = False) -> float:
    try:
        number = float(value or 0)
    except (TypeError, ValueError) as exc:
        raise Lovel2ParseError(f"{name} is not numeric") from exc
    return number / PRICE_SCALE if scaled else number


def normalize_symbol(market_code: str, fallback: str = "") -> tuple[str, str]:
    """Return a six-digit symbol and vn.py-style exchange name."""

    text = (market_code or fallback).strip().upper()
    compact = text.replace("-", ".").replace("_", ".")
    parts = [part for part in compact.split(".") if part]

    code = ""
    venue = ""
    if len(parts) >= 2:
        if parts[0].isdigit():
            code, venue = parts[0], parts[-1]
        elif parts[-1].isdigit():
            venue, code = parts[0], parts[-1]
    elif text[:2] in {"SH", "SZ"} and text[2:].isdigit():
        venue, code = text[:2], text[2:]
    elif text[-2:] in {"SH", "SZ"} and text[:-2].isdigit():
        code, venue = text[:-2], text[-2:]
    elif text.isdigit():
        code = text

    if not code:
        fallback_digits = "".join(char for char in fallback if char.isdigit())
        code = fallback_digits or fallback
    code = code.zfill(6) if code.isdigit() else code

    if venue in {"SH", "SSE", "XSHG"}:
        exchange = "SSE"
    elif venue in {"SZ", "SZSE", "XSHE"}:
        exchange = "SZSE"
    elif code.startswith(("5", "6", "9", "11")):
        exchange = "SSE"
    else:
        exchange = "SZSE"
    return code, exchange


def parse_exchange_datetime(trading_day: str, exchange_time: str) -> datetime:
    """Parse YYYYMMDD plus HHMMSSmmm into an Asia/Shanghai datetime."""

    day = "".join(char for char in str(trading_day) if char.isdigit())
    clock = "".join(char for char in str(exchange_time) if char.isdigit()).zfill(9)
    if len(day) != 8 or len(clock) < 6:
        raise Lovel2ParseError("invalid trading day or exchange time")
    try:
        base = datetime.strptime(day + clock[:6], "%Y%m%d%H%M%S").replace(tzinfo=SHANGHAI_TZ)
        milliseconds = int((clock[6:9] or "0").ljust(3, "0"))
    except ValueError as exc:
        raise Lovel2ParseError("invalid trading day or exchange time") from exc
    return base + timedelta(milliseconds=milliseconds)


def decode_payload(payload_base64: str) -> str:
    """Decode one base64 payload without accepting invalid trailing bytes."""

    try:
        payload = base64.b64decode(payload_base64, validate=True)
        return payload.decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, TypeError) as exc:
        raise Lovel2ParseError("payload_base64 is not valid UTF-8 base64") from exc


def _envelope(row: Mapping[str, Any]) -> Envelope:
    schema = str(row.get("schema", ""))
    if schema != SCHEMA:
        raise Lovel2ParseError(f"unsupported schema: {schema or '<missing>'}")
    channel = str(row.get("channel", ""))
    if channel not in FIELD_COUNTS:
        raise Lovel2ParseError(f"unsupported channel: {channel or '<missing>'}")
    return Envelope(
        schema=schema,
        channel=channel,  # type: ignore[arg-type]
        symbol=str(row.get("symbol", "")),
        trading_day=str(row.get("trading_day", "")),
        stream_id=str(row.get("stream_id", "")),
        stream_sequence=_integer(row.get("stream_sequence"), "stream_sequence"),
        seller_packet_number=_integer(row.get("seller_packet_number"), "seller_packet_number"),
        seller_session_id=str(row.get("seller_session_id", "")),
        source_event_ns=_integer(row.get("source_event_ns"), "source_event_ns"),
        local_process_ns=_integer(row.get("local_process_ns"), "local_process_ns"),
        delivery_path=str(row.get("delivery_path", "")),
    )


def _payload_records(channel: str, payload: str) -> Iterator[tuple[str, ...]]:
    expected = FIELD_COUNTS[channel]
    first_packet = ""
    for index, raw_record in enumerate(payload.split("#")):
        if not raw_record:
            continue
        fields = tuple(field.strip() for field in raw_record.split(","))
        if index == 0 and fields:
            first_packet = fields[0]
        if len(fields) == expected - 1 and first_packet:
            fields = (first_packet, *fields)
        if len(fields) != expected:
            raise Lovel2ParseError(
                f"{channel} payload has {len(fields)} fields; expected {expected}"
            )
        yield fields


def _market(envelope: Envelope, fields: tuple[str, ...]) -> MarketSnapshot:
    symbol, exchange = normalize_symbol(fields[1], fields[2] or envelope.symbol)
    return MarketSnapshot(
        envelope=envelope,
        packet_number=_integer(fields[0], "packet_number"),
        market_code=fields[1],
        symbol=symbol,
        exchange=exchange,
        datetime=parse_exchange_datetime(fields[3], fields[4]),
        status=fields[5],
        previous_close=_decimal(fields[6], "previous_close", scaled=True),
        open_price=_decimal(fields[7], "open_price", scaled=True),
        high_price=_decimal(fields[8], "high_price", scaled=True),
        low_price=_decimal(fields[9], "low_price", scaled=True),
        last_price=_decimal(fields[10], "last_price", scaled=True),
        ask_prices=tuple(_decimal(value, "ask_price", scaled=True) for value in fields[11:21]),
        ask_volumes=tuple(_integer(value, "ask_volume") for value in fields[21:31]),
        bid_prices=tuple(_decimal(value, "bid_price", scaled=True) for value in fields[31:41]),
        bid_volumes=tuple(_integer(value, "bid_volume") for value in fields[41:51]),
        trade_count=_integer(fields[51], "trade_count"),
        trade_volume=_integer(fields[52], "trade_volume"),
        trade_amount_raw=_integer(fields[53], "trade_amount_raw"),
        total_bid_volume=_integer(fields[54], "total_bid_volume"),
        total_ask_volume=_integer(fields[55], "total_ask_volume"),
        average_bid_price=_decimal(fields[56], "average_bid_price", scaled=True),
        average_ask_price=_decimal(fields[57], "average_ask_price", scaled=True),
        limit_up=_decimal(fields[58], "limit_up", scaled=True),
        limit_down=_decimal(fields[59], "limit_down", scaled=True),
        total_buy_orders=_integer(fields[60], "total_buy_orders"),
        total_sell_orders=_integer(fields[61], "total_sell_orders"),
        buy_cancel_orders=_integer(fields[62], "buy_cancel_orders"),
        buy_cancel_volume=_integer(fields[63], "buy_cancel_volume"),
        sell_cancel_orders=_integer(fields[64], "sell_cancel_orders"),
        sell_cancel_volume=_integer(fields[65], "sell_cancel_volume"),
        raw_fields=fields,
    )


def _order(envelope: Envelope, fields: tuple[str, ...]) -> OrderEvent:
    symbol, exchange = normalize_symbol(fields[1], fields[2] or envelope.symbol)
    return OrderEvent(
        envelope=envelope,
        packet_number=_integer(fields[0], "packet_number"),
        market_code=fields[1],
        symbol=symbol,
        exchange=exchange,
        datetime=parse_exchange_datetime(fields[3], fields[4]),
        order_number=fields[5],
        price=_decimal(fields[6], "order_price", scaled=True),
        volume=_integer(fields[7], "order_volume"),
        order_type=fields[8],
        side=fields[9],
        original_order_number=fields[10],
        sequence_number=fields[11],
        channel_number=fields[12],
        raw_fields=fields,
    )


def _transaction(envelope: Envelope, fields: tuple[str, ...]) -> TransactionEvent:
    symbol, exchange = normalize_symbol(fields[1], fields[2] or envelope.symbol)
    return TransactionEvent(
        envelope=envelope,
        packet_number=_integer(fields[0], "packet_number"),
        market_code=fields[1],
        symbol=symbol,
        exchange=exchange,
        datetime=parse_exchange_datetime(fields[3], fields[4]),
        trade_number=fields[5],
        price=_decimal(fields[6], "trade_price", scaled=True),
        volume=_integer(fields[7], "trade_volume"),
        amount_raw=_integer(fields[8], "trade_amount_raw"),
        side=fields[9],
        trade_type=fields[10],
        original_number=fields[11],
        ask_order_sequence=fields[12],
        bid_order_sequence=fields[13],
        raw_fields=fields,
    )


def parse_record(row: Mapping[str, Any]) -> list[Lovel2Event]:
    """Parse one outer JSON object; a payload may contain multiple records."""

    envelope = _envelope(row)
    payload = decode_payload(str(row.get("payload_base64", "")))
    events: list[Lovel2Event] = []
    for fields in _payload_records(envelope.channel, payload):
        if envelope.channel == "market":
            events.append(_market(envelope, fields))
        elif envelope.channel == "order":
            events.append(_order(envelope, fields))
        else:
            events.append(_transaction(envelope, fields))
    return events


def parse_line(line: str) -> list[Lovel2Event]:
    """Parse one JSONL line."""

    try:
        row = json.loads(line)
    except json.JSONDecodeError as exc:
        raise Lovel2ParseError("line is not valid JSON") from exc
    if not isinstance(row, dict):
        raise Lovel2ParseError("JSONL row must be an object")
    return parse_record(row)


def iter_jsonl(
    path: str | Path,
    *,
    symbols: Iterable[str] | None = None,
    channels: Iterable[str] | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    ignore_errors: bool = False,
) -> Iterator[Lovel2Event]:
    """Stream selected records from a local JSONL file without loading it into memory."""

    wanted_symbols = {normalize_symbol(symbol)[0] for symbol in symbols or ()}
    wanted_channels = set(channels or ())
    with Path(path).expanduser().open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                parsed = parse_line(line)
            except Lovel2ParseError as exc:
                if ignore_errors:
                    continue
                raise Lovel2ParseError(f"line {line_number}: {exc}") from exc
            for event in parsed:
                if wanted_symbols and event.symbol not in wanted_symbols:
                    continue
                if wanted_channels and event.envelope.channel not in wanted_channels:
                    continue
                if start and event.datetime < start:
                    continue
                if end and event.datetime > end:
                    continue
                yield event
