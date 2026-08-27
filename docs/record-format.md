# Lovel2 customer JSONL V2

Each line is a JSON object with schema `L2_CUSTOMER_RECORD_V2`. Delivery
metadata remains outside `payload_base64`; the base64 value decodes to an ASCII
comma-separated provider record.

The parser accepts three channels:

| Channel | Fields | Typed output |
| --- | ---: | --- |
| `market` | 66 | `MarketSnapshot` |
| `order` | 13 | `OrderEvent` |
| `tran` | 14 | `TransactionEvent` |

One payload may contain multiple records separated by `#`. When a subsequent
record omits the packet number, the parser inherits the first record's packet
number.

## Market field groups

| Index | Meaning |
| ---: | --- |
| 0–5 | packet, market code, symbol, date, time, status |
| 6–10 | previous close, open, high, low, last |
| 11–20 | ask prices 1–10 |
| 21–30 | ask volumes 1–10 |
| 31–40 | bid prices 1–10 |
| 41–50 | bid volumes 1–10 |
| 51–65 | trade and order aggregates, limits, cancellations |

## Order fields

Packet, market code, symbol, date, time, order number, price, volume, order
type, side, original order number, sequence number, channel number.

Order type and side semantics differ between SSE and SZSE. The adapter
therefore exposes the source codes without guessing or reconstructing a single
cross-market order book.

## Transaction fields

Packet, market code, symbol, date, time, trade number, price, volume, raw
amount, side, trade type, original number, ask-order sequence, bid-order
sequence.

## Units and precision

Price integers are normalized by dividing by 10,000 for vn.py compatibility,
while `raw_fields` retains the lossless source text. Quantities remain integer.
Amount fields stay explicitly suffixed with `_raw` because their scale can vary
by market and instrument class.

