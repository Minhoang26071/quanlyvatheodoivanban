# -*- coding: utf-8 -*-
"""
Excel and CSV export module for 'Quản lý và theo dõi văn bản - Lê Minh Hoàng'
Formats exports with professional police/government styling,
confidentiality coloring (A - Red, B - Orange, C - Blue), and progress badges.
"""

import os
import sys
import csv
from datetime import datetime
import database

try:
    import xlsxwriter
    HAS_XLSXWRITER = True
except ImportError:
    HAS_XLSXWRITER = False


def export_documents_to_excel(documents, output_filepath, title="DANH MỤC QUẢN LÝ VÀ THEO DÕI VĂN BẢN", account_label=None):
    """
    Xuất danh sách văn bản ra file Excel định dạng .xlsx với kiểu dáng chuyên nghiệp.
    Hỗ trợ hiển thị đầy đủ tất cả tài khoản hoặc tài khoản cụ thể.
    """
    if not HAS_XLSXWRITER:
        return export_documents_to_csv(documents, output_filepath.replace(".xlsx", ".csv"))

    workbook = xlsxwriter.Workbook(output_filepath)
    worksheet = workbook.add_worksheet("Danh mục Văn bản")

    # Trang in A4 ngang
    worksheet.set_landscape()
    worksheet.set_paper(9)

    title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 15,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "font_color": "#0f3d21"  # Forest Green
    })

    subtitle_fmt = workbook.add_format({
        "italic": True,
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "font_color": "#4A5568"
    })

    header_fmt = workbook.add_format({
        "bold": True,
        "font_size": 10,
        "font_name": "Times New Roman",
        "bg_color": "#134e2c",  # Dark Green BCA theme
        "font_color": "#FFFFFF",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })

    cell_center_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1
    })

    cell_left_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "left",
        "valign": "top",
        "border": 1,
        "text_wrap": True
    })

    status_done_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#DCFCE7",
        "font_color": "#166534",
        "bold": True
    })

    status_doing_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#FEF3C7",
        "font_color": "#92400E",
        "bold": True
    })

    domat_a_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#FEE2E2",
        "font_color": "#991B1B",
        "bold": True
    })

    domat_b_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#FFEDD5",
        "font_color": "#9A3412",
        "bold": True
    })

    domat_c_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#DBEAFE",
        "font_color": "#1E40AF",
        "bold": True
    })

    # Tiêu đề & Subtitle
    if account_label and "tất cả" not in account_label.lower():
        acc_str = account_label.strip()
        display_title = f"{title.upper()} - {acc_str.upper()}"
    else:
        acc_str = "Tất cả tài khoản"
        display_title = f"{title.upper()} (TẤT CẢ TÀI KHOẢN)"

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    worksheet.merge_range("A1:L1", display_title, title_fmt)
    worksheet.merge_range("A2:L2", f"Thời điểm xuất: {now_str} • Tài khoản: {acc_str} • Tổng cộng: {len(documents)} văn bản • Mạng nội bộ", subtitle_fmt)

    # Tiêu đề 12 cột (A -> L)
    headers = [
        ("STT", 6),
        ("Phân loại", 14),
        ("Số đến / Số đi", 14),
        ("Độ mật", 14),
        ("Số ký hiệu VB", 18),
        ("Tài khoản", 22),
        ("Đơn vị gửi / Ban hành", 24),
        ("Trích yếu nội dung", 45),
        ("Phương án đề xuất / Chỉ đạo", 35),
        ("Ngày nhận / Ngày BH", 18),
        ("Hạn xử lý", 14),
        ("Trạng thái", 16)
    ]

    row_idx = 3
    for col_idx, (header_text, width) in enumerate(headers):
        worksheet.write(row_idx, col_idx, header_text, header_fmt)
        worksheet.set_column(col_idx, col_idx, width)

    worksheet.set_row(row_idx, 28)

    # Dữ liệu
    for i, doc in enumerate(documents, start=1):
        row_idx += 1
        status = doc.get("trang_thai_vb") or doc.get("trang_thai_xu_ly") or ""
        s_fmt = status_done_fmt if any(x in status.lower() for x in ["hoàn thành", "đã thực hiện", "đã ban hành"]) else (status_doing_fmt if any(x in status.lower() for x in ["đang", "xử lý"]) else cell_center_fmt)

        do_mat = doc.get("do_mat") or "Không mật"
        so_ky_hieu = doc.get("so_ky_hieu_vb") or ""

        if "Tuyệt mật" in do_mat or do_mat.startswith("A"):
            dm_fmt = domat_a_fmt
        elif "Tối mật" in do_mat or do_mat.startswith("B"):
            dm_fmt = domat_b_fmt
        elif "Mật" in do_mat or do_mat.startswith("C"):
            dm_fmt = domat_c_fmt
        else:
            dm_fmt = cell_center_fmt

        so_hieu_display = doc.get("so_den") or doc.get("so_di") or ""
        phan_loai = doc.get("phan_loai") or "Văn bản Đến"
        doc_account = doc.get("accounts") or ("Nội bộ" if doc.get("nguon") == "file" else "")
        ngay_display = doc.get("ngay_nhan_vb") or doc.get("ngay_ban_hanh") or ""
        han_display = doc.get("ngay_han") or doc.get("han_xu_ly") or ""

        pa_chi_dao = doc.get("phuong_an_de_xuat") or ""
        if doc.get("y_kien_chi_dao"):
            if pa_chi_dao:
                pa_chi_dao += "\n"
            pa_chi_dao += f"Chỉ đạo: {doc.get('y_kien_chi_dao')}"
        if doc.get("ket_qua"):
            if pa_chi_dao:
                pa_chi_dao += "\n"
            pa_chi_dao += f"Kết quả: {doc.get('ket_qua')}"

        worksheet.write(row_idx, 0, i, cell_center_fmt)
        worksheet.write(row_idx, 1, phan_loai, cell_center_fmt)
        worksheet.write(row_idx, 2, so_hieu_display, cell_center_fmt)
        worksheet.write(row_idx, 3, do_mat, dm_fmt)
        worksheet.write(row_idx, 4, so_ky_hieu, cell_center_fmt)
        worksheet.write(row_idx, 5, doc_account, cell_center_fmt)
        worksheet.write(row_idx, 6, doc.get("don_vi_gui") or doc.get("don_vi_thuc_hien") or "", cell_left_fmt)
        worksheet.write(row_idx, 7, doc.get("trich_yeu") or "", cell_left_fmt)
        worksheet.write(row_idx, 8, pa_chi_dao, cell_left_fmt)
        worksheet.write(row_idx, 9, ngay_display, cell_center_fmt)
        worksheet.write(row_idx, 10, han_display, cell_center_fmt)
        worksheet.write(row_idx, 11, status, s_fmt)

    workbook.close()
    return True


def export_documents_to_csv(documents, output_filepath):
    """
    Xuất file CSV mã hóa UTF-8 với BOM để mở trực tiếp trên Excel không bị lỗi font tiếng Việt.
    """
    with open(output_filepath, mode='w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow([
            "STT", "Phân loại", "Số đến/Số đi", "Độ mật", "Số ký hiệu VB", "Tài khoản",
            "Đơn vị gửi/Ban hành", "Trích yếu", "Phương án/Chỉ đạo", "Ngày nhận/BH", "Hạn xử lý", "Trạng thái"
        ])
        for i, doc in enumerate(documents, start=1):
            writer.writerow([
                i,
                doc.get("phan_loai") or "",
                doc.get("so_den") or doc.get("so_di") or "",
                doc.get("do_mat") or "Không mật",
                doc.get("so_ky_hieu_vb") or "",
                doc.get("accounts") or ("Nội bộ" if doc.get("nguon") == "file" else ""),
                doc.get("don_vi_gui") or doc.get("don_vi_thuc_hien") or "",
                doc.get("trich_yeu") or "",
                doc.get("phuong_an_de_xuat") or doc.get("y_kien_chi_dao") or "",
                doc.get("ngay_nhan_vb") or doc.get("ngay_ban_hanh") or "",
                doc.get("ngay_han") or doc.get("han_xu_ly") or "",
                doc.get("trang_thai_vb") or doc.get("trang_thai_xu_ly") or ""
            ])
    return True


def export_theo_doi_chi_dao_to_excel(tasks, output_filepath, title="BẢNG THEO DÕI VÀ QUẢN LÝ TIẾN ĐỘ THỰC HIỆN CHỈ ĐẠO"):
    """
    Xuất Bảng theo dõi và quản lý tiến độ thực hiện chỉ đạo ra file Excel
    khớp 100% biểu mẫu Google Sheet của đơn vị với đầy đủ màu sắc cảnh báo.
    """
    if not HAS_XLSXWRITER:
        # Fallback to CSV
        csv_path = output_filepath.replace(".xlsx", ".csv")
        with open(csv_path, mode='w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(["STT", "Nội dung chỉ đạo", "Văn bản chỉ đạo", "Đơn vị được giao", "Thời hạn", "Tiến độ thực hiện của các đơn vị", "Văn bản triển khai/ thực hiện", "Trạng thái", "Ghi chú"])
            for t in tasks:
                w.writerow([
                    t.get("stt", ""),
                    t.get("noi_dung_chi_dao", ""),
                    t.get("van_ban_chi_dao", ""),
                    t.get("don_vi_duoc_giao", ""),
                    t.get("han_hien_thi") or t.get("thoi_han", ""),
                    t.get("tien_do", ""),
                    t.get("vb_thuc_hien", ""),
                    t.get("trang_thai_tinh_toan") or t.get("trang_thai") or "",
                    t.get("ghi_chu", "")
                ])
        return True

    workbook = xlsxwriter.Workbook(output_filepath)
    ws = workbook.add_worksheet("Bảng theo dõi và quản lý tiến đ")
    ws.set_landscape()
    ws.set_paper(9)  # A4

    title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 14,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "font_color": "#0f3d21"
    })

    header_fmt = workbook.add_format({
        "bold": True,
        "font_size": 10,
        "font_name": "Times New Roman",
        "bg_color": "#134e2c",  # Xanh BCA đặc trưng
        "font_color": "#FFFFFF",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })

    cell_c_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1
    })

    cell_l_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "left",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })

    cell_sh_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bold": True,
        "font_color": "#0f3d21"
    })

    # Các kiểu trạng thái màu sắc tương thích Google Sheet
    st_done_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#D4EDDA",
        "font_color": "#155724",
        "bold": True
    })

    st_overdue_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#FEE2E2",
        "font_color": "#991B1B",
        "bold": True
    })

    st_near_due_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#FEF9C3",
        "font_color": "#854D0E",
        "bold": True
    })

    st_interm_fmt = workbook.add_format({
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "bg_color": "#E0F2FE",
        "font_color": "#0369A1",
        "bold": True
    })

    # Tiêu đề bảng
    ws.merge_range("A1:I1", title.upper(), title_fmt)
    ws.set_row(0, 32)

    headers = [
        ("STT", 6),
        ("Nội dung chỉ đạo", 38),
        ("Văn bản chỉ đạo", 16),
        ("Đơn vị được giao", 28),
        ("Thời hạn", 22),
        ("Tiến độ thực hiện của các đơn vị", 22),
        ("Văn bản triển khai/ thực hiện", 36),
        ("Trạng thái", 14),
        ("Ghi chú", 28)
    ]

    ws.set_row(1, 28)
    for col_idx, (h_title, width) in enumerate(headers):
        ws.set_column(col_idx, col_idx, width)
        ws.write(1, col_idx, h_title, header_fmt)

    # Dữ liệu từng dòng
    for r_idx, t in enumerate(tasks, start=2):
        st = t.get("trang_thai_tinh_toan") or t.get("trang_thai") or "Trong hạn"
        if st == "Hoàn thành":
            st_fmt = st_done_fmt
        elif st == "Trễ hạn":
            st_fmt = st_overdue_fmt
        elif st == "Sắp hạn":
            st_fmt = st_near_due_fmt
        else:
            st_fmt = st_interm_fmt

        ws.set_row(r_idx, 30)
        ws.write(r_idx, 0, t.get("stt", r_idx - 1), cell_c_fmt)
        ws.write(r_idx, 1, t.get("noi_dung_chi_dao") or "", cell_l_fmt)
        ws.write(r_idx, 2, t.get("van_ban_chi_dao") or "", cell_sh_fmt)
        ws.write(r_idx, 3, t.get("don_vi_duoc_giao") or "", cell_l_fmt)
        ws.write(r_idx, 4, t.get("han_hien_thi") or t.get("thoi_han") or "", cell_c_fmt)
        ws.write(r_idx, 5, t.get("tien_do") or "Chưa thực hiện", cell_c_fmt)
        ws.write(r_idx, 6, t.get("vb_thuc_hien") or "", cell_l_fmt)
        ws.write(r_idx, 7, st, st_fmt)
        ws.write(r_idx, 8, t.get("ghi_chu") or "", cell_l_fmt)

    workbook.close()
    return True


def export_tham_dinh_to_excel(dossiers, output_filepath, title="BẢNG QUẢN LÝ DỰ THẢO VÀ THẨM ĐỊNH VĂN BẢN"):
    """
    Xuất danh sách hồ sơ thẩm định văn bản ra file Excel.
    """
    if isinstance(dossiers, tuple):
        dossiers = dossiers[0]
    if not isinstance(dossiers, list):
        dossiers = list(dossiers) if dossiers else []

    if not HAS_XLSXWRITER:
        csv_path = output_filepath.replace(".xlsx", ".csv")
        with open(csv_path, mode='w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(["STT", "Số đề nghị", "Tên văn bản / Dự thảo", "Đơn vị gửi", "Người xử lý", "Nguồn VB", "Số VB đến", "Ngày gửi đầu", "Trạng thái", "Hạn XL", "Số VB ban hành", "Ngày ban hành", "Ghi chú"])
            for idx, d in enumerate(dossiers, start=1):
                w.writerow([
                    idx,
                    d.get("ma_ho_so", ""),
                    d.get("ten_van_ban", ""),
                    d.get("don_vi_gui", ""),
                    d.get("chuyen_vien_thu_ly", ""),
                    d.get("nguon_van_ban", ""),
                    d.get("so_ky_hieu_nguon", ""),
                    d.get("ngay_gui_lan_dau", ""),
                    d.get("trang_thai", ""),
                    d.get("han_tham_dinh", ""),
                    d.get("so_van_ban_chinh_thuc", ""),
                    d.get("ngay_ban_hanh_chinh_thuc", ""),
                    d.get("ghi_chu", "")
                ])
        return True

    workbook = xlsxwriter.Workbook(output_filepath)
    ws = workbook.add_worksheet("Thẩm định văn bản")
    ws.set_landscape()
    ws.set_paper(9)

    title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 14,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "font_color": "#1e3a8a",
        "bottom": 2,
        "bottom_color": "#1e3a8a"
    })

    header_fmt = workbook.add_format({
        "bold": True,
        "font_size": 10,
        "font_name": "Times New Roman",
        "align": "center",
        "valign": "vcenter",
        "bg_color": "#1e3a8a",
        "font_color": "#FFFFFF",
        "border": 1,
        "border_color": "#cbd5e1",
        "text_wrap": True
    })

    cell_l_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "valign": "vcenter", "border": 1, "border_color": "#e2e8f0", "text_wrap": True})
    cell_c_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "valign": "vcenter", "align": "center", "border": 1, "border_color": "#e2e8f0"})
    cell_b_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "bold": True, "valign": "vcenter", "align": "center", "border": 1, "border_color": "#e2e8f0", "font_color": "#1e3a8a"})

    st_pass_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#dcfce7", "font_color": "#15803d"})
    st_ret_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#ffedd5", "font_color": "#c2410c"})
    st_ing_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#dbeafe", "font_color": "#1d4ed8"})
    st_pub_fmt = workbook.add_format({"font_name": "Times New Roman", "font_size": 10, "bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#f3e8ff", "font_color": "#6b21a8"})

    ws.set_row(0, 32)
    ws.merge_range(0, 0, 0, 11, title, title_fmt)

    columns = [
        ("STT", 6),
        ("Số đề nghị", 14),
        ("Tên văn bản / Dự thảo thẩm định", 36),
        ("Đơn vị gửi", 18),
        ("Người xử lý", 18),
        ("Nguồn VB", 12),
        ("Số VB đến", 14),
        ("Ngày gửi", 12),
        ("Trạng thái", 22),
        ("Hạn TĐ", 12),
        ("Số chính thức", 16),
        ("Ngày BH", 12)
    ]

    ws.set_row(1, 26)
    for col_idx, (h_title, width) in enumerate(columns):
        ws.set_column(col_idx, col_idx, width)
        ws.write(1, col_idx, h_title, header_fmt)

    for r_idx, d in enumerate(dossiers, start=2):
        st = d.get("trang_thai") or ""
        if "ban hành" in st.lower():
            st_fmt = st_pub_fmt
        elif "thông qua" in st.lower():
            st_fmt = st_pass_fmt
        elif "trả" in st.lower():
            st_fmt = st_ret_fmt
        else:
            st_fmt = st_ing_fmt

        ws.set_row(r_idx, 28)
        ws.write(r_idx, 0, r_idx - 1, cell_c_fmt)
        ws.write(r_idx, 1, d.get("ma_ho_so") or "", cell_b_fmt)
        ws.write(r_idx, 2, d.get("ten_van_ban") or "", cell_l_fmt)
        ws.write(r_idx, 3, d.get("don_vi_gui") or "", cell_l_fmt)
        ws.write(r_idx, 4, d.get("chuyen_vien_thu_ly") or "", cell_l_fmt)
        ws.write(r_idx, 5, "Web VBDH" if d.get("nguon_van_ban") == "web" else "File nội bộ", cell_c_fmt)
        ws.write(r_idx, 6, d.get("so_ky_hieu_nguon") or "", cell_c_fmt)
        ws.write(r_idx, 7, d.get("ngay_gui_lan_dau") or "", cell_c_fmt)
        ws.write(r_idx, 8, st, st_fmt)
        ws.write(r_idx, 9, d.get("han_tham_dinh") or "", cell_c_fmt)
        ws.write(r_idx, 10, d.get("so_van_ban_chinh_thuc") or "", cell_c_fmt)
        ws.write(r_idx, 11, d.get("ngay_ban_hanh_chinh_thuc") or "", cell_c_fmt)

    workbook.close()
    return True



