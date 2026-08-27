"""Public package interface for vnpy_lovel2."""

from .datafeed import Datafeed
from .gateway import (
    EVENT_LOVEL2_MARKET,
    EVENT_LOVEL2_ORDER,
    EVENT_LOVEL2_TRANSACTION,
    Lovel2Gateway,
)
from .models import Envelope, MarketSnapshot, OrderEvent, TransactionEvent
from .parser import Lovel2ParseError, iter_jsonl, parse_line, parse_record

__version__ = "0.1.0"

__all__ = [
    "EVENT_LOVEL2_MARKET",
    "EVENT_LOVEL2_ORDER",
    "EVENT_LOVEL2_TRANSACTION",
    "Datafeed",
    "Envelope",
    "Lovel2Gateway",
    "Lovel2ParseError",
    "MarketSnapshot",
    "OrderEvent",
    "TransactionEvent",
    "iter_jsonl",
    "parse_line",
    "parse_record",
]

