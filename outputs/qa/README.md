# QA output status — 01/12/2026

Các báo cáo được tạo lại từ `data/processed/quotes.sqlite`, không dùng OHLC
hoặc synthetic để tăng coverage L3.

- `data_quality.json`: 3.473.516 SSI LIVE quotes, 230 mã, 8 ngày; 3.473.516
  full-book hợp lệ; 263.825 snapshot mô phỏng được.
- `coverage_report.csv`: 1.147 cửa sổ mã–phiên; 304 `FULL_SESSION` trên 2
  ngày; 32.606 gap/downtime; 1.093 rows có downtime.
- `live_replay_report.json`: 8 phiên từ 16–27/11/2026, giữ
  `original_source_mode=LIVE`; không backfill mã không phát quote.
- `w2_w4_acceptance_status.json`: unit giá/khối lượng FIXED; mục tiêu 5 phiên
  FIXED; replay nhiều phiên FIXED; market phase `PARTIAL_LIVE`.

Market phase được xác minh cho 310.648 quote (8,94%). 3.162.868 quote
(91,06%) giữ `UNKNOWN`; không được mô phỏng và không được suy diễn bằng đồng
hồ. 46.823 quote có phase ngoài allow-list cũng bị khóa.

Lệnh tái tạo:

```bash
sh scripts/refresh_qa_reports.sh
```

Regression suite tại thời điểm phát hành: `79 passed in 3.66s`.
