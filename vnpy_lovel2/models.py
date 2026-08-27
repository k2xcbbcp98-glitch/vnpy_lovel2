"""Typed representation of Lovel2 customer JSONL records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Channel = Literal["market", "order", "tran"]


@dataclass(frozen=True, slots=True)
class Envelope:
    """Metadata added by the customer delivery edge."""

    schema: str
    channel: Channel
    symbol: str
    trading_day: str
    stream_id: str
    stream_sequence: int
    seller_packet_number: int
    seller_session_id: str
    source_event_ns: int
    local_process_ns: int
    delivery_path: str


@dataclass(frozen=True, slots=True)
class MarketSnapshot:
    """Ten-level snapshot plus aggregate market statistics."""

    envelope: Envelope
    packet_number: int
    market_code: str
    symbol: str
    exchange: str
    datetime: datetime
    status: str
    previous_close: float
    open_price: float
    high_price: float
    low_price: float
    last_price: float
    ask_prices: tuple[float, ...]
    ask_volumes: tuple[int, ...]
    bid_prices: tuple[float, ...]
    bid_volumes: tuple[int, ...]
    trade_count: int
    trade_volume: int
    trade_amount_raw: int
    total_bid_volume: int
    total_ask_volume: int
    average_bid_price: float
    average_ask_price: float
    limit_up: float
    limit_down: float
    total_buy_orders: int
    total_sell_orders: int
    buy_cancel_orders: int
    buy_cancel_volume: int
    sell_cancel_orders: int
    sell_cancel_volume: int
    raw_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OrderEvent:
    """Raw exchange order event; semantics differ between SSE and SZSE."""

    envelope: Envelope
    packet_number: int
    market_code: str
    symbol: str
    exchange: str
    datetime: datetime
    order_number: str
    price: float
    volume: int
    order_type: str
    side: str
    original_order_number: str
    sequence_number: str
    channel_number: str
    raw_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TransactionEvent:
    """Raw exchange transaction event."""

    envelope: Envelope
    packet_number: int
    market_code: str
    symbol: str
    exchange: str
    datetime: datetime
    trade_number: str
    price: float
    volume: int
    amount_raw: int
    side: str
    trade_type: str
    original_number: str
    ask_order_sequence: str
    bid_order_sequence: str
    raw_fields: tuple[str, ...]


Lovel2Event = MarketSnapshot | OrderEvent | TransactionEvent
