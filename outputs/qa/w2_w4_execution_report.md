# W2–W4 Execution Report

**Refresh:** 01/12/2026 · Asia/Ho_Chi_Minh
**Safety:** SSI FastConnect Market Data read-only; không có order/amend/cancel.

## Kết quả tự động

- `79 passed in 3.66s`.
- 3.473.516 canonical SSI LIVE quotes, 230 mã, 8 ngày.
- Giá VND/CP, quantity CP và latest full-book được SSI support xác nhận.
- 310.648 quote có same-board market phase; 263.825 snapshot vượt W4 gate.
- 3.162.868 quote thiếu phase giữ `UNKNOWN`, không backfill.
- 1.147 cửa sổ mã–phiên; 304 `FULL_SESSION`; 32.606 downtime gaps.
- REPLAY thực trên 8 ngày; compact bundle 230 mã không chứa synthetic.

## W2 — SSI REST, WebSocket và collector

| Nhóm | Trạng thái | Bằng chứng |
|---|---|---|
| Config/auth/token | PASS | Production REST/WSS, refresh metadata, secret redaction |
| REST reference/catalog | PASS_LIVE | 1.517 stocks; 1.192 có daily summary |
| Quote Streaming | PASS_LIVE | 3.473.516 persisted/read-back QuoteMessage |
| Unit/full-book | PASS_VERIFIED | SSI support evidence, multiplier 1/1 |
| Market flag | PARTIAL_LIVE | 310.648 known; 3.162.868 unknown |
| Reconnect/heartbeat/resubscribe | PASS | Code + regression tests |
| Read-only guard | PASS | Trading/FCO/account/order bị chặn |

## W3 — Pipeline, coverage và replay

| Nhóm | Trạng thái | Bằng chứng |
|---|---|---|
| Raw → canonical lineage | PASS_LIVE | raw_event_id/quote_id, idempotent insert |
| Missing/partial/dedup | PASS | Không forward-fill, không ép null thành 0 |
| Coverage/downtime | PASS_REPORTED | 1.147 rows, 32.606 gaps, 304 full windows |
| Mục tiêu ≥5 phiên | PASS | 8 ngày quan sát |
| Multi-session REPLAY | PASS | 8 ngày, original_source_mode=LIVE |
| Label integrity | PASS | synthetic_count=0 trong LIVE QA |

## W4 — Financial analytics

| Nhóm | Trạng thái | Bằng chứng |
|---|---|---|
| Spread/depth/OBI | PASS | Decimal examples và invariants |
| BUY/SELL L1–L3 | PASS | Không tạo L4, partial/no-fill an toàn |
| Coverage/VWAP/impact | PASS | BUY 400/depth 350 = 87,5% |
| LIVE eligibility | PASS_PARTIAL_SOURCE | 263.825 snapshot được phép; phần thiếu phase bị khóa |
| Explanation/limits | PASS | Không dự báo hoặc khuyến nghị đầu tư |

## Gate kết luận

W2/W3/W4 đã có bằng chứng LIVE và test đầy đủ. `market_phase` vẫn mang trạng
thái `PARTIAL_LIVE` do nguồn SSI không phát/không ghép được flag cho 91,06%
quote. Đây là giới hạn được định lượng và kiểm soát bằng gate; không được sửa
bằng phase suy diễn. Tám ngày có quote không đồng nghĩa mọi mã có full-session:
chỉ 304 cửa sổ trên 2 ngày đạt tiêu chuẩn đó.
