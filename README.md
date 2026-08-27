# vnpy_lovel2

`vnpy_lovel2` 是一个面向 [vn.py](https://github.com/vnpy/vnpy) 的**只读** A 股 Level-2 行情适配器。它读取 Lovel2 官方客户客户端写出的 `L2_CUSTOMER_RECORD_V2` JSONL，将行情快照转换为 vn.py `TickData`，并通过独立事件保留 10 档盘口、逐笔委托和逐笔成交。

> 这是独立的非官方集成，不隶属于 vn.py。仓库不包含行情、服务器地址、客户账号、证书、口令或供应商私有登录协议。Lovel2 服务的产品范围与使用权以客户单独签署的协议为准。

## 为什么采用本地 JSONL

凭据和网络连接由单独提供的官方 `l2-client` 管理，本插件只消费其本地输出：

```text
Lovel2 service -> official l2-client -> local JSONL -> vnpy_lovel2 -> vn.py
```

这样可以把交易研究代码与数据凭据隔离，也避免重复连接上游行情服务。

## 功能

- 上交所、深交所证券代码标准化；适用于协议覆盖的个股、ETF 和可转债。
- `market` 快照转换为标准 vn.py `TickData`（标准对象保留前 5 档）。
- 通过 `EVENT_LOVEL2_MARKET` 提供完整 10 档快照。
- 通过 `EVENT_LOVEL2_ORDER`、`EVENT_LOVEL2_TRANSACTION` 提供逐笔事件。
- 可读取正在追加的 JSONL，并处理文件截断或轮换。
- 可选调用官方客户端的 `validate` / `subscribe`；默认只读取已有文件。
- `Datafeed` 可流式查询本地 JSONL 中的历史 Tick，不会一次加载整个文件。
- 严格只读：不实现委托、撤单、账户或持仓功能。

## 安装

要求 Python 3.10+ 与 vn.py 4.0+：

```bash
pip install -e .
```

开发测试：

```bash
pip install -e ".[dev]"
pytest
```

## Gateway 使用

在 vn.py 中添加网关：

```python
from vnpy.event import EventEngine
from vnpy.trader.engine import MainEngine
from vnpy_lovel2 import Lovel2Gateway

event_engine = EventEngine()
main_engine = MainEngine(event_engine)
main_engine.add_gateway(Lovel2Gateway)
```

连接设置支持两种模式：

1. 只读已有输出：填写 `JSONL文件`。
2. 由插件启动客户客户端：填写 `客户端配置`、`客户端程序`，并开启 `自动启动客户端`。配置文件和密钥必须保留在本机且不得提交 Git。

连接后使用 vn.py 标准 `SubscribeRequest` 订阅。订阅只负责本插件内的证券过滤，不会自动改写官方客户端的 `symbols.txt`。

完整事件：

```python
from vnpy_lovel2 import (
    EVENT_LOVEL2_MARKET,
    EVENT_LOVEL2_ORDER,
    EVENT_LOVEL2_TRANSACTION,
)

event_engine.register(EVENT_LOVEL2_MARKET, on_market_depth)
event_engine.register(EVENT_LOVEL2_ORDER, on_order_event)
event_engine.register(EVENT_LOVEL2_TRANSACTION, on_transaction)
```

## Datafeed 使用

在 vn.py 的 `vt_setting.json` 中配置：

```json
{
  "datafeed.name": "lovel2",
  "datafeed.lovel2.path": "D:/market-data/realtime_20260828.jsonl"
}
```

也可以设置环境变量 `LOVEL2_JSONL_PATH`。当前 Datafeed 只返回 `market` 快照对应的 Tick；K 线聚合规则由应用层明确指定。

## 数据单位

- 价格字段按供应商 V2 格式除以 `10000`，原始字段仍保存在 `raw_fields`。
- 数量保持原始整数。
- 不同市场和证券类型的成交额单位可能不同，因此 `trade_amount_raw` / `amount_raw` **故意不做统一换算**，也不会写入 vn.py `turnover`。在正式单位表确认前，不应将其直接用于资金统计。

详细格式见 [docs/record-format.md](docs/record-format.md)。仓库中的 [synthetic_l2.jsonl](examples/synthetic_l2.jsonl) 完全是合成测试数据，不代表真实证券行情。

## 获取数据服务

插件本身不附带实时数据。需要合法的数据服务、官方客户端和客户配置时，请查看 [Lovel2](https://www.lovel2.site/)；下单前请确认覆盖范围、用途、并发、留存和再分发条款。

## 安全

请阅读 [SECURITY.md](SECURITY.md)。尤其不要提交 `client.json`、证书、口令文件、真实 JSONL 或带鉴权参数的日志。

## License

代码采用 [MIT License](LICENSE)。第三方名称和数据权利声明见 [NOTICE](NOTICE)。

