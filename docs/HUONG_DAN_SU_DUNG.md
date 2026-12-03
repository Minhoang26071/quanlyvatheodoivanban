# 📚 QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG
### PHIÊN BẢN HỢP NHẤT TOÀN DIỆN (DESKTOP APP & WEB APP) - 100% OFFLINE MẠNG NỘI BỘ

---

## 🌟 1. TỔNG QUAN HỆ THỐNG

Phần mềm **"Quản lý và theo dõi văn bản - Lê Minh Hoàng"** hợp nhất toàn bộ tính năng và giao diện của 2 ứng dụng tiền nhiệm:
1. **Phần mềm 1 (VBDH Web Scraper)**: Tự động cào dữ liệu từ Cổng điều hành BCA (`vbdh.cantho.bca`), phân cấp độ mật (A - Tuyệt mật, B - Tối mật, C - Mật, Không mật), nhập từ Clipboard, xuất Excel, quản lý đa tài khoản cán bộ.
2. **Phần mềm 2 (Quản lý thư mục & Nhắc việc - v4)**: Quản lý văn bản nội bộ file có sẵn với biểu mẫu chi tiết 2 dòng chuẩn hóa, liên kết căn cứ/triển khai, theo dõi nhắc việc/hạn xử lý (1 lần, tuần, tháng, quý, năm), quét thư mục nhận diện tên file thông minh bằng `doc_parser`.

### 🖥️ Bố cục Desktop App: Tất cả các Tab được đặt ở PHÍA TRÊN (Top Tabs)
Nhằm giải phóng tối đa chiều ngang hiển thị bảng dữ liệu, phiên bản Desktop App chuyển toàn bộ các Tab điều hướng lên hàng trên cùng (Top Notebook):

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 🛡️ HỆ THỐNG QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG      [📊 936 Văn bản] [🔄 Làm mới]│
├────────────────────────────────────────────────────────────────────────────────────────┤
│ [🌐 1. Tra cứu Văn bản Web] [⚡ 2. Đồng bộ & Quét VBDH] [📝 3. QLVB File] [🔔 4. Nhắc việc] [📁 5. Quét File]│
├────────────────────────────────────────────────────────────────────────────────────────┤
│ NỘI DUNG HIỂN THỊ CHI TIẾT TỪNG TAB...                                                 │
│                                                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Hệ thống sẵn sàng làm việc.                  │ Cơ sở dữ liệu SQLite Offline • Lê Minh Hoàng │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📸 2. CHI TIẾT 6 TAB CHỨC NĂNG HỢP NHẤT

### 🔹 Tab 1: 🌐 1. Tra cứu văn bản (Cổng VBDH)
- Quản lý và tra cứu văn bản cào/đồng bộ từ Cổng điều hành BCA (`vbdh.cantho.bca`).
- Bộ lọc đa trường: Độ mật, Trạng thái xử lý, Đơn vị gửi, Tài khoản quét.
- Bảng dữ liệu 10 cột, hỗ trợ menu chuột phải mở chi tiết, copy dữ liệu, xuất Excel.

### 🔹 Tab 2: 📝 2. Quản lý văn bản (File Scan & CSDL Nội bộ)
- Quản lý hồ sơ văn bản nội bộ và tệp quét từ thư mục máy tính.
- Form nhập liệu 2 dòng đầy đủ: phân loại, số hiệu, ngày ban hành, liên kết văn bản, thời hạn xử lý, đính kèm tệp.
- Hỗ trợ chọn nhiều dòng (`Ctrl+A`, `Ctrl+Click`, `Shift+Click`), xem file trực tiếp và xóa hàng loạt an toàn.

### 🔹 Tab 3: ⚖️ 3. Thẩm định văn bản
- Quy trình thẩm định văn bản quy phạm pháp luật theo hồ sơ.
- Theo dõi các vòng thẩm định, kết quả thẩm định, biên bản và ý kiến tham gia.
- Tự động liên kết với kho văn bản và quản lý trạng thái hồ sơ.

### 🔹 Tab 4: 🔔 4. Theo dõi, nhắc việc (Chỉ đạo & Tiến độ)
- Quản lý tiến độ thực hiện nhiệm vụ/chỉ đạo của cấp trên giao cho các phòng/đội/đơn vị.
- Tự động tính toán hạn xử lý theo màu sắc: Hoàn thành (Xanh lá), Trong hạn (Xanh dương), Sắp hạn (Vàng), Trễ hạn (Đỏ).
- Hỗ trợ liên kết văn bản triển khai, thống kê thời gian thực và xuất báo cáo Excel chuẩn mẫu ngành Công an.

### 🔹 Tab 5: ⚖️ 5. Văn bản QPPL (LexMaster Pro Tích hợp)
- Hệ sinh thái số hóa và bóc tách văn bản quy phạm pháp luật với 5 mục con chuẩn gốc:
  1. `📊 1. Tổng quan`: Thống kê số lượng, loại văn bản, biểu đồ cơ cấu.
  2. `📚 2. Danh mục`: Bảng danh mục văn bản QPPL đầy đủ, tải/mở tệp đính kèm.
  3. `🌲 3. Cấu trúc`: Bóc tách phân cấp Chương -> Mục -> Điều -> Khoản -> Điểm.
  4. `🧠 4. Sơ đồ Mindmap`: Tạo sơ đồ tư duy SVG tương tác đa màu sắc, zoom/pan mượt mà.
  5. `🔍 5. Tra cứu`: Tìm kiếm nhanh theo số hiệu, điều khoản hoặc nội dung quy định.

### 🔹 Tab 6: ⚙️ 6. Cài đặt hệ thống
- Gom 2 tính năng cấu hình cốt lõi:
  - **Quét thư mục file:** Thêm/xóa đường dẫn thư mục quét tự động, nhận diện định dạng file thông minh.
  - **Đồng bộ VBDH:** Cấu hình tài khoản quét, lịch quét ngầm định kỳ, console nhật ký quét thời gian thực.

---

## 🚀 3. HƯỚNG DẪN KHỞI CHẠY NHANH (ẨN HOÀN TOÀN MÀN HÌNH ĐEN CMD)

### Cách 1: Khởi chạy Desktop App (Khuyên dùng)
- **Shortcut biểu tượng trên Màn hình Desktop:** Nhấp đúp chuột vào shortcut `Quan Ly Va Theo Doi Van Ban.lnk` trên Desktop (có thể tạo/khôi phục nhanh qua mục `[7]` trong `Chay_He_Thong.bat`).
- **Hoặc** nhấp đúp file: `Chay_Phan_Mem.bat` (hoặc `scripts\Chay_Phan_Mem.vbs`).
- **Ưu điểm:** Khởi chạy mượt mà, **ẩn hoàn toàn màn hình đen CMD**, giao diện mở lên tức thì với đầy đủ 6 Tab phía trên cùng.

### Cách 2: Khởi chạy Bản Web
- Nhấp đúp chuột vào file: `Chay_Ban_Web.bat` (hoặc `scripts\Chay_Ban_Web.vbs`).
- Trình duyệt tự động mở tại địa chỉ `http://localhost:5000` (ẩn CMD, tự động giải phóng cổng cũ trước khi bật). Để tắt Web Server giải phóng cổng 5000 bất cứ lúc nào, chạy file `Dung_Ban_Web.bat`.

### Cách 3: Menu Hệ Thống Tổng Hợp
- Nhấp đúp chuột vào file: `Chay_He_Thong.bat`
- Chọn `1` để mở Web, `2` để mở Desktop App, `3` để mở cả hai, `4` để tắt Web, `5` để cài đặt offline, `6` để chạy đồng bộ ngầm CLI, hoặc `7` để tự động tạo lại shortcut trên màn hình Desktop.

### Cách 4: Chạy Đồng bộ Cào Dữ liệu Ngầm
- Nhấp đúp chuột vào file: `scripts\Chay_Dong_Bo_Ngam.bat` (hoặc chọn mục `[6]` trong `Chay_He_Thong.bat`).
- Chạy đồng bộ tự động qua dòng lệnh (CLI) bằng script `app\cli_sync.py` mà không cần mở giao diện đồ họa.

---

## 🔒 4. HƯỚNG DẪN KHI MANG SANG MÁY MỚI (MẠNG NỘI BỘ KHÔNG CÓ INTERNET)

Khi sao chép thư mục phần mềm sang máy tính khác trong mạng nội bộ (mạng LAN cơ quan, mạng BCA biệt lập, không có Internet):

1. **Nếu máy tính mới chưa từng cài Python:**
   - Chỉ cần nhấp đúp chạy file: **`Cai_Dat_Offline_Cho_May_Moi.bat`** (hoặc chọn mục **[5]** trong `Chay_He_Thong.bat`).
   - Phần mềm đã đóng gói sẵn tệp cài đặt Python và đầy đủ 100% thư viện offline trong thư mục `cai_dat_offline`. Quá trình cài đặt tự động hoàn tất trong ~30 giây mà **hoàn toàn không cần kết nối mạng Internet**.

2. **Khởi chạy bình thường:**
   - Sau khi chạy cài đặt offline 1 lần, bạn chỉ cần nhấp đúp vào **`Chay_Phan_Mem.bat`** hoặc **`Chay_Ban_Web.bat`** để sử dụng vĩnh viễn.
   - Toàn bộ giao diện Web, biểu mẫu, CSS/JS, EdgeDriver đều được lưu trữ trực tiếp trên máy cục bộ, không tải bất kỳ tài nguyên nào từ Internet bên ngoài.
