# Quản lý và Theo dõi Văn bản - Lê Minh Hoàng (Android Edition)

Ứng dụng Android viết bằng **Kotlin, Jetpack Compose, Material Design 3 và Room SQLite**, chuyển đổi đầy đủ từ hệ thống Python/Flask/SQLite gốc sang nền tảng di động chạy **100% offline** trên thiết bị Android.

## Các phân hệ chính

1. **Xác thực & Phân quyền cục bộ**
   - `minhhoang` / `Hoang@1992`: Toàn quyền truy cập cả 6 phân hệ.
   - `admin` / `12345678`: Tài khoản Khách với 3 phân hệ (`2. Quản lý VB`, `4. Nhắc việc`, `5. VB QPPL`).
2. **Tab 1 — Tra cứu văn bản (VBDH Web)**: Lọc theo từ khóa, tài khoản VBDH, đơn vị gửi, độ mật (`A - Tuyệt mật`, `B - Tối mật`, `C - Mật`, `Không mật`), trạng thái, đánh dấu `Có thời hạn`, đẩy sang Thẩm định/Nhắc việc, xuất CSV.
3. **Tab 2 — Quản lý văn bản (Nội bộ / File)**: Thêm/sửa/xóa/xóa hàng loạt, chọn tệp đính kèm qua SAF với bộ tách tên tệp tự động (`DocParser`), chọn đơn vị chuẩn, liên kết đa văn bản, xuất CSV.
4. **Tab 3 — Thẩm định văn bản**: Theo dõi hồ sơ thẩm định nhiều vòng (`AppraisalRound`), cập nhật kết quả/ý kiến từng vòng, đồng bộ văn bản ban hành chính thức về Tab 2, xuất CSV.
5. **Tab 4 — Theo dõi, nhắc việc**: Tính toán thời hạn động theo chu kỳ (`01 Lần`, `Hằng tuần`, `Hằng tháng`, `Hằng quý`, `Hằng năm`) qua `TaskStatusEngine`, phân nhóm `Hoàn thành / Trong hạn / Sắp hạn / Trễ hạn`, xuất CSV.
6. **Tab 5 — Văn bản QPPL (LexMaster Pro)**: Tổng quan, tra cứu sâu Điều/Khoản/Điểm có dấu & không dấu, kho văn bản, theo dõi hiệu lực, nạp tệp `.docx`/`.txt` bóc tách tự động cấu trúc pháp luật (`LegalParser`), đọc toàn văn chuẩn Nghị định 30/2020/NĐ-CP và sơ đồ tư duy **Mindmap tương tác (Canvas + xuất SVG)**.
7. **Tab 6 — Cài đặt hệ thống**: Quét thư mục trên thiết bị qua Android SAF (`OpenDocumentTree`), quản lý tài khoản/lịch VBDH, nhật ký Console và nhập bảng VBDH trực tiếp từ Clipboard thiết bị (thay thế trình duyệt Selenium trên Windows).
