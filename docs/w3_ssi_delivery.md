# W3 — SSI Data Engineering & Replay

**Trạng thái cập nhật 01/12/2026:** đã thu và canonicalize **3.473.516**
`LIVE` QuoteMessage SSI của **230 mã trên 8 ngày quan sát**: 16, 18, 19, 20,
23, 25, 26 và 27/11/2026. Đơn vị giá/khối lượng và latest full-book semantics
được SSI support xác nhận; toàn bộ kho dùng hệ số `1/1` mà không thay đổi raw
lineage. Có **310.648 quote (8,94%)** ghép được `market.flag` cùng board và
thời điểm; **263.825 snapshot** thuộc phase cho phép và vượt W4 gate.
**3.162.868 quote (91,06%)** thiếu phase tiếp tục giữ `UNKNOWN`, chỉ dùng cho
quan sát và tuyệt đối không được hồi điền theo đồng hồ.

## Đầu việc và sản phẩm

| Mã | Sản phẩm đã làm | Bằng chứng | Trạng thái |
|---|---|---|---|
| W3.02 | Từ điển canonical gồm lineage, time, 12 trường L3, unit, completeness và quality | `docs/data_dictionary.csv` | DONE |
| W3.03 | Mapping `bid_prices/bid_volumes/ask_prices/ask_volumes[0..2]` vào ba mức; hỗ trợ hệ số có bằng chứng và giữ giá trị raw | `src/data/normalize_quotes.py`, `data/processed/quotes.sqlite` | DONE_LIVE / UNIT_VERIFIED |
| W3.04 | Phân loại full/partial; không silent fill; kiểm tra order/crossed/unit/phase và nguồn phase | normalizer + validator + `market_flags.py` | UNIT_AND_BOOK_VERIFIED / PHASE_PER_SNAPSHOT |
| W3.05 | Retry dedup theo immutable event ID; phát hiện ID collision; không xóa update cùng giây | `src/data/deduplicate.py`, tests | DONE |
| W3.06 | SQLite insert idempotent, append-only raw, partial `PRESERVE_NO_MERGE`, mart riêng | `quote_store.py`, `mart.py`, `storage_design.md` | DONE |
| W3.07 | Coverage theo ngày/symbol/mode, cửa sổ phiên kỳ vọng, missing edge và downtime | `coverage_report.py`, `outputs/qa/coverage_report.csv` | DONE_LIVE; 8/5 ngày, 1.147 cửa sổ mã–phiên, 304 `FULL_SESSION` trên 2 ngày |
| W3.08 | Replay theo symbol/time và báo cáo replay nhiều ngày LIVE; giữ nhãn gốc | `replay.py`, `outputs/qa/live_replay_report.json` | DONE_LIVE_MULTI_SESSION; 8 ngày, 230 mã quan sát |
| W3.09 | Báo cáo missing, stale, gap, downtime phiên, provenance, repeated hash và quality flags | `quality_report.py`, `outputs/qa/data_quality.json` | DONE_LIVE; 32.606 downtime gap, phase known/unknown định lượng riêng |
| W3.10 | Fixture/sample luôn mang `SYNTHETIC_TEST`; replay không che nhãn gốc | sample + label-integrity tests | DONE |

## Quy tắc kỹ thuật bắt buộc

1. Raw JSONL là nguồn sự thật và không overwrite.
2. Canonical chỉ nhận SSI WebSocket quote. REST master data/OHLC được bỏ qua ở bước tạo sổ lệnh.
3. Array đủ ba phần tử mỗi phía được phân loại `FULL_BOOK`; thiếu bất kỳ phần nào là `PARTIAL_BOOK`.
4. Partial record được lưu nguyên trạng, không ghép level cũ. Chỉ được xây cơ chế merge khi SSI cung cấp semantics delta/sequence đủ kiểm chứng.
5. Cùng `raw_event_id` + hash là retry; cùng ID khác hash là lỗi; ID khác thì giữ dù cùng timestamp/hash.
6. `quote_id` và mart primary key giúp chạy lại không mất hoặc nhân đôi lịch sử.
7. Replay là view: storage giữ `LIVE`/`SYNTHETIC_TEST`, kết quả replay thêm `original_source_mode` rồi mới gắn `REPLAY`.
8. Coverage luôn ghi `OBSERVED_ONLY`; không suy diễn đủ phiên từ một vài bản tin.

## Lệnh chạy khi có raw SSI thật

```bash
PYTHONPATH=src python -m data.pipeline data/raw/ws/YYYY-MM-DD.jsonl \
  --price-unit VND_PER_SHARE --quantity-unit SHARES --allowed-phase LO \
  --stale-after-seconds 5
PYTHONPATH=src python -m data.mart
PYTHONPATH=src python -m data.quality_report
PYTHONPATH=src python -m data.coverage_report
PYTHONPATH=src python -m data.replay
```

Unit được truyền theo bằng chứng `SSI_CUSTOMER_SUPPORT_EMAIL_QUOTE_UNITS_FULL_BOOK_2026-11-19`: giá VND, khối lượng cổ phiếu, multiplier `1/1`. Phase vẫn chỉ được truyền khi ghép cùng-board `market.flag`; phase thiếu tiếp tục khóa mô phỏng.

## Nghiệm thu LIVE và giới hạn còn lại

- Raw `mode=LIVE`: **đạt**, 3.473.516 canonical quotes, 230 mã, 8 ngày.
- Canonical L3 có lineage tới raw event và replay giữ `original_source_mode=LIVE`: **đạt**.
- Quality/coverage không lẫn synthetic: **đạt**, `synthetic_count=0`.
- Mục tiêu tối thiểu 5 ngày: **đạt 8 ngày**.
- Coverage/downtime: **đã báo cáo đầy đủ trên dữ liệu quan sát**; 304/1.147
  cửa sổ đạt `FULL_SESSION`, thuộc 2 ngày. Điều này không được diễn giải thành
  8 ngày thu liên tục cho mọi mã.
- Phase vẫn là giới hạn nguồn: chỉ 8,94% quote có cùng-board `market.flag`.
  Đây là bằng chứng định lượng, không phải lỗi cần “sửa” bằng suy diễn.

OHLC lịch sử không thể thay thế điều kiện này: OHLC không chứa đồng thời ba mức giá/khối lượng bid và ask, nên không tái dựng được spread, depth hay OBI theo thời gian.
