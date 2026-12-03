# -*- coding: utf-8 -*-
"""
File scanner module for 'Quản lý và theo dõi văn bản - Lê Minh Hoàng'
Scans monitored folders recursively and auto-populates documents using doc_parser.
"""

import os
import sys
import sqlite3
from datetime import datetime

import database
from doc_parser import extract_info_from_filename

SUPPORTED_EXTENSIONS = ('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.txt', '.jpg', '.jpeg', '.png', '.zip', '.rar')


def scan_all_monitored_folders(log_callback=None):
    """
    Quét toàn bộ thư mục được cấu hình trong bảng thu_muc_quet.
    Tự động phân tích tên file theo cả 2 chuẩn định dạng và lưu vào CSDL.
    """
    folders = database.get_scan_folders()
    if not folders:
        msg = "Chưa có thư mục nào trong danh sách theo dõi."
        if log_callback:
            log_callback(msg)
        return {"scanned_count": 0, "new_count": 0, "logs": [msg]}

    conn = database.get_connection()
    cursor = conn.cursor()

    # Lấy danh sách file_path đã lưu để tránh trùng lặp
    cursor.execute("SELECT file_path FROM van_ban WHERE file_path IS NOT NULL AND file_path != ''")
    existing_paths = {os.path.normcase(os.path.abspath(r[0])) for r in cursor.fetchall()}

    total_scanned = 0
    new_found = 0
    logs = []

    def log(m):
        logs.append(m)
        if log_callback:
            log_callback(m)

    log(f"[*] Bắt đầu quét {len(folders)} thư mục theo dõi...")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for f in folders:
        folder_path = f.get('path')
        if not folder_path or not os.path.exists(folder_path):
            log(f"[!] Thư mục không tồn tại: {folder_path}")
            continue

        log(f"📁 Đang quét thư mục: {folder_path}")

        try:
            for root, _, files in os.walk(folder_path):
                for filename in files:
                    ext = os.path.splitext(filename)[1].lower()
                    if ext not in SUPPORTED_EXTENSIONS:
                        continue

                    total_scanned += 1
                    full_path = os.path.abspath(os.path.join(root, filename))
                    norm_path = os.path.normcase(full_path)

                    if norm_path in existing_paths:
                        continue

                    # Bóc tách tên file
                    so_hieu, don_vi, ngay_bh, trich_yeu, loai_vb = extract_info_from_filename(filename)

                    # Phân loại độ mật từ số hiệu nếu có
                    do_mat, clean_so = database.parse_do_mat(so_hieu)

                    # Thêm vào bảng van_ban dạng 'Chưa phân loại' với nguồn 'file'
                    cursor.execute("""
                    INSERT INTO van_ban (
                        so_ky_hieu_vb, do_mat, loai_vb, phan_loai, cap_van_ban, sub_tab,
                        don_vi_gui, trich_yeu, ngay_ban_hanh, trang_thai_vb, trang_thai_xu_ly,
                        file_path, nguon, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        clean_so or so_hieu,
                        do_mat,
                        loai_vb or 'Công văn',
                        'Chưa phân loại',
                        'Văn bản đơn vị',
                        'cho_phan_loai',
                        don_vi or '',
                        trich_yeu or filename,
                        ngay_bh or '',
                        'Đang xử lý',
                        'Chưa thực hiện',
                        full_path,
                        'file',
                        now_str,
                        now_str
                    ))

                    existing_paths.add(norm_path)
                    new_found += 1
                    log(f"   [+] Đã thêm file mới: {filename} -> [{loai_vb}] Số {clean_so or so_hieu}")
        except Exception as e:
            log(f"[!] Lỗi khi quét thư mục {folder_path}: {e}")

    conn.commit()
    conn.close()

    summary = f"[✓] Hoàn tất quét. Đã kiểm tra {total_scanned} tệp, tìm thấy {new_found} văn bản mới!"
    log(summary)
    return {"scanned_count": total_scanned, "new_count": new_found, "logs": logs}

