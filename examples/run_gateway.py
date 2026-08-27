"""Minimal example; replace the synthetic file with an authorized client output."""

from pathlib import Path

from vnpy.event import EventEngine
from vnpy.trader.constant import Exchange
from vnpy.trader.engine import MainEngine
from vnpy.trader.object import SubscribeRequest

from vnpy_lovel2 import EVENT_LOVEL2_MARKET, Lovel2Gateway


def print_depth(event) -> None:
    print(event.data)


root = Path(__file__).resolve().parent
event_engine = EventEngine()
event_engine.register(EVENT_LOVEL2_MARKET, print_depth)
main_engine = MainEngine(event_engine)
main_engine.add_gateway(Lovel2Gateway)
main_engine.connect(
    {"JSONL文件": str(root / "synthetic_l2.jsonl"), "从文件末尾开始": False},
    "LOVEL2",
)
main_engine.subscribe(SubscribeRequest("600000", Exchange.SSE), "LOVEL2")

