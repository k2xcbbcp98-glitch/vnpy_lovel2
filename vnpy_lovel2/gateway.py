"""Read-only vn.py gateway for the Lovel2 customer JSONL stream."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, ClassVar

from vnpy.event import EventEngine
from vnpy.trader.constant import Exchange
from vnpy.trader.gateway import BaseGateway
from vnpy.trader.object import CancelRequest, OrderRequest, SubscribeRequest

from .adapter import market_to_tick
from .models import MarketSnapshot, OrderEvent, TransactionEvent
from .parser import Lovel2ParseError, normalize_symbol, parse_line
from .runtime import ClientRunner, JsonlTailer, configured_output_path

EVENT_LOVEL2_MARKET = "eLovel2Market"
EVENT_LOVEL2_ORDER = "eLovel2Order"
EVENT_LOVEL2_TRANSACTION = "eLovel2Transaction"


class Lovel2Gateway(BaseGateway):
    """Consume local customer output; this gateway cannot place orders."""

    default_name = "LOVEL2"
    default_setting: ClassVar[dict[str, str | bool]] = {
        "JSONL文件": "",
        "客户端配置": "",
        "客户端程序": "",
        "自动启动客户端": False,
        "从文件末尾开始": True,
    }
    exchanges: ClassVar[list[Exchange]] = [Exchange.SSE, Exchange.SZSE]

    def __init__(self, event_engine: EventEngine, gateway_name: str) -> None:
        super().__init__(event_engine, gateway_name)
        self._tailer: JsonlTailer | None = None
        self._runner: ClientRunner | None = None
        self._subscriptions: set[tuple[str, Exchange]] = set()
        self._lock = threading.Lock()
        self._parse_errors = 0

    def connect(self, setting: dict[str, Any]) -> None:
        if self._tailer and self._tailer.active:
            self.write_log("Lovel2 JSONL 读取器已经运行")
            return

        config_path = str(setting.get("客户端配置", "")).strip()
        jsonl_path = str(setting.get("JSONL文件", "")).strip()
        if not jsonl_path and config_path:
            try:
                jsonl_path = str(configured_output_path(config_path))
            except (OSError, ValueError) as exc:
                self.write_log(f"读取客户端配置失败：{exc}")
                return
        if not jsonl_path:
            self.write_log("请配置 JSONL文件，或提供含 output_file 的客户端配置")
            return

        if bool(setting.get("自动启动客户端", False)):
            executable = str(setting.get("客户端程序", "")).strip()
            if not executable or not config_path:
                self.write_log("自动启动需要同时配置客户端程序和客户端配置")
                return
            self._runner = ClientRunner(executable, config_path)
            try:
                if not self._runner.validate():
                    self.write_log("官方客户端配置校验失败")
                    return
                self._runner.start()
            except (OSError, TimeoutError) as exc:
                self.write_log(f"启动官方客户端失败：{exc}")
                return

        self._tailer = JsonlTailer(
            Path(jsonl_path),
            self._on_line,
            from_end=bool(setting.get("从文件末尾开始", True)),
        )
        self._tailer.start()
        self.write_log(f"正在读取 Lovel2 JSONL：{Path(jsonl_path).expanduser()}")

    def close(self) -> None:
        if self._tailer:
            self._tailer.stop()
            self._tailer = None
        if self._runner:
            self._runner.stop()
            self._runner = None
        self.write_log("Lovel2 JSONL 读取器已停止")

    def subscribe(self, req: SubscribeRequest) -> None:
        symbol, exchange_name = normalize_symbol(req.symbol, req.symbol)
        exchange = Exchange.SSE if exchange_name == "SSE" else Exchange.SZSE
        if req.exchange in self.exchanges:
            exchange = req.exchange
        with self._lock:
            self._subscriptions.add((symbol, exchange))
        self.write_log(f"已订阅本地过滤：{symbol}.{exchange.value}")

    def send_order(self, req: OrderRequest) -> str:
        self.write_log("Lovel2Gateway 仅提供行情，禁止委托")
        return ""

    def cancel_order(self, req: CancelRequest) -> None:
        self.write_log("Lovel2Gateway 仅提供行情，无法撤单")

    def query_account(self) -> None:
        self.write_log("Lovel2Gateway 不提供账户查询")

    def query_position(self) -> None:
        self.write_log("Lovel2Gateway 不提供持仓查询")

    def _is_subscribed(self, symbol: str, exchange: str) -> bool:
        enum_exchange = Exchange.SSE if exchange == "SSE" else Exchange.SZSE
        with self._lock:
            return (symbol, enum_exchange) in self._subscriptions

    def _on_line(self, line: str) -> None:
        try:
            events = parse_line(line)
        except Lovel2ParseError as exc:
            self._parse_errors += 1
            if self._parse_errors == 1 or self._parse_errors % 100 == 0:
                self.write_log(f"忽略无效 Lovel2 记录（累计 {self._parse_errors}）：{exc}")
            return

        for item in events:
            if not self._is_subscribed(item.symbol, item.exchange):
                continue
            suffix = f".{item.symbol}.{item.exchange}"
            if isinstance(item, MarketSnapshot):
                self.on_tick(market_to_tick(item, self.gateway_name))
                self.on_event(EVENT_LOVEL2_MARKET, item)
                self.on_event(EVENT_LOVEL2_MARKET + suffix, item)
            elif isinstance(item, OrderEvent):
                self.on_event(EVENT_LOVEL2_ORDER, item)
                self.on_event(EVENT_LOVEL2_ORDER + suffix, item)
            elif isinstance(item, TransactionEvent):
                self.on_event(EVENT_LOVEL2_TRANSACTION, item)
                self.on_event(EVENT_LOVEL2_TRANSACTION + suffix, item)
