"""Conversions from typed Lovel2 records to vn.py objects."""

from __future__ import annotations

from datetime import datetime, timezone

from vnpy.trader.constant import Exchange
from vnpy.trader.object import TickData

from .models import MarketSnapshot


def exchange_from_name(name: str) -> Exchange:
    if name == "SSE":
        return Exchange.SSE
    if name == "SZSE":
        return Exchange.SZSE
    raise ValueError(f"unsupported exchange: {name}")


def market_to_tick(snapshot: MarketSnapshot, gateway_name: str = "LOVEL2") -> TickData:
    """Convert a ten-level snapshot to vn.py's standard five-level TickData."""

    localtime = None
    if snapshot.envelope.local_process_ns:
        localtime = datetime.fromtimestamp(
            snapshot.envelope.local_process_ns / 1_000_000_000,
            tz=timezone.utc,
        ).astimezone(snapshot.datetime.tzinfo)

    tick = TickData(
        gateway_name=gateway_name,
        symbol=snapshot.symbol,
        exchange=exchange_from_name(snapshot.exchange),
        datetime=snapshot.datetime,
        volume=snapshot.trade_volume,
        turnover=0,
        last_price=snapshot.last_price,
        limit_up=snapshot.limit_up,
        limit_down=snapshot.limit_down,
        open_price=snapshot.open_price,
        high_price=snapshot.high_price,
        low_price=snapshot.low_price,
        pre_close=snapshot.previous_close,
        localtime=localtime,
    )
    for level in range(5):
        setattr(tick, f"ask_price_{level + 1}", snapshot.ask_prices[level])
        setattr(tick, f"ask_volume_{level + 1}", snapshot.ask_volumes[level])
        setattr(tick, f"bid_price_{level + 1}", snapshot.bid_prices[level])
        setattr(tick, f"bid_volume_{level + 1}", snapshot.bid_volumes[level])

    tick.extra = {
        "lovel2_market": snapshot,
        "levels": 10,
        "trade_amount_raw": snapshot.trade_amount_raw,
        "amount_unit": "provider-defined; intentionally not normalized",
    }
    return tick

