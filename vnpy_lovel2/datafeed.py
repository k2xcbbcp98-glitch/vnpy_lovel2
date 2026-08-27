"""Local tick-history datafeed backed by Lovel2 JSONL archives."""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import BarData, HistoryRequest, TickData
from vnpy.trader.setting import SETTINGS

from .adapter import market_to_tick
from .models import MarketSnapshot
from .parser import SHANGHAI_TZ, iter_jsonl

SETTINGS.setdefault("datafeed.lovel2.path", "")


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=SHANGHAI_TZ)


class Datafeed(BaseDatafeed):
    """Query local snapshot history; bar aggregation is deliberately out of scope."""

    def __init__(self) -> None:
        self.path: Path | None = None

    def init(self, output: Callable = print) -> bool:
        raw_path = str(SETTINGS.get("datafeed.lovel2.path", "")).strip()
        raw_path = raw_path or os.environ.get("LOVEL2_JSONL_PATH", "").strip()
        if not raw_path:
            output("Lovel2 datafeed 未配置 datafeed.lovel2.path 或 LOVEL2_JSONL_PATH")
            return False
        self.path = Path(raw_path).expanduser().resolve()
        if not self.path.is_file():
            output(f"Lovel2 JSONL 文件不存在：{self.path}")
            return False
        return True

    def query_bar_history(
        self,
        req: HistoryRequest,
        output: Callable = print,
    ) -> list[BarData]:
        output("Lovel2 datafeed 只提供原始 Tick；请在本地明确规则后聚合 K 线")
        return []

    def query_tick_history(
        self,
        req: HistoryRequest,
        output: Callable = print,
    ) -> list[TickData]:
        if self.path is None and not self.init(output):
            return []
        assert self.path is not None
        try:
            snapshots = iter_jsonl(
                self.path,
                symbols=[req.symbol],
                channels=["market"],
                start=_aware(req.start),
                end=_aware(req.end),
                ignore_errors=True,
            )
            return [
                market_to_tick(item)
                for item in snapshots
                if isinstance(item, MarketSnapshot) and item.exchange == req.exchange.value
            ]
        except OSError as exc:
            output(f"读取 Lovel2 JSONL 失败：{exc}")
            return []

