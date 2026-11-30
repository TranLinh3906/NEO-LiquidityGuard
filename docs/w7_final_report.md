# Báo cáo W7 — LiquidityGuard SSI

**Phiên bản:** Final evidence refresh / 01-12-2026
**Phạm vi:** SSI FastConnect Market Data, read-only; không khởi tạo Trading/FCO và không gửi lệnh.

## 1. Tóm tắt điều hành

LiquidityGuard đo thanh khoản từ sổ lệnh SSI ba mức và mô phỏng khả năng đáp
ứng của một lệnh giả định. Pipeline đã lưu **3.473.516 QuoteMessage LIVE của
230 mã trên 8 ngày**, chuẩn hóa thành canonical SQLite, tạo quality/coverage,
REPLAY và dashboard Streamlit. Bộ REPLAY thu gọn chứa 10.555 snapshot SSI thật
cho 230 mã; không chứa synthetic.

Đơn vị giá VND, khối lượng cổ phiếu và latest full-book semantics đã được SSI
xác nhận. Market phase chỉ được chấp nhận khi ghép từ `market.flag` cùng board
và thời điểm; hệ thống không suy diễn phase để tăng số snapshot mô phỏng.

## 2. Vấn đề người dùng

Best bid/ask không cho biết một khối lượng lớn có thể đi qua bao nhiêu mức và
còn thiếu bao nhiêu. LiquidityGuard trả lời bằng spread, depth, OBI, fill,
coverage, VWAP phần đáp ứng và price impact. Kết quả là mô phỏng read-only trên
L1–L3, không phải dự báo, khuyến nghị hay cam kết khớp lệnh.

## 3. Thiết kế sản phẩm

```text
SSI REST / Quote Streaming
        ↓
raw JSONL bất biến + collector status
        ↓
canonical SQLite + quality flags + market.flag join
        ↓
liquidity mart / REPLAY / W4 simulation
        ↓
Streamlit Dashboard, Market Pulse, Replay, Charts, So sánh mã, Alerts, Settings
```

- REST cung cấp master data, securities metadata, daily summaries và OHLC.
- WebSocket chỉ subscribe quote/market flag; reconnect phải subscribe lại.
- `quote_id` và `raw_event_id` giữ idempotency và lineage.
- Public UI chỉ có `LIVE` và `REPLAY`; fixture synthetic chỉ phục vụ test.
- Read-only guard chặn order/account/OTP/trading trước network I/O.

## 4. Dữ liệu API

### Quote L3 thực

| Chỉ tiêu | Kết quả |
|---|---:|
| Quote LIVE | 3.473.516 |
| Mã quan sát | 230 |
| Phiên có dữ liệu | 8 |
| Full-book hợp lệ | 3.473.516 |
| Quote có phase cùng board/time | 310.648 |
| Quote phase `UNKNOWN` | 3.162.868 |
| Snapshot mô phỏng được | 263.825 |

Ngày có dữ liệu: 16, 18, 19, 20, 23, 25, 26 và 27/11/2026. Toàn bộ
record trong báo cáo này có `provider=SSI`, `source=SSI_FASTCONNECT`,
`source_mode=LIVE`; synthetic count bằng 0.

Mapping chính:

| SSI | Canonical |
|---|---|
| `bids[0..2]` / bid arrays | `bid_price_1..3`, `bid_qty_1..3` |
| `asks[0..2]` / ask arrays | `ask_price_1..3`, `ask_qty_1..3` |
| SSI `market.flag` theo board | `market_phase`, `market_phase_source` |
| Provider time + receive UTC | `quote_time_vn`, `received_at_utc` |

SSI xác nhận mức trống là `["0","0"]`; normalizer giữ quantity 0 và không
biến mức trống thành thanh khoản. Partial/missing không được forward-fill.

### Catalog và lịch sử

- 1.517 cổ phiếu: 410 HOSE, 299 HNX, 808 UPCoM; tất cả có ngành SSI ICB.
- 1.192 mã có daily summaries trong lần thu 11–18/11; 325 mã trả rỗng.
- OHLC compact có 367.885 nến cho 10 mã. OHLC không thay thế lịch sử L3.

## 5. Phương pháp tài chính

- Spread = Ask1 − Bid1; spread bps = spread / mid × 10.000.
- Depth₃ là tổng quantity L1–L3 mỗi phía.
- OBI = (BidDepth₃ − AskDepth₃) / (BidDepth₃ + AskDepth₃).
- BUY quét Ask1→Ask3; SELL quét Bid1→Bid3.
- Coverage = filled / requested; VWAP chỉ chia cho lượng filled.
- Phần thiếu không được gán giá L4 hoặc ngoại suy.

Regression BUY 400 với depth 350 trả filled 350, unfilled 50 và coverage
87,5%. Simulation chỉ mở khi unit, completeness, source, phase và freshness
đều vượt gate.

## 6. Triển khai sản phẩm

```bash
source .venv/bin/activate
python -m pip install -e '.[app,dev]'
streamlit run app.py --server.port 8503
```

Dashboard dùng cùng state cho mã, LIVE/REPLAY, ngày/snapshot, BUY/SELL và
quantity. LIVE offline/stale không được thay bằng snapshot cũ. REPLAY chỉ đọc
quote SSI thật đã lưu. Compact replay được dùng trên Streamlit Cloud khi kho
14 GB không được triển khai.

## 7. Kiểm thử và kiểm chứng

```bash
python -m pytest -q
# 79 passed in 3.66s
```

W6 bao phủ credentials, 401/403/429, token metadata, reconnect/resubscribe,
missing levels, wrong unit, sai lineage, stale LIVE, partial fill, no L4,
idempotent restart, multi-session replay, market flag join và UI state.

Coverage mới có **1.147 cửa sổ mã–phiên**, trong đó 304 cửa sổ đạt
`FULL_SESSION` trên 2 ngày. Báo cáo phát hiện 32.606 gap/downtime và không coi
quote ngắn ở đầu/cuối phiên là một phiên đầy đủ.

## 8. Hạn chế

- Chỉ 310.648/3.473.516 quote (8,94%) có same-board market flag; 91,06% còn
  lại chỉ dùng quan sát. Đây là giới hạn bằng chứng nguồn, không được backfill.
- 8 ngày có quote nhưng chỉ 2 ngày có ít nhất một cửa sổ `FULL_SESSION`; không
  tuyên bố mọi mã được thu liên tục đủ tám phiên.
- Quote L3 mới bao phủ 230/1.517 cổ phiếu trong catalog.
- Phiên 27/11 nhận quote của 99 mã, không phải toàn bộ 230 mã đăng ký.
- Mô hình không biết queue priority, hidden liquidity, L4+, phí/thuế hoặc book
  thay đổi trong khi thực hiện.
- API permission, IP allow-list, độ trễ và rate limit vẫn phụ thuộc SSI.

## 9. Hướng phát triển

1. Tăng tỷ lệ thu `market.flag` bằng giám sát subscription/reconnect theo board.
2. Thu thêm full-session windows cho nhiều mã và đo callback/queue lag.
3. Mở rộng OHLC 1m/daily ngoài 10 mã hiện tại khi quota cho phép.
4. Chỉ mở rộng quote toàn thị trường sau benchmark và xác nhận quyền SSI.
5. Có thể thêm provider thứ hai qua adapter riêng; không trộn lineage.

## 10. Kết luận

MVP đã hoàn thành đường đi kiểm chứng được từ SSI LIVE đến raw, canonical,
Data Trust, W4, REPLAY và dashboard. Nghiệm thu tối thiểu 5 ngày đã đạt với 8
ngày thực tế; toàn bộ test đạt 79/79. Kết quả vẫn trung thực với giới hạn phase
và coverage: chỉ snapshot đủ bằng chứng mới được mô phỏng, phần còn lại được
hiển thị như quan sát hoặc bị khóa.

### Tài liệu và bằng chứng

- [W2 SSI delivery](w2_ssi_delivery.md)
- [W3 data engineering](w3_ssi_delivery.md)
- [W5 dashboard](w5_dashboard.md)
- [W6 QA delivery](w6_qa_delivery.md)
- [SSI runbook](ssi_api_runbook.md)
- `outputs/qa/data_quality.json`
- `outputs/qa/coverage_report.csv`
- `outputs/qa/live_replay_report.json`
- `outputs/qa/w2_w4_acceptance_status.json`
