# Báo cáo kiểm tra khả năng tái lập LiquidityGuard

**Ngày kiểm tra:** 02/12/2026 (Asia/Ho_Chi_Minh)

**Repository:** `https://github.com/TranLinh3906/NEO-LiquidityGuard.git`

**Nhánh kiểm tra:** `main`

**Commit nền trước đợt hoàn thiện:** `7fb68eee05fab6190f37e2e88f9a198d7f042b07`

**Nguyên tắc:** không tạo thêm dữ liệu SSI, không dùng khóa SSI, không sửa công thức W4 và không nới Data Trust gate.

## 1. Kết luận nghiệm thu

| Hạng mục | Kết quả kỳ vọng | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| Mã nguồn và cấu hình | Có entrypoint, mô-đun, dependency, README và cấu hình mẫu | Có `app.py`, 44 mô-đun Python trong `src`, `pyproject.toml`, `.env.example`, `.streamlit/config.toml`, README và runbook | **ĐẠT** |
| Cài đặt sạch | Cài được từ metadata dự án, không dùng đường dẫn máy cá nhân | Tạo venv Python 3.13.3 mới, cài `-e '.[app,dev]'` thành công; các shell script không còn `/Users/...` | **ĐẠT** |
| REPLAY không có SSI key | Mở được bundle, Data Trust hợp lệ và mô phỏng được | Bản sao kiểm thử không có `.env`; bốn biến credential để rỗng; FPT/BID REPLAY vẫn tải và mô phỏng được | **ĐẠT** |
| Dữ liệu FPT và BID | Có snapshot thật, có lineage, đủ L1–L3 cho các tình huống báo cáo | Mỗi mã có 72/72 snapshot đạt gate trên 6 ngày sản phẩm; provider/source và nguồn LIVE gốc được giữ | **ĐẠT** |
| Tương tác ứng dụng | Đổi mã, ngày, BUY/SELL, số lượng và LIVE/REPLAY không lỗi hoặc trộn state | AppTest đổi `FPT → BID`, ngày `27 → 20/11`, `BUY → SELL`, `400 → 5.000`; kết quả giữ đúng snapshot. Sang LIVE thì nút kiểm tra bị khóa; quay lại REPLAY xóa kết quả cũ | **ĐẠT** |
| Công thức tài chính | Kết quả ứng dụng bằng phép tính tay độc lập | BUY/SELL, L1, quét L2 và vượt L3 của FPT/BID khớp tuyệt đối về filled, unfilled, coverage, VWAP và impact | **ĐẠT** |
| Toàn bộ test tự động | Không có test thất bại | `90 passed in 3.71s` trong bản sao sạch; `90 passed in 4.30s` trong workspace | **ĐẠT** |
| Khởi động thật | Streamlit lắng nghe và trả health/HTML | Server sạch khởi động cổng 8513; `/_stcore/health` trả `ok`, trang gốc trả HTTP 200 | **ĐẠT** |

Kết luận: bản bàn giao hiện có thể tái lập phần sản phẩm **REPLAY + phân tích tài chính + giao diện Streamlit** mà không cần tài khoản SSI. LIVE vẫn cần quyền SSI hợp lệ và dữ liệu mới đúng phiên; khi thiếu các điều kiện đó ứng dụng khóa mô phỏng theo thiết kế.

## 2. Môi trường kiểm thử

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | macOS Darwin 27.2.0, ARM64 |
| Python | 3.13.3 |
| Venv sạch | `/tmp/liquidityguard-repro.lObVMD/venv` |
| Bản sao sạch | `/tmp/liquidityguard-repro.lObVMD/project` |
| `.env` trong bản sao | Không tồn tại |
| SSI credential trong tiến trình | `SSI_CLIENT_ID`, `SSI_API_KEY`, `SSI_API_SECRET`, `SSI_PRIVATE_KEY` để rỗng |
| liquidityguard | 0.1.0 |
| Streamlit | 1.68.0 |
| Plotly | 6.9.0 |
| SSI SDK | 3.3.2 |
| pytest | 8.4.2 |

Bản sao sạch loại trừ `.git`, `.venv`, `.env`, RAW cục bộ, SQLite processed/mart/runtime và ảnh kiểm thử UI. Vì vậy kết quả không dựa vào cấu hình hay kho dữ liệu riêng trên máy phát triển.

## 3. Kiểm kê mã nguồn bàn giao

Repository có 194 tệp được Git theo dõi, gồm:

- Entrypoint Cloud/local: `app.py`.
- Giao diện và state: `src/app`.
- SSI FastConnect read-only: `src/ssi_api`.
- Pipeline, chuẩn hóa, lưu trữ, replay và QA: `src/data`.
- Công thức spread/depth/OBI/sweep/VWAP/coverage: `src/finance`.
- Phân tích lịch sử: `src/analytics`.
- 19 tệp test tự động và 28 mục tài liệu cấp cao trong `docs`.
- Dependency chuẩn tại `pyproject.toml`, kèm build backend setuptools.
- Cấu hình mẫu không chứa bí mật tại `.env.example`.
- Dữ liệu bàn giao: compact replay, manifest, catalog SSI, market catalog và OHLC bundle trong `data_sample`.

Quét chuỗi nhạy cảm không tìm thấy SSI credential thật trong phần mã/tài liệu bàn giao. Các kết quả tìm thấy chỉ là placeholder trong `.env.example`, ví dụ minh họa trong runbook và credential giả trong unit test.

### Các lỗi tái lập đã sửa trong đợt kiểm tra

1. Thêm `[build-system]` vào `pyproject.toml` để pip có thể build editable package nhất quán.
2. README cài đủ extra `app,dev` ngay từ lần đầu và nói rõ REPLAY không cần `.env`.
3. Sáu script shell tự tìm repository/virtualenv; không còn đường dẫn tuyệt đối của máy tác giả.
4. Test universe chuyển sang catalog SSI metadata đã commit. Test cũ phụ thuộc 222 MB RAW bị ignore nên bản clone sạch từng thất bại `1 failed, 89 passed`; sau sửa đạt `90 passed`.
5. Thêm test hồi quy riêng cho inventory, FPT/BID không credential, tính tay độc lập và state LIVE/REPLAY.

## 4. Quy trình cài đặt và khởi chạy đã thực hiện

```bash
python3 -m venv /tmp/liquidityguard-repro.lObVMD/venv
/tmp/liquidityguard-repro.lObVMD/venv/bin/python -m pip install -U pip
/tmp/liquidityguard-repro.lObVMD/venv/bin/python -m pip install -e '/tmp/liquidityguard-repro.lObVMD/project[app,dev]'
```

Kết quả: build editable wheel và cài toàn bộ dependency thành công. Việc tải dependency cần kết nối PyPI; lần chạy trong sandbox không có DNS thất bại trước khi được cấp quyền mạng, không phải lỗi của project.

Khởi động và health check:

```bash
python -m streamlit run app.py --server.headless true --server.port 8513
curl -fsS http://127.0.0.1:8513/_stcore/health
curl -fsS -I http://127.0.0.1:8513/
```

Kết quả thực tế: Uvicorn/Streamlit khởi động; health trả `ok`; trang chính trả `HTTP/1.1 200 OK`.

## 5. Bằng chứng REPLAY SSI bàn giao

Tệp `data_sample/ssi_compact_replay.sqlite` có kích thước 44.818.432 byte. Manifest ghi nhận:

| Chỉ số | Giá trị |
|---|---:|
| Phạm vi mã yêu cầu/quan sát | 230 / 230 |
| Tổng snapshot | 10.555 |
| Snapshot đạt gate mô phỏng | 10.423 |
| Snapshot chỉ quan sát | 132 |
| Ngày có trong audit bundle | 8 |
| Ngày được mở trong sản phẩm | 6 |
| Chính sách | Chỉ lấy quote LIVE SSI đã lưu; không synthetic; không backfill market phase |

Hai ngày 16 và 18/11 chỉ có tổng cộng 2 snapshot/ngày, được giữ trong manifest cho audit nhưng bị loại khỏi danh sách ngày REPLAY sản phẩm. Sáu ngày sản phẩm là 19, 20, 23, 25, 26 và 27/11/2026.

| Mã | Snapshot hiển thị | Snapshot đạt gate | Ngày | Lineage/raw event | Nguồn |
|---|---:|---:|---:|---|---|
| FPT | 72 | 72 | 6 | Có trên toàn bộ rows | SSI FastConnect, gốc LIVE, hiển thị REPLAY |
| BID | 72 | 72 | 6 | Có trên toàn bộ rows | SSI FastConnect, gốc LIVE, hiển thị REPLAY |

Mỗi row còn giữ `provider=SSI`, `source=SSI_FASTCONNECT`, `original_source_mode=LIVE`, đơn vị VND/cổ phiếu, số lượng cổ phiếu, bằng chứng full-book và market flag. Không có khóa API, token, tài khoản hay dữ liệu lệnh của khách hàng trong bundle.

## 6. Kiểm tra thao tác giao diện

Kiểm tra bằng `streamlit.testing.v1.AppTest` trên bản sao sạch:

| Bước | Kỳ vọng | Thực tế | Trạng thái |
|---|---|---|---|
| Mở app | Mặc định REPLAY và có snapshot FPT | `FPT / REPLAY / 27-11 / BUY / 400` | ĐẠT |
| Chọn mã BID | State và snapshot đổi đúng mã | `selected_symbol=BID` | ĐẠT |
| Chọn ngày 20/11 | Chỉ dùng snapshot ngày được chọn | `selected_date=2026-11-20` | ĐẠT |
| Chọn SELL | Mô phỏng quét Bid | `trade_side=SELL` | ĐẠT |
| Đổi 5.000 CP | Kết quả dùng đúng quantity | `requested_qty=5000` | ĐẠT |
| Nhấn Kiểm tra | Freeze cùng symbol/side/quantity/snapshot | Record `BID/SELL/5000`, snapshot `e076850d-3d55-55e0-98fd-a095a3177b18` | ĐẠT |
| Chuyển LIVE khi không kết nối | Không giả dữ liệu và khóa mô phỏng | Nút `run_simulation` disabled, record cũ bị xóa | ĐẠT |
| Quay lại REPLAY | Nạp nguồn REPLAY, không mang kết quả LIVE/old state | Mode REPLAY, giữ BID/SELL/5000, không còn simulation record cũ | ĐẠT |

Test tích hợp còn duyệt đủ bảy trang, kiểm tra state dùng chung, chọn watchlist và xác nhận UI phổ thông không có `SYNTHETIC_TEST`.

## 7. Đối chiếu tài chính độc lập

Phép tính kỳ vọng được viết riêng trong test: lần lượt lấy tối đa khối lượng còn lại tại L1, L2, L3; cộng `giá × khối lượng`; chia cho lượng thực sự đáp ứng để tính VWAP; coverage bằng `filled/requested`; impact BUY là `(VWAP-best ask)/best ask`, SELL là `(best bid-VWAP)/best bid`. Oracle không gọi lại `simulate_sweep`.

Snapshot kiểm tra mới nhất:

- FPT: `d037d721-d42f-50e3-8d85-9b5c5ac00ffe`, 27/11/2026 13:02:46.
- BID: `01818ff7-5c5f-5559-9e2c-20060c3c9fa7`, 27/11/2026 13:02:43.

| Mã | Chiều | Tình huống | Yêu cầu CP | Đáp ứng | Thiếu | Coverage | VWAP | Impact bps | Mức | App = tính tay |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| FPT | BUY | Quét sang L2 | 84.450 | 84.450 | 0 | 100% | 45.224,0675 | 5,3247 | 2 | Có |
| FPT | BUY | Vượt L3 | 248.550 | 248.500 | 50 | 99,9799% | 45.266,0161 | 14,6053 | 3 | Có |
| FPT | SELL | Quét sang L2 | 42.750 | 42.750 | 0 | 100% | 45.145,0292 | 1,1009 | 2 | Có |
| FPT | SELL | Vượt L3 | 62.250 | 62.200 | 50 | 99,9197% | 45.118,7299 | 6,9258 | 3 | Có |
| BID | BUY | Quét sang L2 | 30.600 | 30.600 | 0 | 100% | 29.222,8758 | 7,8342 | 2 | Có |
| BID | BUY | Vượt L3 | 82.050 | 82.000 | 50 | 99,9391% | 29.262,6829 | 21,4668 | 3 | Có |
| BID | SELL | Quét sang L2 | 75.750 | 75.750 | 0 | 100% | 29.117,0957 | 11,2879 | 2 | Có |
| BID | SELL | Vượt L3 | 156.150 | 156.100 | 50 | 99,9680% | 29.098,5266 | 17,6581 | 3 | Có |

Ngoài ra, các trường hợp 400 và 5.000 CP của cả FPT/BID ở snapshot trên đều nằm hoàn toàn tại L1, có coverage 100%, VWAP bằng giá tốt nhất và impact 0 bps. Hệ thống không định giá 50 CP vượt L3 trong các dòng “Vượt L3”.

## 8. Kết quả kiểm thử tự động

### Workspace phát triển

```text
90 passed in 4.30s
```

### Venv và bản sao sạch không `.env`

```text
90 passed in 3.71s
```

Các nhóm test bao phủ authentication/config/read-only guard, REST/streaming collector, reconnect, raw writer, normalize, dedup, market flag, mart/replay/coverage/quality, OHLC, công thức tài chính, UI state, Data Trust và reproducibility acceptance.

## 9. Hạn chế còn tồn tại

1. Compact bundle là mẫu có kiểm soát, tối đa 12 snapshot/mã/ngày; nó đủ để chấm REPLAY và công thức nhưng không thay thế kho RAW toàn phiên hoặc phân tích downtime theo từng tick.
2. Chỉ 6 ngày đủ chất lượng được mở trong UI. Hai phiên chẩn đoán 16/18 vẫn nằm trong manifest để bảo toàn audit trail, không được trình bày như phiên đầy đủ.
3. LIVE không thể nghiệm thu trong môi trường không có quyền SSI và ngoài giờ thị trường. Hành vi được nghiệm thu ở đây là khóa đúng khi OFFLINE/STALE/thiếu gate, không phải giả lập LIVE thành công.
4. Cài mới cần Internet để tải dependency từ PyPI. Sau khi dependency đã cài, REPLAY không cần Internet hay SSI API.
5. Kiểm tra giao diện trong đợt này dùng Streamlit AppTest và health endpoint; không chạy lại Playwright/chụp ảnh vì yêu cầu không thay đổi giao diện.
6. Catalog SSI bàn giao có 1.517 chứng khoán metadata; phạm vi quote REPLAY được capture là 230 mã. Hai khái niệm này không được đánh đồng.

## 10. Lệnh tái lập dành cho giảng viên

```bash
git clone https://github.com/TranLinh3906/NEO-LiquidityGuard.git
cd NEO-LiquidityGuard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e '.[app,dev]'
python -m pytest -q
streamlit run app.py
```

Không cần tạo `.env` nếu chỉ chấm REPLAY. Trên Dashboard, chọn **REPLAY**, mã **FPT** hoặc **BID**, một trong sáu ngày đủ dữ liệu, BUY/SELL và khối lượng; nhấn **Kiểm tra**. Chỉ tạo `.env` từ `.env.example` khi người chấm có quyền SSI và muốn xác minh LIVE thật.
