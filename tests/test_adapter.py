from pathlib import Path

from vnpy_lovel2.adapter import market_to_tick
from vnpy_lovel2.models import MarketSnapshot
from vnpy_lovel2.parser import iter_jsonl

FIXTURE = Path(__file__).parents[1] / "examples" / "synthetic_l2.jsonl"


def test_market_snapshot_maps_to_vnpy_tick() -> None:
    snapshot = next(item for item in iter_jsonl(FIXTURE) if isinstance(item, MarketSnapshot))
    tick = market_to_tick(snapshot)

    assert tick.vt_symbol == "600000.SSE"
    assert tick.last_price == 10.15
    assert tick.ask_price_5 == 10.20
    assert tick.bid_price_5 == 10.10
    assert tick.turnover == 0
    assert tick.extra["levels"] == 10
    assert tick.extra["trade_amount_raw"] == 304_500_000

