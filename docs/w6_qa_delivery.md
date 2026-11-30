# W6 — QA / Kiểm thử SSI và tài chính

## Nguyên tắc nghiệm thu

- Không xóa test tài chính W4; các fixture vẫn mang `SYNTHETIC_TEST` và chỉ
  được báo `PASS_SYNTHETIC`.
- Kiểm thử SSI integration chỉ được báo PASS khi có raw evidence thật. Test
  SDK hiện dùng fake client/stream để kiểm tra logic an toàn, không phải bằng
  chứng quyền truy cập production.
- Không test nào khởi tạo Trading client hoặc gửi lệnh.

## Ma trận W6

| Trường hợp | Bằng chứng | Kết quả |
|---|---|---|
| Thiếu API key/secret/client ID | `test_missing_credentials_are_blocked_before_network` | PASS_SYNTHETIC |
| HTTP 401/403/429 | `_error_info` chỉ ghi type/status, không lộ message | PASS_SYNTHETIC |
| Token metadata/refresh | `test_token_metadata_and_refresh_never_return_secret_values` | PASS_SYNTHETIC |
| WebSocket mất kết nối/reconnect | fake stream phát `reconnected`; callback ghi status | PASS_SYNTHETIC |
| Subscribe lại quote/market flag | reconnect callback gọi lại cả hai subscription | PASS_SYNTHETIC |
| Quote thiếu level | partial snapshot, null level, không forward-fill | PASS_SYNTHETIC |
| Sai đơn vị | `UNVERIFIED` khóa eligibility và mô phỏng | PASS_SYNTHETIC |
| SSI bị ghi nhầm NEO | provider/source sai tạo quality flags và invalid book | PASS_SYNTHETIC |
| Timestamp cũ nhưng LIVE | `STALE` flag và eligibility bị từ chối | PASS_SYNTHETIC |
| Không đủ khối lượng | filled/unfilled/coverage, không tạo level 4 | PASS_SYNTHETIC |
| Restart collector/replay | reopen SQLite rồi process lại không nhân đôi quote | PASS_SYNTHETIC |

Các test mang `PASS_SYNTHETIC` xác minh logic và trường hợp biên; chúng không
được dùng thay bằng chứng SSI production. Bằng chứng integration thật nằm ở
raw/canonical lineage và các báo cáo tám phiên dưới đây.

## Bằng chứng SSI LIVE ngày 01/12/2026

| Chỉ tiêu | Kết quả |
|---|---:|
| Quote canonical LIVE | 3.473.516 |
| Mã đã quan sát | 230 |
| Ngày giao dịch có quote | 8 |
| Snapshot full-book hợp lệ | 3.473.516 |
| Quote có phase cùng board/time | 310.648 (8,94%) |
| Quote thiếu phase | 3.162.868 (91,06%) |
| Snapshot vượt đầy đủ W4 gate | 263.825 (7,60%) |
| Cửa sổ mã–phiên | 1.147 |
| Cửa sổ `FULL_SESSION` | 304 trên 2 ngày |
| Gap/downtime được phát hiện | 32.606 |
| Synthetic trong báo cáo LIVE | 0 |

Thiếu `market_phase` không được tự sửa bằng giờ hệ thống. Chỉ SSI
`market.flag` cùng board tại hoặc trước quote mới được phép mở gate; 46.823
quote có phase nhưng nằm ngoài allow-list cũng tiếp tục bị khóa.

## Chạy kiểm thử

```bash
PYTHONPATH=src .venv/bin/pytest -q
```

Kết quả hiện tại: **`79 passed in 3.66s`**. Test giao diện được cô lập khỏi
kho production 14 GB bằng `LIQUIDITYGUARD_QUOTE_DATABASE` và dùng compact
REPLAY SSI thật, nên kết quả không còn phụ thuộc kích thước database cục bộ.
Pipeline QA xử lý streaming/SQL và đã chạy lại thành công trên toàn bộ tám
ngày. Fixture vẫn mang `PASS_SYNTHETIC`; public LIVE/REPLAY không lấy dữ liệu
từ fixture.
