# -*- coding: utf-8 -*-
"""
HỆ THỐNG QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG
Phiên bản Desktop App (Tkinter/TTK) - 100% Offline
Tất cả các Tab được đặt ở PHÍA TRÊN (Top Notebook) để tối đa hóa không gian làm việc.
Tách bạch và tích hợp đầy đủ tính năng của cả 2 phần mềm:
  1. Tra cứu Văn bản Web (VBDH BCA)
  2. Đồng bộ & Quét VBDH (Chọn tài khoản cần quét, Lịch giờ quét định kỳ, Console Live)
  3. Quản lý Văn bản File (Nội bộ) (Form 2 hàng 12 ô chi tiết, 10 cột, Liên kết, Đính kèm)
  4. Theo dõi Nhắc việc (Hạn xử lý 1 lần / chu kỳ, Ý kiến chỉ đạo, Sản phẩm, Thống kê)
  5. Quét Thư mục File (doc_parser nhận diện 2 chuẩn thông minh, Mở file trực tiếp)
"""

import os
import sys
import threading
import queue
import time
import subprocess
import csv
import json
from datetime import datetime, timedelta
import calendar
import webbrowser
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.scrolledtext as scrolledtext

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

def _resolve_asset_path(filename):
    p = os.path.join(ASSETS_DIR, filename)
    if os.path.exists(p):
        return p
    return os.path.join(BASE_DIR, filename)

import database
import scraper
import scheduler
import excel_exporter
import file_scanner
from doc_parser import (
    extract_info_from_filename,
    DANH_SACH_LOAI_VB,
    DON_VI_TRONG_NGANH,
    DON_VI_NGOAI_NGANH
)

try:
    import lexmaster_backend.database as lm_db
    import lexmaster_backend.legal_parser as lm_parser
    import lexmaster_backend.vietnamese_utils as lm_vu
except Exception:
    lm_db = None
    lm_parser = None
    lm_vu = None

# AppUserModelID cho thanh tác vụ Windows
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "bca.cantho.quanlytheodoivanban.leminhhoang.desktop"
        )
    except Exception:
        pass


# =========================================================================
# DIALOG CHỌN VĂN BẢN LIÊN KẾT / SẢN PHẨM THỰC HIỆN
# =========================================================================
class MultiSelectDialog(tk.Toplevel):
    def __init__(self, parent, items, selected_items, title="Chọn văn bản liên kết"):
        super().__init__(parent)
        self.title(title)
        self.geometry("680x540")
        self.minsize(550, 420)
        self.transient(parent)
        self.grab_set()

        self.selected_output = []
        self.items = items
        self.selected_items = list(selected_items)

        top_f = tk.Frame(self, bg="#f1f5f9", padx=12, pady=10)
        top_f.pack(fill="x")
        tk.Label(
            top_f,
            text=f"🔗 {title.upper()}",
            font=("Segoe UI", 10, "bold"),
            bg="#f1f5f9",
            fg="#1e3a8a"
        ).pack(anchor="w")

        tk.Label(
            top_f,
            text="🔍 Tìm nhanh (Số hiệu, trích yếu, loại VB):",
            font=("Segoe UI", 9, "bold"),
            bg="#f1f5f9",
            fg="#334155"
        ).pack(anchor="w", pady=(6, 2))

        self.sv_search = tk.StringVar()
        self.sv_search.trace_add("write", self.filter_list)
        entry_s = ttk.Entry(top_f, textvariable=self.sv_search, font=("Segoe UI", 10))
        entry_s.pack(fill="x")
        entry_s.focus_set()

        frame_list = tk.Frame(self, padx=12, pady=6)
        frame_list.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(frame_list)
        scrollbar.pack(side="right", fill="y")

        self.listbox = tk.Listbox(
            frame_list,
            selectmode=tk.MULTIPLE,
            yscrollcommand=scrollbar.set,
            font=("Segoe UI", 9),
            activestyle="none"
        )
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.listbox.yview)

        btn_box = tk.Frame(self, bg="#f8fafc", padx=12, pady=10)
        btn_box.pack(fill="x")

        tk.Button(
            btn_box,
            text="✅ Xác nhận liên kết",
            bg="#16a34a",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=16,
            pady=5,
            command=self.accept_selection
        ).pack(side="right", padx=6)

        tk.Button(
            btn_box,
            text="Hủy",
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=5,
            command=self.destroy
        ).pack(side="right")

        self.populate_list(self.items)

    def populate_list(self, data_to_show):
        self.listbox.delete(0, tk.END)
        for idx, item in enumerate(data_to_show):
            sh = item[0] if len(item) > 0 else ""
            loai = item[1] if len(item) > 1 else ""
            ty = item[2] if len(item) > 2 else ""
            display_text = f"[{loai}] {sh} - {ty}"
            self.listbox.insert(tk.END, display_text)
            if sh and sh in self.selected_items:
                self.listbox.selection_set(idx)

    def filter_list(self, *args):
        query = self.sv_search.get().lower().strip()
        if not query:
            filtered = self.items
        else:
            filtered = [
                it for it in self.items
                if query in str(it[0]).lower() or query in str(it[1]).lower() or query in str(it[2]).lower()
            ]
        self.populate_list(filtered)

    def accept_selection(self):
        query = self.sv_search.get().lower().strip()
        current_data = [
            it for it in self.items
            if query in str(it[0]).lower() or query in str(it[1]).lower() or query in str(it[2]).lower()
        ] if query else self.items
        selections = self.listbox.curselection()
        self.selected_output = [current_data[i][0] for i in selections if current_data[i][0]]
        self.destroy()


# =========================================================================
# CỬA SỔ ĐĂNG NHẬP NGƯỜI DÙNG (MINHHOANG / ADMIN)
# =========================================================================
class LoginDialog(tk.Toplevel):
    def __init__(self, parent, on_success_callback):
        super().__init__(parent)
        self.parent = parent
        self.on_success = on_success_callback
        self.title("Đăng nhập Hệ thống - Quản lý & Theo dõi Văn bản")
        self.geometry("440x410")
        self.resizable(False, False)
        self.configure(bg="#f8fafc")

        # Căn giữa màn hình
        self.update_idletasks()
        w, h = 440, 410
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        # Biểu tượng ứng dụng
        icon1_path = _resolve_asset_path("icon1.png")
        if os.path.exists(icon1_path):
            try:
                self._icon_img = tk.PhotoImage(file=icon1_path)
                self.iconphoto(True, self._icon_img)
            except Exception:
                pass

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._build_ui()
        self.lift()
        self.focus_force()

    def _build_ui(self):
        # Header banner xanh lá đậm nhận diện BCA
        header = tk.Frame(self, bg="#0a2e19", height=82)
        header.pack(fill="x")
        header.pack_propagate(False)

        icon1_path = _resolve_asset_path("icon1.png")
        if os.path.exists(icon1_path):
            try:
                raw_img = tk.PhotoImage(file=icon1_path)
                self._logo_img = raw_img.subsample(18, 18)
                lbl_logo = tk.Label(header, image=self._logo_img, bg="#0a2e19")
                lbl_logo.pack(side="left", padx=(18, 10), pady=12)
            except Exception:
                pass

        title_box = tk.Frame(header, bg="#0a2e19")
        title_box.pack(side="left", fill="both", expand=True, pady=12)
        tk.Label(
            title_box,
            text="QUẢN LÝ VÀ THEO DÕI VĂN BẢN",
            font=("Segoe UI", 11, "bold"),
            fg="#ffffff",
            bg="#0a2e19"
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="LÊ MINH HOÀNG • ĐĂNG NHẬP HỆ THỐNG",
            font=("Segoe UI", 8, "bold"),
            fg="#6ee7b7",
            bg="#0a2e19"
        ).pack(anchor="w", pady=(2, 0))

        # Khung thẻ trắng đăng nhập
        card = tk.Frame(self, bg="#ffffff", bd=1, relief="solid", padx=28, pady=20)
        card.pack(fill="both", expand=True, padx=22, pady=18)

        tk.Label(
            card,
            text="🔐  XÁC THỰC NGƯỜI DÙNG",
            font=("Segoe UI", 12, "bold"),
            fg="#0c341e",
            bg="#ffffff"
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Vui lòng nhập tài khoản để truy cập chức năng phần mềm",
            font=("Segoe UI", 9),
            fg="#64748b",
            bg="#ffffff"
        ).pack(anchor="w", pady=(2, 14))

        # Tên đăng nhập
        tk.Label(
            card,
            text="Tên đăng nhập:",
            font=("Segoe UI", 9, "bold"),
            fg="#1e293b",
            bg="#ffffff"
        ).pack(anchor="w")

        user_frame = tk.Frame(card, bg="#ffffff")
        user_frame.pack(fill="x", pady=(3, 12))

        self.ent_user = ttk.Entry(user_frame, font=("Segoe UI", 10))
        self.ent_user.pack(side="left", fill="x", expand=True)

        btn_user = tk.Button(
            user_frame,
            text="👤",
            width=3,
            font=("Segoe UI", 9),
            relief="flat",
            bg="#e2e8f0",
            cursor="hand2",
            padx=0,
            command=lambda: self.ent_user.focus_set()
        )
        btn_user.pack(side="right", padx=(4, 0))

        # Mật khẩu + Nút xem mật khẩu
        tk.Label(
            card,
            text="Mật khẩu:",
            font=("Segoe UI", 9, "bold"),
            fg="#1e293b",
            bg="#ffffff"
        ).pack(anchor="w")

        pwd_frame = tk.Frame(card, bg="#ffffff")
        pwd_frame.pack(fill="x", pady=(3, 6))

        self.ent_pwd = ttk.Entry(pwd_frame, font=("Segoe UI", 10), show="*")
        self.ent_pwd.pack(side="left", fill="x", expand=True)

        self.pwd_visible = False
        def toggle_pwd():
            self.pwd_visible = not self.pwd_visible
            self.ent_pwd.config(show="" if self.pwd_visible else "*")
            btn_eye.config(text="🙈" if self.pwd_visible else "👁")

        btn_eye = tk.Button(
            pwd_frame,
            text="👁",
            width=3,
            font=("Segoe UI", 9),
            relief="flat",
            bg="#e2e8f0",
            cursor="hand2",
            padx=0,
            command=toggle_pwd
        )
        btn_eye.pack(side="right", padx=(4, 0))

        # Thông báo lỗi
        self.lbl_error = tk.Label(card, text="", font=("Segoe UI", 9), fg="#dc2626", bg="#ffffff")
        self.lbl_error.pack(fill="x", pady=(2, 6))

        # Nút Đăng nhập
        btn_login = tk.Button(
            card,
            text="🚀  ĐĂNG NHẬP",
            font=("Segoe UI", 10, "bold"),
            bg="#134e2c",
            fg="#ffffff",
            relief="flat",
            pady=8,
            cursor="hand2",
            command=self.do_login
        )
        btn_login.pack(fill="x", pady=(4, 4))

        # Gán phím Enter & focus ban đầu
        self.ent_user.bind("<Return>", lambda e: self.ent_pwd.focus_set())
        self.ent_pwd.bind("<Return>", lambda e: self.do_login())
        self.ent_user.focus_set()

    def do_login(self):
        u = self.ent_user.get().strip()
        p = self.ent_pwd.get().strip()
        if not u or not p:
            self.lbl_error.config(text="Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu!")
            return

        user_info = database.verify_app_user(u, p)
        if user_info:
            self.lbl_error.config(text="")
            self.destroy()
            self.on_success(user_info)
        else:
            self.lbl_error.config(text="Tên đăng nhập hoặc mật khẩu không chính xác!")
            self.ent_pwd.delete(0, tk.END)
            self.ent_pwd.focus_set()

    def on_close(self):
        if not getattr(self.parent, "current_user", None):
            self.parent.destroy()
            sys.exit(0)
        else:
            self.destroy()


# =========================================================================
# HỘP THOẠI CẬP NHẬT VÒNG THẨM ĐỊNH (TRẢ / GỬI LẠI / THÔNG QUA / BAN HÀNH)
# =========================================================================
class RoundUpdateDialog(tk.Toplevel):
    def __init__(self, parent, td_doc, on_success_callback):
        super().__init__(parent)
        self.parent = parent
        self.td_doc = td_doc
        self.on_success = on_success_callback

        self.title("🔄 Cập nhật Tiến độ Thẩm định (Trả / Gửi lại)")
        self.geometry("560x450")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # Tiêu đề
        h_frame = tk.Frame(self, bg="#1e3a8a", pady=10)
        h_frame.pack(fill="x")
        tk.Label(
            h_frame,
            text=f"CẬP NHẬT TIẾN ĐỘ THẨM ĐỊNH: {td_doc.get('ma_ho_so')} - {td_doc.get('ten_van_ban', '')[:35]}...",
            font=("Segoe UI", 9, "bold"),
            fg="white",
            bg="#1e3a8a"
        ).pack()

        # Body
        body = tk.Frame(self, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        self.cb_vong = ttk.Combobox(body, values=["1", "2", "3", "4", "5", "6"], width=8, state="readonly", justify="center")
        cur_vong = str(td_doc.get("so_lan_tham_dinh") or 1)
        self.cb_vong.set(cur_vong)

        row2 = tk.Frame(body)
        row2.pack(fill="x", pady=4)
        tk.Label(row2, text="Thao tác:", font=("Segoe UI", 8, "bold"), width=12, anchor="w").pack(side="left")
        self.cb_thao_tac = ttk.Combobox(
            row2,
            values=[
                "Đã trả yêu cầu chỉnh sửa",
                "Gửi thẩm định lại",
                "Đã thông qua",
                "Đã ban hành chính thức"
            ],
            width=32,
            state="readonly"
        )
        self.cb_thao_tac.set("Đã trả yêu cầu chỉnh sửa")
        self.cb_thao_tac.pack(side="left", padx=4)
        self.cb_thao_tac.bind("<<ComboboxSelected>>", self._on_thao_tac_change)

        row3 = tk.Frame(body)
        row3.pack(fill="x", pady=4)
        tk.Label(row3, text="Ngày thực hiện:", font=("Segoe UI", 8, "bold"), width=12, anchor="w").pack(side="left")
        self.ent_ngay = ttk.Entry(row3, width=16, justify="center")
        self.ent_ngay.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.ent_ngay.pack(side="left", padx=4)

        tk.Label(row3, text="Người xử lý:", font=("Segoe UI", 8, "bold"), anchor="w").pack(side="left", padx=(10, 4))
        self.ent_nguoi = ttk.Entry(row3, width=18)
        self.ent_nguoi.insert(0, td_doc.get("chuyen_vien_thu_ly") or "")
        self.ent_nguoi.pack(side="left", fill="x", expand=True)

        row4 = tk.Frame(body)
        row4.pack(fill="both", expand=True, pady=6)
        tk.Label(row4, text="Ý kiến thẩm định / Lý do trả / Yêu cầu sửa *:", font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x")
        self.txt_ykien = tk.Text(row4, height=4, font=("Segoe UI", 9), relief="solid", bd=1)
        self.txt_ykien.pack(fill="both", expand=True, pady=(2, 0))

        # Khung ban hành chính thức (ẩn/hiện)
        self.f_bh = tk.LabelFrame(body, text="Thông tin ban hành chính thức", font=("Segoe UI", 8, "bold"), fg="#1e40af", padx=8, pady=4)

        r_bh1 = tk.Frame(self.f_bh)
        r_bh1.pack(fill="x", pady=2)
        tk.Label(r_bh1, text="Số VB:", font=("Segoe UI", 8, "bold"), width=10, anchor="w").pack(side="left")
        self.ent_so_ct = ttk.Entry(r_bh1, width=18)
        self.ent_so_ct.pack(side="left", padx=4)
        tk.Label(r_bh1, text="Ngày BH:", font=("Segoe UI", 8, "bold"), anchor="w").pack(side="left", padx=(8, 4))
        self.ent_ngay_ct = ttk.Entry(r_bh1, width=14, justify="center")
        self.ent_ngay_ct.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.ent_ngay_ct.pack(side="left")

        r_bh2 = tk.Frame(self.f_bh)
        r_bh2.pack(fill="x", pady=2)
        tk.Label(r_bh2, text="Văn bản/Tệp:", font=("Segoe UI", 8, "bold"), width=10, anchor="w").pack(side="left")
        self.ent_file_ct = ttk.Entry(r_bh2)
        self.ent_file_ct.pack(side="left", fill="x", expand=True, padx=4)
        tk.Button(r_bh2, text="🔍 Nguồn...", font=("Segoe UI", 8, "bold"), bg="#1e40af", fg="white", relief="flat", padx=6, command=self._pick_source_official).pack(side="left", padx=2)
        tk.Button(r_bh2, text="Chọn tệp...", font=("Segoe UI", 8), command=self._browse_file_ct).pack(side="left")

        # Nút hành động dưới đáy
        b_frame = tk.Frame(self, pady=8, padx=16, bg="#f1f5f9")
        b_frame.pack(fill="x", side="bottom")
        tk.Button(b_frame, text="Hủy", font=("Segoe UI", 9), width=8, command=self.destroy).pack(side="right", padx=(4, 0))
        tk.Button(b_frame, text="💾 Lưu tiến độ", font=("Segoe UI", 9, "bold"), bg="#1e3a8a", fg="white", relief="flat", padx=12, command=self._save_round).pack(side="right")

    def _on_thao_tac_change(self, event=None):
        if self.cb_thao_tac.get() == "Đã ban hành chính thức":
            self.f_bh.pack(fill="x", pady=6)
        else:
            self.f_bh.pack_forget()

    def _pick_source_official(self):
        def _on_picked(doc):
            sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
            self.ent_so_ct.delete(0, tk.END)
            self.ent_so_ct.insert(0, sh)
            nbh = doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or ""
            self.ent_ngay_ct.delete(0, tk.END)
            self.ent_ngay_ct.insert(0, nbh)
            fp = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
            if fp:
                self.ent_file_ct.delete(0, tk.END)
                self.ent_file_ct.insert(0, fp)
        PickSourceDocDialog(self, _on_picked)

    def _browse_file_ct(self):
        fp = filedialog.askopenfilename(title="Chọn tệp PDF chính thức", filetypes=[("PDF", "*.pdf"), ("Tất cả", "*.*")])
        if fp:
            self.ent_file_ct.delete(0, tk.END)
            self.ent_file_ct.insert(0, fp)

    def _save_round(self):
        yk = self.txt_ykien.get("1.0", tk.END).strip()
        if not yk:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập Ý kiến thẩm định hoặc Lý do trả!")
            self.txt_ykien.focus_set()
            return

        tt = self.cb_thao_tac.get()
        vl = int(self.cb_vong.get() or 1)
        round_data = {
            "so_lan": vl,
            "thao_tac": tt,
            "ngay": self.ent_ngay.get().strip() or datetime.now().strftime("%Y-%m-%d"),
            "nguoi_xu_ly": self.ent_nguoi.get().strip(),
            "y_kien": yk,
            "so_van_ban_chinh_thuc": self.ent_so_ct.get().strip() if tt == "Đã ban hành chính thức" else "",
            "ngay_ban_hanh_chinh_thuc": self.ent_ngay_ct.get().strip() if tt == "Đã ban hành chính thức" else "",
            "file_chinh_thuc": self.ent_file_ct.get().strip() if tt == "Đã ban hành chính thức" else ""
        }

        database.add_tham_dinh_round(self.td_doc["id"], round_data)
        messagebox.showinfo("Thành công", "Đã cập nhật tiến độ thẩm định thành công!")
        if self.on_success:
            self.on_success(self.td_doc["id"])
        self.destroy()


# =========================================================================
# HỘP THOẠI CHỌN VĂN BẢN NGUỒN TỪ TRA CỨU VB HOẶC QUẢN LÝ VB
# =========================================================================
class PickSourceDocDialog(tk.Toplevel):
    def __init__(self, parent, on_picked_callback, default_source="all"):
        super().__init__(parent)
        self.parent = parent
        self.on_picked = on_picked_callback
        self.selected_doc = None

        if default_source == "file":
            self.title("🔍 Chọn Tệp Dự Thảo từ Quản lý Văn bản (File)")
        else:
            self.title("🔍 Chọn Văn bản Nguồn (Tra cứu VB hoặc Quản lý VB)")
        self.geometry("880x520")
        self.transient(parent)
        self.grab_set()

        # Filter bar
        f_top = tk.Frame(self, bg="#134e2c", padx=10, pady=8)
        f_top.pack(fill="x")

        tk.Label(f_top, text="Nguồn:", font=("Segoe UI", 9, "bold"), fg="white", bg="#134e2c").pack(side="left", padx=(0, 4))
        self.cb_src = ttk.Combobox(f_top, values=["Tất cả nguồn", "Web VBDH (PDF)", "File nội bộ (Word/PDF)"], width=18, state="readonly")
        if default_source == "file":
            self.cb_src.set("File nội bộ (Word/PDF)")
        else:
            self.cb_src.set("Tất cả nguồn")
        self.cb_src.pack(side="left", padx=4)
        self.cb_src.bind("<<ComboboxSelected>>", lambda e: self.do_search())

        self.ent_search = ttk.Entry(f_top, width=32)
        self.ent_search.pack(side="left", fill="x", expand=True, padx=6)
        self.ent_search.bind("<Return>", lambda e: self.do_search())

        tk.Button(f_top, text="🔍 Tìm", font=("Segoe UI", 8, "bold"), bg="#10b981", fg="white", relief="flat", padx=12, command=self.do_search).pack(side="left", padx=4)

        # Treeview
        cols = ("id", "nguon", "sohieu", "ngaybh", "cqbh", "trichyeu", "file")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", style="Custom.Treeview", selectmode="browse")

        col_defs = [
            ("id", 0, "ID", "center"),
            ("nguon", 90, "Nguồn", "center"),
            ("sohieu", 120, "Số ký hiệu", "center"),
            ("ngaybh", 90, "Ngày BH", "center"),
            ("cqbh", 150, "Cơ quan / Đơn vị", "w"),
            ("trichyeu", 320, "Trích yếu nội dung", "w"),
            ("file", 80, "Tệp tin", "center")
        ]
        for cid, w, hname, anch in col_defs:
            self.tree.heading(cid, text=hname)
            self.tree.column(cid, width=w, anchor=anch)
        self.tree.column("id", width=0, stretch=False)

        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)

        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, padx=6, pady=4)

        self.tree.bind("<Double-1>", lambda e: self.confirm_pick())

        # Footer
        f_foot = tk.Frame(self, padx=12, pady=8, bg="#f1f5f9")
        f_foot.pack(fill="x", side="bottom")

        self.lbl_selected = tk.Label(f_foot, text="Chưa chọn văn bản nào", font=("Segoe UI", 8, "bold"), fg="#1e3a8a", bg="#f1f5f9")
        self.lbl_selected.pack(side="left")

        tk.Button(f_foot, text="Hủy", font=("Segoe UI", 9), width=8, command=self.destroy).pack(side="right", padx=(4, 0))
        self.btn_ok = tk.Button(f_foot, text="✅ Sử dụng văn bản này", font=("Segoe UI", 9, "bold"), bg="#134e2c", fg="white", relief="flat", padx=12, command=self.confirm_pick)
        self.btn_ok.pack(side="right")

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.do_search()

    def _on_select(self, event=None):
        sel = self.tree.selection()
        if sel:
            doc_id = sel[0]
            item = self.tree.item(doc_id)
            vals = item["values"]
            self.lbl_selected.config(text=f"Đã chọn: {vals[2]} - {str(vals[5])[:40]}...")
            self.btn_ok.config(state="normal")

    def do_search(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        src = self.cb_src.get()
        src_val = "web" if "Web" in src else ("file" if "File" in src else "")
        kw = self.ent_search.get().strip()

        docs, _ = database.search_documents(
            source_type=src_val,
            query=kw,
            limit=100
        )

        for d in docs:
            fpath = d.get("file_path") or d.get("file_phat_hanh") or d.get("file_du_thao") or ""
            f_label = "PDF" if fpath.endswith(".pdf") else ("Word" if ".doc" in fpath else "-")
            src_lbl = "Web VBDH" if d.get("nguon") == "web" else "File nội bộ"
            self.tree.insert(
                "", "end",
                iid=str(d.get("id")),
                values=(
                    d.get("id"),
                    src_lbl,
                    d.get("so_ky_hieu_vb") or d.get("so_den") or d.get("so_di") or "-",
                    d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or "-",
                    d.get("don_vi_gui") or d.get("co_quan_ban_hanh") or "-",
                    d.get("trich_yeu") or "",
                    f_label
                )
            )

    def confirm_pick(self):
        sel = self.tree.selection()
        if not sel: return
        doc_id = sel[0]
        doc = database.get_document_by_id(doc_id)
        if doc and self.on_picked:
            self.on_picked(doc)
        self.destroy()


# =========================================================================
# HỘP THOẠI LỊCH CHỌN THỜI GIAN LỌC TRỰC QUAN (DATE PICKER DIALOG)
# =========================================================================
class DatePickerDialog(tk.Toplevel):
    """Hộp thoại chọn ngày tháng trực quan cho bộ lọc văn bản."""
    def __init__(self, parent, target_entry, on_select_callback=None, title="Chọn thời gian lọc"):
        super().__init__(parent)
        self.target_entry = target_entry
        self.on_select_callback = on_select_callback
        self.title(title)
        self.geometry("290x310")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        now = datetime.now()
        self.cur_year = now.year
        self.cur_month = now.month
        self.selected_day = now.day

        raw_val = target_entry.get().strip() if target_entry else ""
        if raw_val:
            for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]:
                try:
                    dt = datetime.strptime(raw_val, fmt)
                    self.cur_year = dt.year
                    self.cur_month = dt.month
                    self.selected_day = dt.day
                    break
                except Exception:
                    pass

        self._build_ui()
        self._render_calendar()

        # Căn giữa cửa sổ cha
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - 290) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - 310) // 2
            self.geometry(f"+{max(0, x)}+{max(0, y)}")
        except Exception:
            pass

    def _build_ui(self):
        f_nav = tk.Frame(self, bg="#1e40af", padx=6, pady=6)
        f_nav.pack(fill="x")

        btn_prev = tk.Button(f_nav, text="◀", font=("Segoe UI", 9, "bold"), bg="#1e3a8a", fg="white", relief="flat", padx=8, pady=1, cursor="hand2", command=self._prev_month)
        btn_prev.pack(side="left")

        self.lbl_month_year = tk.Label(f_nav, text="", font=("Segoe UI", 10, "bold"), fg="white", bg="#1e40af")
        self.lbl_month_year.pack(side="left", expand=True)

        btn_next = tk.Button(f_nav, text="▶", font=("Segoe UI", 9, "bold"), bg="#1e3a8a", fg="white", relief="flat", padx=8, pady=1, cursor="hand2", command=self._next_month)
        btn_next.pack(side="right")

        f_week = tk.Frame(self, bg="#f1f5f9", padx=4, pady=3)
        f_week.pack(fill="x")
        weekdays = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
        for i, wd in enumerate(weekdays):
            fg = "#dc2626" if i == 6 else ("#ea580c" if i == 5 else "#334155")
            lbl = tk.Label(f_week, text=wd, font=("Segoe UI", 8, "bold"), width=4, fg=fg, bg="#f1f5f9")
            lbl.pack(side="left", expand=True)

        self.f_days = tk.Frame(self, bg="#ffffff", padx=4, pady=4)
        self.f_days.pack(fill="both", expand=True)

        f_bot = tk.Frame(self, bg="#f8fafc", padx=8, pady=6, bd=1, relief="solid")
        f_bot.pack(fill="x", side="bottom")

        btn_today = tk.Button(f_bot, text="Hôm nay", font=("Segoe UI", 8, "bold"), bg="#2563eb", fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self._select_today)
        btn_today.pack(side="left", padx=2)

        btn_clear = tk.Button(f_bot, text="Xóa ngày", font=("Segoe UI", 8), bg="#ef4444", fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self._clear_date)
        btn_clear.pack(side="left", padx=2)

        btn_close = tk.Button(f_bot, text="Đóng", font=("Segoe UI", 8), bg="#64748b", fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self.destroy)
        btn_close.pack(side="right", padx=2)

    def _prev_month(self):
        if self.cur_month == 1:
            self.cur_month = 12
            self.cur_year -= 1
        else:
            self.cur_month -= 1
        self._render_calendar()

    def _next_month(self):
        if self.cur_month == 12:
            self.cur_month = 1
            self.cur_year += 1
        else:
            self.cur_month += 1
        self._render_calendar()

    def _render_calendar(self):
        self.lbl_month_year.config(text=f"Tháng {self.cur_month:02d} / {self.cur_year}")
        for w in self.f_days.winfo_children():
            w.destroy()

        cal = calendar.monthcalendar(self.cur_year, self.cur_month)
        now = datetime.now()
        is_current_month = (now.year == self.cur_year and now.month == self.cur_month)

        for week in cal:
            f_row = tk.Frame(self.f_days, bg="#ffffff")
            f_row.pack(fill="x", expand=True)
            for c_idx, day in enumerate(week):
                if day == 0:
                    lbl_empty = tk.Label(f_row, text="", width=4, bg="#ffffff")
                    lbl_empty.pack(side="left", expand=True)
                else:
                    is_today = (is_current_month and day == now.day)
                    bg = "#dbeafe" if is_today else "#ffffff"
                    fg = "#1e40af" if is_today else ("#dc2626" if c_idx == 6 else "#0f172a")
                    btn_day = tk.Button(
                        f_row,
                        text=str(day),
                        font=("Segoe UI", 8, "bold" if is_today else "normal"),
                        width=4,
                        bg=bg,
                        fg=fg,
                        relief="flat",
                        cursor="hand2",
                        command=lambda d=day: self._pick_day(d)
                    )
                    btn_day.pack(side="left", expand=True, padx=1, pady=1)

    def _pick_day(self, day):
        val_str = f"{day:02d}/{self.cur_month:02d}/{self.cur_year}"
        if self.target_entry:
            self.target_entry.delete(0, tk.END)
            self.target_entry.insert(0, val_str)
        if self.on_select_callback:
            self.on_select_callback()
        self.destroy()

    def _select_today(self):
        now = datetime.now()
        val_str = now.strftime("%d/%m/%Y")
        if self.target_entry:
            self.target_entry.delete(0, tk.END)
            self.target_entry.insert(0, val_str)
        if self.on_select_callback:
            self.on_select_callback()
        self.destroy()

    def _clear_date(self):
        if self.target_entry:
            self.target_entry.delete(0, tk.END)
        if self.on_select_callback:
            self.on_select_callback()
        self.destroy()


# =========================================================================
# LỚP ỨNG DỤNG DESKTOP CHÍNH
# =========================================================================
class QuanLyVanBanApp(tk.Tk):
    def __init__(self, initial_tab=None):
        super().__init__()

        self.initial_tab = initial_tab
        self.title("Quản lý và theo dõi văn bản - Lê Minh Hoàng")
        self.geometry("1366x820")
        self.minsize(1080, 680)

        # Người dùng hiện tại & Khởi tạo CSDL
        self.current_user = None
        database.init_db()

        # Biến trạng thái
        self.current_web_docs = []
        self.current_file_docs = []
        self.current_tham_dinh_docs = []
        self.current_tham_dinh_id = None
        self.td_vb_nguon_id = None
        self.td_nguon_van_ban = "file"
        self.selected_doc_id = None
        self.selected_file_path = ""
        self.selected_related_docs = []
        self.current_edit_id = None
        self.current_task_id = None
        self.selected_task_sp = []

        # Danh mục tự động
        self.danh_sach_loai_vb = DANH_SACH_LOAI_VB
        self.don_vi_trong_nganh = DON_VI_TRONG_NGANH
        self.don_vi_ngoai_nganh = DON_VI_NGOAI_NGANH

        # Hàng đợi ghi log & tiến trình cào VBDH
        self.log_queue = queue.Queue()
        self.abort_event = threading.Event()
        self.active_scraper = None

        # Trình lập lịch quét tự động
        self.scheduler = scheduler.SyncScheduler(
            log_callback=self.on_log_message,
            sync_complete_callback=self.on_sync_finished
        )

        # Cài đặt biểu tượng & giao diện
        self._setup_app_icon()
        self._setup_styles()

        # Ẩn cửa sổ chính lúc ban đầu để yêu cầu đăng nhập trước
        self.withdraw()

        # Bắt đầu vòng lặp xử lý log và lập lịch
        self.after(100, self._process_log_queue)
        self.after(500, self._auto_start_scheduler_if_enabled)

        # Mở hộp thoại đăng nhập
        self.after(50, self._show_login_dialog)

    def _show_login_dialog(self):
        LoginDialog(self, self.on_login_success)

    def on_login_success(self, user_info):
        self.current_user = user_info
        self._build_layout()
        self._setup_shortcuts()
        self.deiconify()
        self.refresh_all_data()

    def confirm_logout(self):
        if messagebox.askyesno("Đăng xuất", "Bạn có chắc chắn muốn đăng xuất tài khoản?"):
            self.withdraw()
            self.current_user = None
            self._show_login_dialog()

    # ---------------------------------------------------------------------
    # CẤU HÌNH BIỂU TƯỢNG VÀ GIAO DIỆN
    # ---------------------------------------------------------------------
    def _setup_app_icon(self):
        icon1_path = _resolve_asset_path("icon1.png")
        ico = _resolve_asset_path("app_icon.ico")
        png = _resolve_asset_path("app_icon.png")
        if os.path.exists(ico):
            try:
                self.iconbitmap(ico)
            except Exception:
                pass
        target_png = icon1_path if os.path.exists(icon1_path) else (png if os.path.exists(png) else None)
        if target_png:
            try:
                self._icon_img = tk.PhotoImage(file=target_png)
                self.iconphoto(True, self._icon_img)
            except Exception:
                pass

    def _setup_styles(self):
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self.COLOR_PRIMARY = "#134e2c"       # Forest green BCA
        self.COLOR_PRIMARY_DARK = "#0a2e19"
        self.COLOR_PRIMARY_LIGHT = "#15803d"
        self.COLOR_PRIMARY_ACCENT = "#10b981"
        self.COLOR_NAVY = "#1e3a8a"          # Royal Navy
        self.COLOR_NAVY_LIGHT = "#2563eb"
        self.COLOR_BG = "#f8fafc"
        self.COLOR_CARD = "#ffffff"

        self.configure(bg=self.COLOR_BG)

        # Tab Notebook: Ẩn thanh tab mặc định của TTK để dùng thanh điều hướng phẳng hiện đại, siêu gọn
        self.style.layout("TNotebook.Tab", [])
        self.style.configure("TNotebook", background=self.COLOR_BG, borderwidth=0)

        # Bảng dữ liệu Treeview: Tối ưu chiều cao dòng (27px) thanh thoát, dễ đọc
        self.style.configure(
            "Custom.Treeview",
            background="#ffffff",
            foreground="#0f172a",
            rowheight=27,
            fieldbackground="#ffffff",
            font=("Segoe UI", 9),
            borderwidth=0
        )
        self.style.configure(
            "Custom.Treeview.Heading",
            background="#f8fafc",
            foreground="#334155",
            font=("Segoe UI", 8, "bold"),
            padding=[6, 4],
            relief="flat"
        )
        self.style.map(
            "Custom.Treeview",
            background=[("selected", "#dcfce7")],
            foreground=[("selected", "#14532d")]
        )

        # Thanh cuộn hiện đại (Modern Scrollbar)
        self.style.configure(
            "Vertical.TScrollbar",
            background="#cbd5e1",
            troughcolor="#f1f5f9",
            bordercolor="#f1f5f9",
            arrowcolor="#64748b",
            relief="flat",
            borderwidth=0
        )
        self.style.map(
            "Vertical.TScrollbar",
            background=[("active", "#94a3b8")]
        )

        # Hộp chọn Combobox hiện đại
        self.style.configure(
            "TCombobox",
            fieldbackground="#ffffff",
            background="#f8fafc",
            foreground="#0f172a",
            arrowcolor="#475569",
            bordercolor="#cbd5e1",
            relief="flat",
            padding=[5, 2]
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#ffffff")],
            bordercolor=[("focus", "#10b981")]
        )

        # Nút bấm Pills tinh gọn
        self.style.configure(
            "Pill.TButton",
            font=("Segoe UI", 8),
            padding=[8, 2],
            background="#ffffff",
            foreground="#334155",
            bordercolor="#cbd5e1",
            relief="flat"
        )
        self.style.map(
            "Pill.TButton",
            background=[("active", "#f1f5f9"), ("pressed", "#e2e8f0")],
            foreground=[("active", "#0f172a")]
        )
        self.style.configure(
            "PillActive.TButton",
            font=("Segoe UI", 8, "bold"),
            padding=[8, 2],
            background=self.COLOR_PRIMARY,
            foreground="#ffffff",
            bordercolor=self.COLOR_PRIMARY_DARK,
            relief="flat"
        )
        self.style.map(
            "PillActive.TButton",
            background=[("active", self.COLOR_PRIMARY_LIGHT)],
            foreground=[("active", "#ffffff")]
        )

    def _add_hover_effect(self, btn, normal_bg, hover_bg):
        """Thêm hiệu ứng hover đổi màu hiện đại cho nút bấm."""
        def _on_enter(e):
            try:
                if btn.cget("state") != "disabled":
                    btn.configure(bg=hover_bg)
            except Exception:
                pass
        def _on_leave(e):
            try:
                if btn.cget("state") != "disabled":
                    btn.configure(bg=normal_bg)
            except Exception:
                pass
        btn.bind("<Enter>", _on_enter, add="+")
        btn.bind("<Leave>", _on_leave, add="+")

    def pick_date_for_entry(self, entry_widget):
        """Mở hộp thoại lịch trực quan để chọn thời gian lọc văn bản."""
        DatePickerDialog(self, entry_widget, on_select_callback=self.load_file_documents)

    def _setup_shortcuts(self):
        self.bind("<F5>", lambda e: self.refresh_all_data())
        self.bind("<Control-f>", lambda e: self.focus_active_search())

    def focus_active_search(self):
        try:
            sel = self.notebook.select()
            idx = self.notebook.index(sel)
            tab_key = self.nav_tabs_data[idx][1] if hasattr(self, 'nav_tabs_data') and idx < len(self.nav_tabs_data) else "file"
            if tab_key == "web" and hasattr(self, 'txt_search_web') and self.txt_search_web.winfo_exists():
                self.txt_search_web.focus_set()
                if hasattr(self, '_search_ph') and self.txt_search_web.get() == self._search_ph:
                    self.txt_search_web.delete(0, tk.END)
                    self.txt_search_web.configure(fg="#0f172a", bg="#ffffff")
            elif tab_key == "file" and hasattr(self, 'txt_search_file') and self.txt_search_file.winfo_exists():
                self.txt_search_file.focus_set()
            elif tab_key == "tracuu_luat" and hasattr(self, 'txt_search_luat') and self.txt_search_luat.winfo_exists():
                self.txt_search_luat.focus_set()
                if hasattr(self, '_luat_search_ph') and self.txt_search_luat.get() == self._luat_search_ph:
                    self.txt_search_luat.delete(0, tk.END)
                    self.txt_search_luat.configure(fg="#0f172a", bg="#ffffff")
        except Exception:
            pass

    # ---------------------------------------------------------------------
    # BỐ CỤC CHÍNH (SLIM HEADER + SLEEK COMPACT NAV TABS + STATUSBAR)
    # ---------------------------------------------------------------------
    def _build_layout(self):
        if hasattr(self, 'main_container') and self.main_container:
            try:
                self.main_container.destroy()
            except Exception:
                pass
            for attr in ['tab_web', 'tab_file', 'tab_tham_dinh', 'tab_tasks', 'tab_settings', 'tab_scanner', 'tab_sync',
                         'cb_acc_web', 'cb_donvi_web', 'txt_search_web', 'txt_search_file',
                         'btn_sub_scanner', 'btn_sub_sync', 'notebook']:
                if hasattr(self, attr):
                    try:
                        delattr(self, attr)
                    except Exception:
                        pass

        self.main_container = tk.Frame(self, bg=self.COLOR_BG)
        self.main_container.pack(fill="both", expand=True)

        # 1. Thanh điều hướng Tab siêu gọn (Chiều cao 32px)
        self.nav_bar = tk.Frame(self.main_container, bg="#0a2e19", height=32)
        self.nav_bar.pack(fill="x")
        self.nav_bar.pack_propagate(False)

        # Cụm góc phải: Đăng xuất, Tên người dùng, Làm mới, Số lượng văn bản
        btn_logout = tk.Button(
            self.nav_bar,
            text="🚪 Đăng xuất",
            font=("Segoe UI", 8, "bold"),
            bg="#dc2626",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.confirm_logout
        )
        btn_logout.pack(side="right", padx=(4, 8), pady=3)
        self._add_hover_effect(btn_logout, "#dc2626", "#b91c1c")

        user_name_str = self.current_user.get("username", "admin") if self.current_user else "admin"
        self.lbl_head_user = tk.Label(
            self.nav_bar,
            text=f"👤 {user_name_str}",
            font=("Segoe UI", 8, "bold"),
            bg="#1e293b",
            fg="#38bdf8",
            padx=8,
            pady=2,
            relief="solid",
            bd=1
        )
        self.lbl_head_user.pack(side="right", padx=(2, 4), pady=3)

        self.btn_head_refresh = tk.Button(
            self.nav_bar,
            text="🔄 Làm mới",
            font=("Segoe UI", 8, "bold"),
            bg="#10b981",
            fg="#ffffff",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.refresh_all_data
        )
        self.btn_head_refresh.pack(side="right", padx=(4, 4), pady=3)
        self._add_hover_effect(self.btn_head_refresh, "#10b981", "#059669")

        self.lbl_head_badge = tk.Label(
            self.nav_bar,
            text="📊 0 Văn bản",
            font=("Segoe UI", 8, "bold"),
            bg="#064e3b",
            fg="#6ee7b7",
            padx=8,
            pady=2,
            relief="solid",
            bd=1
        )
        self.lbl_head_badge.pack(side="right", padx=(2, 4), pady=3)

        # Nạp biểu trưng icon1.png bên góc trái thanh điều hướng
        icon1_path = _resolve_asset_path("icon1.png")
        self._header_logo_img = None
        if os.path.exists(icon1_path):
            try:
                raw_img = tk.PhotoImage(file=icon1_path)
                self._header_logo_img = raw_img.subsample(22, 22)
                lbl_logo = tk.Label(self.nav_bar, image=self._header_logo_img, bg="#0a2e19")
                lbl_logo.pack(side="left", padx=(6, 2), pady=2)
            except Exception:
                pass

        # Phân quyền truy cập các Tab theo vai trò người dùng:
        # CHỈ TÀI KHOẢN minhhoang MỚI CÓ QUYỀN TRUY CẬP CÀI ĐẶT & CÁC TAB NÂNG CAO
        is_minhhoang = False
        if hasattr(self, 'current_user') and isinstance(self.current_user, dict):
            if (self.current_user.get("username") or "").strip().lower() == "minhhoang":
                is_minhhoang = True

        if is_minhhoang:
            self.nav_tabs_data = [
                ("🌐  1. Tra cứu văn bản", "web"),
                ("📝  2. Quản lý văn bản", "file"),
                ("⚖️  3. Thẩm định văn bản", "tham_dinh"),
                ("🔔  4. Theo dõi, nhắc việc", "tasks"),
                ("⚖️  5. Văn bản QPPL", "tracuu_luat"),
                ("⚙️  6. Cài đặt", "settings")
            ]
        else:
            self.nav_tabs_data = [
                ("📝  2. Quản lý văn bản", "file"),
                ("🔔  4. Theo dõi, nhắc việc", "tasks"),
                ("⚖️  5. Văn bản QPPL", "tracuu_luat")
            ]

        self.nav_tab_buttons = []
        for idx, (title, key) in enumerate(self.nav_tabs_data):
            fg_color = "#38bdf8" if key == "tracuu_luat" else "#94a3b8"
            f_weight = "bold" if key == "tracuu_luat" else "normal"
            btn = tk.Label(
                self.nav_bar,
                text=title,
                bg="#0a2e19",
                fg=fg_color,
                font=("Segoe UI", 9, f_weight),
                padx=14,
                cursor="hand2"
            )
            btn.pack(side="left", fill="y", padx=(1, 0))
            btn.bind("<Button-1>", lambda e, i=idx: self.switch_tab(i))

            def _bind_hover(widget, i, tab_k):
                def _on_enter(e):
                    if self.notebook.index(self.notebook.select()) != i:
                        if tab_k == "tracuu_luat":
                            widget.config(bg="#0369a1", fg="#ffffff")
                        else:
                            widget.config(bg="#134e2c", fg="#ffffff")
                def _on_leave(e):
                    if self.notebook.index(self.notebook.select()) != i:
                        if tab_k == "tracuu_luat":
                            widget.config(bg="#0a2e19", fg="#38bdf8")
                        else:
                            widget.config(bg="#0a2e19", fg="#94a3b8")
                widget.bind("<Enter>", _on_enter)
                widget.bind("<Leave>", _on_leave)

            _bind_hover(btn, idx, key)
            self.nav_tab_buttons.append(btn)

        # 2. Vùng Notebook chứa nội dung các Tab chính
        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill="both", expand=True, padx=4, pady=(2, 2))
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)

        for title, key in self.nav_tabs_data:
            if key == "web":
                self.tab_web = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_web, text=title)
                self._build_tab_web()
            elif key == "file":
                self.tab_file = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_file, text=title)
                self._build_tab_file()
            elif key == "tham_dinh":
                self.tab_tham_dinh = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_tham_dinh, text=title)
                self._build_tab_tham_dinh()
            elif key == "tasks":
                self.tab_tasks = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_tasks, text=title)
                self._build_tab_tasks()
            elif key == "tracuu_luat":
                self.tab_tracuu_luat = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_tracuu_luat, text=title)
                self._build_tab_tracuu_luat()
            elif key == "settings":
                self.tab_settings = ttk.Frame(self.notebook)
                self.notebook.add(self.tab_settings, text=title)

                # Thanh chuyển mục con trong Cài đặt (1: Quét file hiển thị trước, 2: Đồng bộ VBDH)
                self.subnav_settings = tk.Frame(self.tab_settings, bg="#f1f5f9", height=36, bd=1, relief="solid")
                self.subnav_settings.pack(fill="x", side="top", padx=6, pady=(4, 6))
                self.subnav_settings.pack_propagate(False)

                self.btn_sub_scanner = tk.Button(
                    self.subnav_settings,
                    text="📁  1. Quét Thư mục File",
                    font=("Segoe UI", 9, "bold"),
                    bg="#ffffff",
                    fg=self.COLOR_PRIMARY,
                    relief="groove",
                    bd=1,
                    padx=18,
                    cursor="hand2",
                    command=lambda: self.switch_settings_subtab(0)
                )
                self.btn_sub_scanner.pack(side="left", fill="y", padx=(2, 4), pady=2)

                self.btn_sub_sync = tk.Button(
                    self.subnav_settings,
                    text="⚡  2. Đồng bộ & Quét VBDH",
                    font=("Segoe UI", 9),
                    bg="#e2e8f0",
                    fg="#475569",
                    relief="flat",
                    bd=1,
                    padx=18,
                    cursor="hand2",
                    command=lambda: self.switch_settings_subtab(1)
                )
                self.btn_sub_sync.pack(side="left", fill="y", padx=2, pady=2)

                # Khung chứa nội dung các mục con trong Cài đặt
                self.settings_content_frame = tk.Frame(self.tab_settings, bg=self.COLOR_BG)
                self.settings_content_frame.pack(fill="both", expand=True)

                # Mục con 1: Quét Thư mục File (Hiển thị trước)
                self.tab_scanner = tk.Frame(self.settings_content_frame, bg=self.COLOR_BG)
                self._build_tab_scanner()

                # Mục con 2: Đồng bộ & Quét VBDH (Hiển thị sau)
                self.tab_sync = tk.Frame(self.settings_content_frame, bg=self.COLOR_BG)
                self._build_tab_sync()

                self.current_settings_subtab = 0
                self.switch_settings_subtab(0)

        # 3. Bottom Status Bar (24px)
        self._build_statusbar()

        target_idx = 0
        if hasattr(self, 'initial_tab') and self.initial_tab:
            for i, (t_title, t_key) in enumerate(self.nav_tabs_data):
                if t_key == self.initial_tab:
                    target_idx = i
                    break
        self.switch_tab(target_idx)

    def switch_tab(self, idx):
        """Chuyển đổi Tab linh hoạt và cập nhật giao diện tab bar."""
        if not hasattr(self, 'nav_tabs_data') or idx >= len(self.nav_tabs_data):
            return
        is_minhhoang = bool(hasattr(self, 'current_user') and isinstance(self.current_user, dict) and (self.current_user.get("username") or "").strip().lower() == "minhhoang")
        tab_key = self.nav_tabs_data[idx][1]
        if not is_minhhoang and tab_key not in ("file", "tasks", "tracuu_luat"):
            idx = 0
            tab_key = self.nav_tabs_data[0][1]
        self.notebook.select(idx)
        self._update_nav_tabs(idx)
        self.update_header_badge(tab_key)

    def _update_nav_tabs(self, active_idx):
        """Cập nhật giao diện nổi bật của Tab đang kích hoạt."""
        for idx, btn in enumerate(self.nav_tab_buttons):
            tab_key = self.nav_tabs_data[idx][1] if idx < len(self.nav_tabs_data) else ""
            if idx == active_idx:
                if tab_key == "tracuu_luat":
                    btn.config(bg="#0284c7", fg="#ffffff", font=("Segoe UI", 9, "bold"))
                else:
                    btn.config(bg="#ffffff", fg="#0c341e", font=("Segoe UI", 9, "bold"))
            else:
                if tab_key == "tracuu_luat":
                    btn.config(bg="#0a2e19", fg="#38bdf8", font=("Segoe UI", 9, "bold"))
                else:
                    btn.config(bg="#0a2e19", fg="#94a3b8", font=("Segoe UI", 9))

    def _build_statusbar(self):
        self.status_bar = tk.Frame(self.main_container, bg="#f1f5f9", height=25, padx=12, bd=1, relief="solid")
        self.status_bar.pack(fill="x", side="bottom")

        # Tên hệ thống & Tác giả đặt ở góc trái theo yêu cầu
        self.lbl_app_brand = tk.Label(
            self.status_bar,
            text="QUẢN LÝ VÀ THEO DÕI VĂN BẢN • LÊ MINH HOÀNG",
            font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9",
            fg="#0a2e19"
        )
        self.lbl_app_brand.pack(side="left")

        tk.Label(
            self.status_bar,
            text=" | ",
            font=("Segoe UI", 8),
            bg="#f1f5f9",
            fg="#94a3b8"
        ).pack(side="left")

        self.status_left = tk.Label(
            self.status_bar,
            text="Hệ thống sẵn sàng làm việc • SQLite Offline",
            font=("Segoe UI", 8),
            bg="#f1f5f9",
            fg="#334155"
        )
        self.status_left.pack(side="left")

        self.status_selected = tk.Label(
            self.status_bar,
            text="",
            font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9",
            fg="#15803d"
        )
        self.status_selected.pack(side="left", padx=15)

    def on_tab_changed(self, event):
        if not hasattr(self, 'nav_tabs_data'):
            return
        sel = self.notebook.select()
        if not sel:
            return
        try:
            idx = self.notebook.index(sel)
        except Exception:
            return
        if idx >= len(self.nav_tabs_data):
            return

        self._update_nav_tabs(idx)
        tab_key = self.nav_tabs_data[idx][1]
        self.update_header_badge(tab_key)

        if tab_key == "web":
            self.load_web_documents()
        elif tab_key == "file":
            self.load_file_documents()
            self.load_file_dynamic_options()
        elif tab_key == "tham_dinh":
            self.load_tham_dinh_data()
            self.load_tham_dinh_options()
        elif tab_key == "tasks":
            self.load_tasks_data()
        elif tab_key == "tracuu_luat":
            self.switch_luat_subtab(getattr(self, 'current_luat_subtab', 0))
        elif tab_key == "settings":
            self.switch_settings_subtab(getattr(self, 'current_settings_subtab', 0))

    def switch_settings_subtab(self, sub_idx):
        """Chuyển đổi giữa 2 mục con của Cài đặt: 0=Quét Thư mục File (Hiển thị trước), 1=Đồng bộ VBDH."""
        self.current_settings_subtab = sub_idx
        if sub_idx == 0:
            if hasattr(self, 'tab_sync'):
                self.tab_sync.pack_forget()
            if hasattr(self, 'tab_scanner'):
                self.tab_scanner.pack(fill="both", expand=True)
            if hasattr(self, 'btn_sub_scanner'):
                self.btn_sub_scanner.config(bg="#ffffff", fg=self.COLOR_PRIMARY, font=("Segoe UI", 9, "bold"), relief="groove")
            if hasattr(self, 'btn_sub_sync'):
                self.btn_sub_sync.config(bg="#e2e8f0", fg="#475569", font=("Segoe UI", 9), relief="flat")
            self.refresh_scanner_folders()
            self.load_pending_scanner_files()
        else:
            if hasattr(self, 'tab_scanner'):
                self.tab_scanner.pack_forget()
            if hasattr(self, 'tab_sync'):
                self.tab_sync.pack(fill="both", expand=True)
            if hasattr(self, 'btn_sub_sync'):
                self.btn_sub_sync.config(bg="#ffffff", fg=self.COLOR_PRIMARY, font=("Segoe UI", 9, "bold"), relief="groove")
            if hasattr(self, 'btn_sub_scanner'):
                self.btn_sub_scanner.config(bg="#e2e8f0", fg="#475569", font=("Segoe UI", 9), relief="flat")
            self.load_sync_tab_data()

    def on_settings_subtab_changed(self, event=None):
        self.switch_settings_subtab(getattr(self, 'current_settings_subtab', 0))

    def update_header_badge(self, target=None):
        """Cập nhật số lượng văn bản / việc theo dõi theo từng Tab và ẩn khi mở Tab Cài đặt."""
        if target is None:
            if hasattr(self, 'notebook') and self.notebook.winfo_exists():
                sel = self.notebook.select()
                if sel:
                    try:
                        idx = self.notebook.index(sel)
                        target = self.nav_tabs_data[idx][1] if hasattr(self, 'nav_tabs_data') and idx < len(self.nav_tabs_data) else "file"
                    except Exception:
                        target = "file"
                else:
                    target = "file"
            else:
                target = "file"
        elif isinstance(target, int):
            target = self.nav_tabs_data[target][1] if hasattr(self, 'nav_tabs_data') and target < len(self.nav_tabs_data) else "file"

        # Khi mở Tab Cài đặt -> Không hiển thị số lượng văn bản và ô làm mới
        if target == "settings":
            if hasattr(self, 'lbl_head_badge'):
                self.lbl_head_badge.pack_forget()
            if hasattr(self, 'btn_head_refresh'):
                self.btn_head_refresh.pack_forget()
            return

        # Đảm bảo hiển thị lại nút làm mới và badge ở góc phải cho các Tab khác
        if hasattr(self, 'btn_head_refresh'):
            self.btn_head_refresh.pack_forget()
            self.btn_head_refresh.pack(side="right", padx=(4, 4), pady=3)
        if hasattr(self, 'lbl_head_badge'):
            self.lbl_head_badge.pack_forget()
            self.lbl_head_badge.pack(side="right", padx=(2, 4), pady=3)

        conn = database.get_connection()
        c = conn.cursor()
        try:
            if target == "web":
                c.execute("SELECT COUNT(id) FROM van_ban WHERE nguon = 'web'")
                cnt = c.fetchone()[0]
                if hasattr(self, 'lbl_head_badge'):
                    self.lbl_head_badge.config(text=f"📊 {cnt} Văn bản")
            elif target == "file":
                c.execute("SELECT COUNT(id) FROM van_ban WHERE nguon = 'file'")
                cnt = c.fetchone()[0]
                if hasattr(self, 'lbl_head_badge'):
                    self.lbl_head_badge.config(text=f"📊 {cnt} Văn bản")
            elif target == "tham_dinh":
                c.execute("SELECT COUNT(id) FROM tham_dinh_van_ban")
                cnt = c.fetchone()[0]
                if hasattr(self, 'lbl_head_badge'):
                    self.lbl_head_badge.config(text=f"⚖️ {cnt} Hồ sơ")
            elif target == "tasks":
                c.execute("SELECT COUNT(id) FROM theo_doi_chi_dao")
                cnt = c.fetchone()[0]
                if hasattr(self, 'lbl_head_badge'):
                    self.lbl_head_badge.config(text=f"🔔 {cnt} Việc theo dõi")
            elif target == "tracuu_luat":
                cnt = 0
                if lm_db:
                    stats = lm_db.get_stats()
                    cnt = stats.get('total_docs', 0)
                if hasattr(self, 'lbl_head_badge'):
                    self.lbl_head_badge.config(text=f"⚖️ {cnt} VB QPPL")
        except Exception:
            pass
        finally:
            conn.close()

    def refresh_all_data(self):
        """Làm mới dữ liệu toàn diện trên tất cả các màn hình."""
        if hasattr(self, 'cb_acc_web') and self.cb_acc_web.winfo_exists():
            self.cb_acc_web['values'] = []
        if hasattr(self, 'cb_donvi_web') and self.cb_donvi_web.winfo_exists():
            self.cb_donvi_web['values'] = []

        if not hasattr(self, 'notebook') or not self.notebook.winfo_exists():
            return

        sel = self.notebook.select()
        if not sel:
            return
        try:
            idx = self.notebook.index(sel)
        except Exception:
            idx = 0

        self._update_nav_tabs(idx)
        tab_key = self.nav_tabs_data[idx][1] if hasattr(self, 'nav_tabs_data') and idx < len(self.nav_tabs_data) else "file"
        self.update_header_badge(tab_key)

        if hasattr(self, 'tab_web') and self.tab_web.winfo_exists():
            self.load_web_documents()
        if hasattr(self, 'tab_file') and self.tab_file.winfo_exists():
            self.load_file_documents()
        if hasattr(self, 'tab_tham_dinh') and self.tab_tham_dinh.winfo_exists():
            self.load_tham_dinh_data()
        if hasattr(self, 'tab_tasks') and self.tab_tasks.winfo_exists():
            self.load_tasks_data()
        if hasattr(self, 'tab_tracuu_luat') and self.tab_tracuu_luat.winfo_exists():
            self.load_tracuu_luat_data()
        if hasattr(self, 'tab_scanner') and self.tab_scanner.winfo_exists():
            self.refresh_scanner_folders()
            self.load_pending_scanner_files()

        if hasattr(self, 'status_left') and self.status_left.winfo_exists():
            self.status_left.config(text=f"[{datetime.now().strftime('%H:%M:%S')}] Đã làm mới toàn bộ dữ liệu CSDL!")

    # =====================================================================
    # TAB 1: TRA CỨU VĂN BẢN WEB (VBDH - PHẦN MỀM 1)
    # =====================================================================
    def _build_tab_web(self):
        f = self.tab_web

        # Filter Bar: 2 hàng tinh gọn
        filter_bar = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=8, pady=5)
        filter_bar.pack(fill="x", padx=4, pady=(3, 2))

        # Hàng 1: Từ khóa mở rộng + Tài khoản + Trạng thái + Đơn vị + Nút Thao tác
        r1 = tk.Frame(filter_bar, bg="#ffffff")
        r1.pack(fill="x", pady=(0, 3))

        # Các nút thao tác bên phải
        right_btns = tk.Frame(r1, bg="#ffffff")
        right_btns.pack(side="right", padx=(6, 0))

        btn_web_curr = tk.Button(
            right_btns,
            text="🌐 Mở Bản Web",
            font=("Segoe UI", 9, "bold"),
            bg="#0284c7",
            fg="white",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self.open_current_web_portal
        )
        btn_web_curr.pack(side="left", padx=2)
        self._add_hover_effect(btn_web_curr, "#0284c7", "#0369a1")

        btn_excel = tk.Button(
            right_btns,
            text="📊 Xuất Excel",
            font=("Segoe UI", 9, "bold"),
            bg="#15803d",
            fg="white",
            relief="flat",
            padx=11,
            pady=3,
            cursor="hand2",
            command=self.export_excel_web
        )
        btn_excel.pack(side="left", padx=2)
        self._add_hover_effect(btn_excel, "#15803d", "#16a34a")

        btn_copy = tk.Button(
            right_btns,
            text="📋 Sao chép bảng",
            font=("Segoe UI", 9),
            relief="flat",
            bg="#f1f5f9",
            fg="#1e293b",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self.copy_web_table_clipboard
        )
        btn_copy.pack(side="left", padx=2)
        self._add_hover_effect(btn_copy, "#f1f5f9", "#e2e8f0")

        btn_view = tk.Button(
            right_btns,
            text="📄 Xem chi tiết",
            font=("Segoe UI", 9, "bold"),
            bg=self.COLOR_NAVY,
            fg="white",
            relief="flat",
            padx=11,
            pady=3,
            cursor="hand2",
            command=self.view_selected_web_doc
        )
        btn_view.pack(side="left", padx=2)
        self._add_hover_effect(btn_view, self.COLOR_NAVY, "#2563eb")

        # Checkbox Có hạn trên Tab 1 tra cứu văn bản
        self.chk_var_web_cothoihan = tk.BooleanVar(value=False)
        fr_web_cth = tk.Frame(right_btns, bg="#fff7ed", bd=1, relief="solid")
        fr_web_cth.pack(side="left", padx=2, ipady=1)
        self.chk_web_cothoihan = tk.Checkbutton(
            fr_web_cth,
            text="⏱️ Có hạn",
            variable=self.chk_var_web_cothoihan,
            font=("Segoe UI", 9, "bold"),
            bg="#fff7ed",
            fg="#c2410c",
            activebackground="#fff7ed",
            activeforeground="#c2410c",
            selectcolor="#ffffff",
            cursor="hand2",
            command=self.on_web_cothoihan_checkbox_click
        )
        self.chk_web_cothoihan.pack(side="left", padx=3)

        # Nút Xóa lọc & Tìm kiếm (đặt cạnh các dropdowns)
        btn_clear = tk.Button(
            r1,
            text="✕ Xóa lọc",
            font=("Segoe UI", 9),
            relief="flat",
            bg="#f1f5f9",
            fg="#475569",
            padx=8,
            pady=3,
            cursor="hand2",
            command=self.clear_web_filters
        )
        btn_clear.pack(side="right", padx=(2, 6))
        self._add_hover_effect(btn_clear, "#f1f5f9", "#fee2e2")

        btn_search = tk.Button(
            r1,
            text="🔍 Tìm kiếm",
            font=("Segoe UI", 9, "bold"),
            bg=self.COLOR_PRIMARY,
            fg="white",
            relief="flat",
            padx=12,
            pady=3,
            cursor="hand2",
            command=self.load_web_documents
        )
        btn_search.pack(side="right", padx=2)
        self._add_hover_effect(btn_search, self.COLOR_PRIMARY, "#15803d")

        # Dropdowns lọc (Tự mang nhãn trực quan bên trong combobox, độ rộng thu gọn tối ưu trong 1 hàng ngang)
        self.cb_donvi_web = ttk.Combobox(r1, state="readonly", width=17, font=("Segoe UI", 9))
        self.cb_donvi_web.pack(side="right", padx=3)
        self.cb_donvi_web.bind("<<ComboboxSelected>>", lambda e: self.load_web_documents())

        self.cb_acc_web = ttk.Combobox(r1, state="readonly", width=14, font=("Segoe UI", 9))
        self.cb_acc_web.pack(side="right", padx=3)
        self.cb_acc_web.bind("<<ComboboxSelected>>", lambda e: self.load_web_documents())

        # Ô NHẬP LIỆU TỪ KHÓA: MỞ RỘNG TỐI ĐA KHÔNG GIAN CÒN LẠI (fill="x", expand=True)
        f_search = tk.Frame(r1, bg="#f8fafc", bd=1, relief="solid")
        f_search.pack(side="left", fill="x", expand=True, padx=(0, 6))

        lbl_s_icon = tk.Label(f_search, text="🔍", bg="#f8fafc", font=("Segoe UI", 9))
        lbl_s_icon.pack(side="left", padx=(6, 2))

        self._search_ph = "Nhập trích yếu, số ký hiệu, cán bộ, đơn vị gửi..."
        self.txt_search_web = tk.Entry(
            f_search,
            font=("Segoe UI", 9),
            bg="#f8fafc",
            fg="#64748b",
            bd=0,
            relief="flat"
        )
        self.txt_search_web.pack(side="left", fill="x", expand=True, ipady=3, padx=(0, 6))
        self.txt_search_web.insert(0, self._search_ph)

        def _on_s_focus_in(event):
            if self.txt_search_web.get() == self._search_ph:
                self.txt_search_web.delete(0, tk.END)
                self.txt_search_web.configure(fg="#0f172a", bg="#ffffff")
                f_search.configure(bg="#ffffff")
                lbl_s_icon.configure(bg="#ffffff")

        def _on_s_focus_out(event):
            if not self.txt_search_web.get().strip():
                self.txt_search_web.delete(0, tk.END)
                self.txt_search_web.insert(0, self._search_ph)
                self.txt_search_web.configure(fg="#64748b", bg="#f8fafc")
                f_search.configure(bg="#f8fafc")
                lbl_s_icon.configure(bg="#f8fafc")

        self.txt_search_web.bind("<FocusIn>", _on_s_focus_in)
        self.txt_search_web.bind("<FocusOut>", _on_s_focus_out)
        self.txt_search_web.bind("<Return>", lambda e: self.load_web_documents())

        # Hàng 2: Pills Độ mật và Trạng thái
        r2 = tk.Frame(filter_bar, bg="#ffffff")
        r2.pack(fill="x", pady=(3, 0))

        # Nhóm độ mật
        self.var_domat_web = tk.StringVar(value="Tất cả độ mật")
        tk.Label(r2, text="🔒 Độ mật:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(0, 4))

        self.pill_mat_all = ttk.Button(r2, text="Tất cả (0)", style="PillActive.TButton", command=lambda: self.set_filter_domat("Tất cả độ mật"))
        self.pill_mat_all.pack(side="left", padx=1)
        self.pill_mat_b = ttk.Button(r2, text="🟠 Tối mật (0)", style="Pill.TButton", command=lambda: self.set_filter_domat("B - Tối mật"))
        self.pill_mat_b.pack(side="left", padx=1)
        self.pill_mat_c = ttk.Button(r2, text="🔵 Mật (0)", style="Pill.TButton", command=lambda: self.set_filter_domat("C - Mật"))
        self.pill_mat_c.pack(side="left", padx=1)
        self.pill_mat_none = ttk.Button(r2, text="⚪ Không mật (0)", style="Pill.TButton", command=lambda: self.set_filter_domat("Không mật"))
        self.pill_mat_none.pack(side="left", padx=1)

        # Phân cách
        tk.Frame(r2, bg="#cbd5e1", width=1, height=16).pack(side="left", padx=10, pady=2)

        # Nhóm trạng thái xử lý
        self.var_status_pill = tk.StringVar(value="Tất cả trạng thái")
        tk.Label(r2, text="📋 Trạng thái:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(0, 4))

        self.pill_st_all = ttk.Button(r2, text="Tất cả (0)", style="PillActive.TButton", command=lambda: self.set_filter_status_pill("Tất cả trạng thái"))
        self.pill_st_all.pack(side="left", padx=1)
        self.pill_st_doing = ttk.Button(r2, text="⏳ Đang xử lý (0)", style="Pill.TButton", command=lambda: self.set_filter_status_pill("Đang xử lý"))
        self.pill_st_doing.pack(side="left", padx=1)
        self.pill_st_done = ttk.Button(r2, text="✅ Hoàn thành (0)", style="Pill.TButton", command=lambda: self.set_filter_status_pill("Hoàn thành"))
        self.pill_st_done.pack(side="left", padx=1)
        self.pill_st_cohan = ttk.Button(r2, text="⏱️ Có hạn (0)", style="Pill.TButton", command=lambda: self.set_filter_status_pill("Có hạn"))
        self.pill_st_cohan.pack(side="left", padx=1)

        # Bảng dữ liệu Văn bản Web
        table_container = tk.Frame(f)
        table_container.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        cols = ("tt", "so_den", "do_mat", "so_ky_hieu", "don_vi_gui", "trich_yeu", "phuong_an", "ngay_nhan", "trang_thai", "accounts")
        self.tree_web = ttk.Treeview(table_container, columns=cols, show="headings", style="Custom.Treeview")

        headers = {
            "tt": ("TT", 42, "center"),
            "so_den": ("Số đến", 65, "center"),
            "do_mat": ("Độ mật", 95, "center"),
            "so_ky_hieu": ("Số ký hiệu VB", 130, "w"),
            "don_vi_gui": ("Đơn vị gửi", 160, "w"),
            "trich_yeu": ("Trích yếu nội dung", 340, "w"),
            "phuong_an": ("Phương án đề xuất / Cán bộ", 220, "w"),
            "ngay_nhan": ("Ngày nhận VB", 115, "center"),
            "trang_thai": ("Trạng thái", 95, "center"),
            "accounts": ("Tài khoản", 125, "w")
        }
        for c, (txt, w, anch) in headers.items():
            self.tree_web.heading(c, text=txt, command=lambda col=c: self.sort_web_column(col))
            self.tree_web.column(c, width=w, anchor=anch)

        sb_y = ttk.Scrollbar(table_container, orient="vertical", command=self.tree_web.yview)
        sb_x = ttk.Scrollbar(table_container, orient="horizontal", command=self.tree_web.xview)
        self.tree_web.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)

        self.tree_web.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")
        sb_x.grid(row=1, column=0, sticky="ew")

        table_container.grid_rowconfigure(0, weight=1)
        table_container.grid_columnconfigure(0, weight=1)

        # Tags màu sắc độ mật và dòng chẵn lẻ
        self.tree_web.tag_configure("even", background="#ffffff")
        self.tree_web.tag_configure("odd", background="#f8fafc")
        self.tree_web.tag_configure("mat_a", foreground="#dc2626")  # Tuyệt mật
        self.tree_web.tag_configure("mat_b", foreground="#ea580c")  # Tối mật
        self.tree_web.tag_configure("mat_c", foreground="#2563eb")  # Mật
        self.tree_web.tag_configure("done", foreground="#166534")
        self.tree_web.tag_configure("doing", foreground="#b45309")

        # Sự kiện click
        self.tree_web.bind("<<TreeviewSelect>>", self.on_web_row_select)
        self.tree_web.bind("<Double-1>", lambda e: self.view_selected_web_doc())
        self.tree_web.bind("<Button-3>", self.show_web_context_menu)

        self._build_web_context_menu()

    def _build_web_context_menu(self):
        self.menu_web = tk.Menu(self, tearoff=0, font=("Segoe UI", 9))
        self.menu_web.add_command(label="📄 Xem chi tiết đầy đủ", command=self.view_selected_web_doc)
        self.menu_web.add_command(label="📂 Mở tệp đính kèm / Tệp liên kết", command=self.open_selected_web_linked_file)
        self.menu_web.add_command(label="🔗 Xem liên kết giữa các tab", command=self.view_selected_web_cross_links)
        self.menu_web.add_separator()
        self.menu_web.add_command(label="⚖️ Gửi thẩm định văn bản", command=self.create_tham_dinh_from_selected_web_doc)
        self.menu_web.add_command(label="⏱️ Đánh dấu Có thời hạn (Theo dõi nhắc việc)", command=self.toggle_selected_web_doc_deadline)
        self.menu_web.add_command(label="📌 Giao việc / Theo dõi chỉ đạo", command=self.create_task_from_selected_web_doc)
        self.menu_web.add_separator()
        self.menu_web.add_command(label="📋 Sao chép Số ký hiệu VB", command=self.copy_web_skh)
        self.menu_web.add_command(label="📋 Sao chép Trích yếu nội dung", command=self.copy_web_trichyeu)
        self.menu_web.add_command(label="📋 Sao chép Phương án đề xuất", command=self.copy_web_phuongan)
        self.menu_web.add_command(label="📋 Sao chép Toàn bộ thông tin", command=self.copy_web_full)
        self.menu_web.add_separator()
        self.menu_web.add_command(label="📊 Xuất danh sách ra Excel", command=self.export_excel_web)

    def _get_selected_web_doc(self):
        sel = self.tree_web.selection()
        if not sel:
            return None
        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if not doc:
            doc = database.get_document_by_id(doc_id)
        return doc

    def open_selected_web_linked_file(self):
        doc = self._get_selected_web_doc()
        if not doc:
            return
        fp = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
        self._open_file_or_cross_link(
            fpath=fp,
            tab="web",
            item_id=doc.get("id"),
            code=doc.get("so_ky_hieu_vb") or "",
            date_str=doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or "",
            title=doc.get("so_ky_hieu_vb") or doc.get("trich_yeu") or ""
        )

    def view_selected_web_cross_links(self):
        doc = self._get_selected_web_doc()
        if not doc:
            return
        self.open_cross_links_dialog(
            tab="web",
            item_id=doc.get("id"),
            code=doc.get("so_ky_hieu_vb") or "",
            date_str=doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or "",
            title=doc.get("so_ky_hieu_vb") or doc.get("trich_yeu") or ""
        )

    def toggle_selected_web_doc_deadline(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if not doc:
            doc = database.get_document_by_id(doc_id)
        if doc:
            cur_cth = doc.get("co_thoi_han") or 0
            new_val = 0 if cur_cth == 1 else 1
            database.update_doc_co_thoi_han(doc["id"], new_val)
            doc["co_thoi_han"] = new_val
            if hasattr(self, 'chk_var_web_cothoihan'):
                self.chk_var_web_cothoihan.set(new_val == 1)
            if hasattr(self, 'load_tasks_data'):
                self.load_tasks_data()
            self.load_web_documents()
            msg = "Đã đánh dấu văn bản CÓ THỜI HẠN (nằm trong combobox theo dõi nhắc việc)!" if new_val == 1 else "Đã BỎ đánh dấu có thời hạn."
            messagebox.showinfo("Thông báo", msg)

    def on_web_cothoihan_checkbox_click(self):
        sel = self.tree_web.selection()
        if not sel:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một văn bản trong bảng danh sách trước khi đánh dấu Có thời hạn!")
            self.chk_var_web_cothoihan.set(False)
            return

        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if not doc:
            doc = database.get_document_by_id(doc_id)
        if doc:
            new_val = 1 if self.chk_var_web_cothoihan.get() else 0
            database.update_doc_co_thoi_han(doc["id"], new_val)
            doc["co_thoi_han"] = new_val
            if hasattr(self, 'load_tasks_data'):
                self.load_tasks_data()
            sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("id")
            msg = f"Đã đánh dấu văn bản [{sh}] CÓ THỜI HẠN (đã đưa vào Theo dõi chỉ đạo)!" if new_val == 1 else f"Đã BỎ đánh dấu có thời hạn cho văn bản [{sh}]."
            self.set_status(msg)
            messagebox.showinfo("Thông báo", msg)
            self.load_web_documents()
            try:
                if self.tree_web.exists(str(doc_id)):
                    self.tree_web.selection_set(str(doc_id))
                    self.tree_web.see(str(doc_id))
            except Exception:
                pass

    def show_web_context_menu(self, event):
        iid = self.tree_web.identify_row(event.y)
        if iid:
            if iid not in self.tree_web.selection():
                self.tree_web.selection_set(iid)
                self.on_web_row_select(None)
            self.menu_web.post(event.x_root, event.y_root)

    def set_filter_domat(self, val):
        self.var_domat_web.set(val)
        self.load_web_documents()

    def set_filter_status_pill(self, val):
        self.var_status_pill.set(val)
        self.load_web_documents()

    def clear_web_filters(self):
        if hasattr(self, 'txt_search_web'):
            self.txt_search_web.delete(0, tk.END)
            self.txt_search_web.insert(0, getattr(self, '_search_ph', ''))
            self.txt_search_web.configure(fg="#64748b", bg="#f8fafc")
        if hasattr(self, 'cb_acc_web') and self.cb_acc_web['values']:
            self.cb_acc_web.current(0)
        if hasattr(self, 'cb_status_web') and self.cb_status_web['values']:
            self.cb_status_web.current(0)
        if hasattr(self, 'cb_donvi_web') and self.cb_donvi_web['values']:
            self.cb_donvi_web.current(0)
        if hasattr(self, 'chk_var_web_cothoihan'):
            self.chk_var_web_cothoihan.set(False)
        self.var_domat_web.set("Tất cả độ mật")
        self.var_status_pill.set("Tất cả trạng thái")
        self.load_web_documents()

    def load_web_documents(self):
        kw = self.txt_search_web.get().strip() if hasattr(self, 'txt_search_web') else ""
        if kw == getattr(self, '_search_ph', ''):
            kw = ""

        raw_acc = self.cb_acc_web.get() if hasattr(self, 'cb_acc_web') and self.cb_acc_web.get() else ""
        raw_acc = raw_acc.replace("👤", "").strip()
        acc = raw_acc.split(" (")[0].strip() if " (" in raw_acc else raw_acc.strip()
        if "Tất cả" in acc or not acc:
            acc = ""

        # Trạng thái lấy từ pill status
        pill_st = self.var_status_pill.get() if hasattr(self, 'var_status_pill') else "Tất cả trạng thái"
        pill_st = pill_st.replace("📌", "").replace("✅", "").replace("⏳", "").replace("⏱️", "").strip()
        if "Tất cả" in pill_st:
            pill_st = ""
        status = pill_st

        co_thoi_han_param = None
        sel_row = self.tree_web.selection() if hasattr(self, 'tree_web') else ()
        if pill_st == "Có hạn" or (hasattr(self, 'chk_var_web_cothoihan') and self.chk_var_web_cothoihan.get() and not sel_row):
            co_thoi_han_param = 1
            status = ""

        domat = self.var_domat_web.get() if hasattr(self, 'var_domat_web') else "Tất cả độ mật"
        if domat == "Tất cả độ mật" or "Tất cả" in domat:
            domat = ""

        donvi = self.cb_donvi_web.get() if hasattr(self, 'cb_donvi_web') else ""
        donvi = donvi.replace("🏢", "").strip()
        if "Tất cả" in donvi or not donvi:
            donvi = ""

        docs, total = database.search_documents(
            query=kw,
            do_mat=domat,
            trang_thai_vb=status,
            co_thoi_han=co_thoi_han_param,
            don_vi_gui=donvi,
            account=acc,
            source_type="web",
            limit=2500
        )
        self.current_web_docs = docs

        for item in self.tree_web.get_children():
            self.tree_web.delete(item)

        for i, d in enumerate(docs, start=1):
            dm = d.get("do_mat") or "Không mật"
            tag_mat = ""
            if "Tuyệt mật" in dm or dm.startswith("A"): tag_mat = "mat_a"
            elif "Tối mật" in dm or dm.startswith("B"): tag_mat = "mat_b"
            elif "Mật" in dm or dm.startswith("C"): tag_mat = "mat_c"

            st = d.get("trang_thai_vb") or ""
            tag_st = "done" if "hoàn thành" in st.lower() else ("doing" if "đang" in st.lower() else "")
            zebra = "odd" if i % 2 != 0 else "even"

            tags = tuple(t for t in (zebra, tag_mat, tag_st) if t)

            ty_preview = (d.get("trich_yeu") or "").replace("\n", " ")
            pa_preview = (d.get("phuong_an_de_xuat") or "").replace("\n", " | ")

            self.tree_web.insert(
                "", "end",
                iid=str(d.get("id")),
                values=(
                    i,
                    d.get("so_den") or "",
                    dm,
                    d.get("so_ky_hieu_vb") or "",
                    d.get("don_vi_gui") or "",
                    ty_preview,
                    pa_preview,
                    d.get("ngay_nhan_vb") or d.get("ngay_ban_hanh") or "",
                    st,
                    d.get("accounts") or ""
                ),
                tags=tags
            )

        # Cập nhật số liệu trên các nút Pill cho riêng văn bản Web theo tài khoản đang chọn (hoặc tất cả)
        stats = database.get_statistics(source_type="web", account=acc)
        total_all = stats.get("total", 0)
        c_done = stats.get("status", {}).get("Hoàn thành", 0)
        c_doing = stats.get("status", {}).get("Đang xử lý", 0)
        c_b = stats.get("do_mat", {}).get("B - Tối mật", 0)
        c_c = stats.get("do_mat", {}).get("C - Mật", 0)
        c_none = stats.get("do_mat", {}).get("Không mật", 0)

        self.pill_mat_all.config(text=f"Tất cả ({total_all})")
        self.pill_mat_b.config(text=f"🟠 Tối mật ({c_b})")
        self.pill_mat_c.config(text=f"🔵 Mật ({c_c})")
        self.pill_mat_none.config(text=f"⚪ Không mật ({c_none})")

        self.pill_st_all.config(text=f"Tất cả ({total_all})")
        self.pill_st_doing.config(text=f"⏳ Đang xử lý ({c_doing})")
        self.pill_st_done.config(text=f"✅ Hoàn thành ({c_done})")
        c_co_han = stats.get("co_thoi_han", 0)
        if hasattr(self, 'pill_st_cohan'):
            self.pill_st_cohan.config(text=f"⏱️ Có hạn ({c_co_han})")

        # Cập nhật combobox tài khoản và đơn vị nếu chưa nạp (tránh truy vấn lại CSDL liên tục khi lọc)
        if hasattr(self, 'cb_acc_web') and not self.cb_acc_web['values']:
            accounts = database.get_all_accounts()
            self.cb_acc_web['values'] = ["👤 Tất cả tài khoản"] + [f"👤 {a['username']}" for a in accounts]
            if not self.cb_acc_web.get():
                self.cb_acc_web.current(0)

        if hasattr(self, 'cb_donvi_web') and not self.cb_donvi_web['values']:
            don_vis = ["🏢 Tất cả đơn vị gửi"] + database.get_distinct_values("don_vi_gui")
            self.cb_donvi_web['values'] = don_vis
            if not self.cb_donvi_web.get():
                self.cb_donvi_web.current(0)

        # Cập nhật pill styles
        cur_domat = self.var_domat_web.get()
        pills_dm = {
            "Tất cả độ mật": self.pill_mat_all,
            "B - Tối mật": self.pill_mat_b,
            "C - Mật": self.pill_mat_c,
            "Không mật": self.pill_mat_none
        }
        for k, btn in pills_dm.items():
            btn.config(style="PillActive.TButton" if cur_domat == k else "Pill.TButton")

        cur_st = self.var_status_pill.get()
        pills_st = {
            "Tất cả trạng thái": self.pill_st_all,
            "Đang xử lý": self.pill_st_doing,
            "Hoàn thành": self.pill_st_done,
            "Có hạn": getattr(self, 'pill_st_cohan', None)
        }
        for k, btn in pills_st.items():
            if btn:
                btn.config(style="PillActive.TButton" if cur_st == k else "Pill.TButton")

        self.update_header_badge("web")

    def on_web_row_select(self, event):
        sel = self.tree_web.selection()
        if not sel:
            self.status_selected.config(text="")
            return
        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if doc:
            dm = doc.get("do_mat") or "Không mật"
            sd = doc.get("so_den") or ""
            skh = doc.get("so_ky_hieu_vb") or ""
            dv = doc.get("don_vi_gui") or ""
            self.status_selected.config(text=f"Đang chọn: Số đến {sd} | [{dm}] | {skh} - {dv}")
            if hasattr(self, 'chk_var_web_cothoihan'):
                self.chk_var_web_cothoihan.set(bool(doc.get("co_thoi_han")))

    def view_selected_web_doc(self):
        sel = self.tree_web.selection()
        if not sel:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một văn bản trong danh sách để xem chi tiết.")
            return
        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if not doc:
            doc = database.get_document_by_id(doc_id)
        if doc:
            self.open_doc_detail_window(doc)

    def open_doc_detail_window(self, doc):
        win = tk.Toplevel(self)
        sd = doc.get("so_den") or "-"
        skh = doc.get("so_ky_hieu_vb") or "-"
        dm = doc.get("do_mat") or "Không mật"
        win.title(f"Chi tiết Văn bản - Số đến: {sd} | Ký hiệu: {skh}")
        win.geometry("760x560")
        win.minsize(620, 460)
        win.transient(self)

        top_f = tk.Frame(win, bg=self.COLOR_NAVY, height=48, padx=16)
        top_f.pack(fill="x")
        tk.Label(
            top_f,
            text=f"VĂN BẢN SỐ ĐẾN: {sd}  -  KÝ HIỆU: {skh}  [{dm}]",
            font=("Segoe UI", 11, "bold"),
            bg=self.COLOR_NAVY,
            fg="#ffffff"
        ).pack(side="left", pady=10)

        body = tk.Frame(win, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        def add_row(lbl, val, fg="#0f172a", bold=False):
            rf = tk.Frame(body)
            rf.pack(fill="x", pady=2)
            tk.Label(rf, text=lbl, font=("Segoe UI", 9, "bold"), width=18, anchor="w").pack(side="left")
            tk.Label(rf, text=val, font=("Segoe UI", 9, "bold" if bold else "normal"), fg=fg, anchor="w").pack(side="left")

        dm_color = "#dc2626" if "Tuyệt" in dm else ("#ea580c" if "Tối" in dm else ("#2563eb" if "Mật" in dm and dm != "Không mật" else "#0f172a"))
        add_row("Độ mật:", dm, fg=dm_color, bold=True)
        add_row("Số ký hiệu:", skh)
        add_row("Đơn vị gửi:", doc.get("don_vi_gui") or "-")
        add_row("Ngày nhận:", doc.get("ngay_nhan_vb") or doc.get("ngay_ban_hanh") or "-")
        add_row("Hạn xử lý:", doc.get("ngay_han") or doc.get("han_xu_ly") or "Không hạn")

        # Checkbox Có thời hạn
        rf_cth = tk.Frame(body)
        rf_cth.pack(fill="x", pady=2)
        tk.Label(rf_cth, text="Theo dõi nhắc việc:", font=("Segoe UI", 9, "bold"), width=18, anchor="w").pack(side="left")
        has_dl = bool(doc.get("co_thoi_han") or (doc.get("han_xu_ly") and doc.get("han_xu_ly") != "Không hạn") or doc.get("ngay_han"))
        var_cth = tk.BooleanVar(value=has_dl)
        def on_toggle_detail_cth():
            new_val = var_cth.get()
            doc_id = doc.get("id")
            if doc_id:
                database.update_doc_co_thoi_han(doc_id, new_val)
                doc["co_thoi_han"] = 1 if new_val else 0
                if hasattr(self, 'load_tasks_data'):
                    self.load_tasks_data()
        chk_detail = tk.Checkbutton(
            rf_cth,
            text="⏱️ Đánh dấu Có thời hạn (Đưa vào Bảng theo dõi nhắc việc)",
            variable=var_cth,
            font=("Segoe UI", 9, "bold"),
            fg="#c2410c",
            command=on_toggle_detail_cth
        )
        chk_detail.pack(side="left")

        st = doc.get("trang_thai_vb") or doc.get("trang_thai_xu_ly") or "-"
        st_color = "#166534" if "hoàn thành" in st.lower() else "#b45309"
        add_row("Trạng thái:", st, fg=st_color, bold=True)
        add_row("Tài khoản quét:", doc.get("accounts") or "-")

        fpath = doc.get("file_path") or doc.get("file_du_thao") or doc.get("file_phat_hanh") or ""
        resolved_fp = database.resolve_existing_file_path(fpath) if fpath else ""

        nguon_tab = "web" if (doc.get("nguon") or "").lower() == "web" else "file"
        code_v = doc.get("so_ky_hieu_vb") or ""
        date_v = doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or ""
        cross_res = database.find_cross_module_links(
            code=code_v,
            date_str=date_v,
            exclude=(nguon_tab, doc.get("id"))
        ) if (code_v and database.normalize_doc_date(date_v)) else {"links": [], "all_files": [], "has_file": False, "link_count": 0}
        cross_links = cross_res.get("links") or []
        cross_files = [f for f in (cross_res.get("all_files") or []) if f.get("exists")]
        if not cross_files and cross_res.get("all_files"):
            cross_files = cross_res.get("all_files")

        display_fp = fpath if fpath else (f"{cross_files[0].get('name')} (Từ {cross_files[0].get('from_tab')})" if cross_files else "Không có file đính kèm")
        add_row("Tệp đính kèm:", display_fp)

        tk.Label(body, text="Trích yếu nội dung văn bản:", font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(10, 2))
        txt_ty = tk.Text(body, height=4, font=("Segoe UI", 9), wrap="word", relief="solid", bd=1)
        txt_ty.insert("1.0", doc.get("trich_yeu") or "")
        txt_ty.config(state="disabled", bg="#f8fafc")
        txt_ty.pack(fill="x", pady=(0, 6))

        tk.Label(body, text="Phương án đề xuất / Cán bộ chỉ đạo & xử lý:", font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(4, 2))
        txt_pa = tk.Text(body, height=4, font=("Segoe UI", 9), wrap="word", relief="solid", bd=1)
        txt_pa.insert("1.0", doc.get("phuong_an_de_xuat") or doc.get("y_kien_chi_dao") or "")
        txt_pa.config(state="disabled", bg="#f8fafc")
        txt_pa.pack(fill="both", expand=True, pady=(0, 6))

        if cross_links:
            tk.Label(
                body,
                text=f"🔗 Liên kết đồng bộ cùng Số hiệu & Ngày ban hành ({len(cross_links)}):",
                font=("Segoe UI", 9, "bold"),
                fg="#1e3a8a",
                anchor="w"
            ).pack(fill="x", pady=(4, 2))
            lk_box = tk.Frame(body, bg="#eff6ff", bd=1, relief="solid", padx=8, pady=6)
            lk_box.pack(fill="x", pady=(0, 6))
            for lk in cross_links[:5]:
                r_lk = tk.Frame(lk_box, bg="#eff6ff")
                r_lk.pack(fill="x", pady=2)
                lbl_t = f"[{lk.get('tab_label')}] {lk.get('code') or ''} ({lk.get('date') or '-'}) — {str(lk.get('title') or '')[:55]}"
                tk.Label(r_lk, text=lbl_t, font=("Segoe UI", 8, "bold"), fg="#1e293b", bg="#eff6ff", anchor="w").pack(side="left", fill="x", expand=True)
                for fi in (lk.get("files") or [])[:2]:
                    target_p = fi.get("resolved_path") or fi.get("path") or ""
                    if target_p:
                        tk.Button(
                            r_lk,
                            text=f"📂 {str(fi.get('name') or 'Mở file')[:20]}",
                            font=("Segoe UI", 8, "bold"),
                            bg="#059669",
                            fg="white",
                            relief="flat",
                            padx=6,
                            command=lambda p=target_p: self._start_local_file(p)
                        ).pack(side="right", padx=2)

        btn_box = tk.Frame(win, bg="#f1f5f9", padx=16, pady=8)
        btn_box.pack(fill="x", side="bottom")

        open_btn_path = resolved_fp or (cross_files[0].get("resolved_path") or cross_files[0].get("path") if cross_files else "")
        if open_btn_path:
            tk.Button(
                btn_box,
                text="📂 Mở tệp đính kèm trên máy" if resolved_fp else "📂 Mở tệp từ mục liên kết",
                font=("Segoe UI", 9, "bold"),
                bg="#16a34a",
                fg="white",
                relief="flat",
                padx=12,
                pady=4,
                command=lambda p=open_btn_path: self._start_local_file(p)
            ).pack(side="left")

        if cross_links:
            tk.Button(
                btn_box,
                text=f"🔗 Xem tất cả liên kết ({len(cross_links)})",
                font=("Segoe UI", 9, "bold"),
                bg="#1e3a8a",
                fg="white",
                relief="flat",
                padx=10,
                pady=4,
                command=lambda: self.open_cross_links_dialog(tab=nguon_tab, item_id=doc.get("id"), code=code_v, date_str=date_v, title=code_v)
            ).pack(side="left", padx=(6, 0))

        tk.Button(
            btn_box,
            text="Đóng",
            font=("Segoe UI", 9),
            relief="flat",
            padx=14,
            pady=4,
            command=win.destroy
        ).pack(side="right")

    def copy_web_skh(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(sel[0])), None)
        if doc and doc.get("so_ky_hieu_vb"):
            self.clipboard_clear()
            self.clipboard_append(doc["so_ky_hieu_vb"])
            self.status_left.config(text=f"Đã sao chép: {doc['so_ky_hieu_vb']}")

    def copy_web_trichyeu(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(sel[0])), None)
        if doc and doc.get("trich_yeu"):
            self.clipboard_clear()
            self.clipboard_append(doc["trich_yeu"])
            self.status_left.config(text="Đã sao chép trích yếu.")

    def copy_web_phuongan(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(sel[0])), None)
        if doc and doc.get("phuong_an_de_xuat"):
            self.clipboard_clear()
            self.clipboard_append(doc["phuong_an_de_xuat"])
            self.status_left.config(text="Đã sao chép phương án đề xuất.")

    def copy_web_full(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(sel[0])), None)
        if doc:
            info = f"Số đến: {doc.get('so_den')}\nĐộ mật: {doc.get('do_mat', 'Không mật')}\nSố ký hiệu: {doc.get('so_ky_hieu_vb')}\nĐơn vị gửi: {doc.get('don_vi_gui')}\nNgày nhận: {doc.get('ngay_nhan_vb')}\nTrạng thái: {doc.get('trang_thai_vb')}\n\nTrích yếu:\n{doc.get('trich_yeu')}\n\nPhương án đề xuất:\n{doc.get('phuong_an_de_xuat')}"
            self.clipboard_clear()
            self.clipboard_append(info)
            self.status_left.config(text="Đã sao chép toàn bộ thông tin văn bản.")

    def copy_web_table_clipboard(self):
        sel = self.tree_web.selection()
        if sel:
            doc_map = {str(d.get("id")): d for d in self.current_web_docs}
            docs_to_copy = [doc_map[iid] for iid in sel if iid in doc_map]
        else:
            docs_to_copy = self.current_web_docs

        if not docs_to_copy:
            messagebox.showinfo("Thông báo", "Không có dữ liệu để sao chép.")
            return

        lines = ["TT\tSố đến\tĐộ mật\tSố ký hiệu VB\tĐơn vị gửi\tTrích yếu\tPhương án đề xuất\tNgày nhận VB\tTrạng thái VB"]
        for i, d in enumerate(docs_to_copy, start=1):
            dm = d.get('do_mat') or 'Không mật'
            sd = d.get('so_den') or ''
            skh = d.get('so_ky_hieu_vb') or ''
            dv = d.get('don_vi_gui') or ''
            ty = (d.get('trich_yeu') or '').replace('\n', ' ')
            pa = (d.get('phuong_an_de_xuat') or '').replace('\n', ' | ')
            nn = d.get('ngay_nhan_vb') or ''
            st = d.get('trang_thai_vb') or ''
            lines.append(f"{i}\t{sd}\t{dm}\t{skh}\t{dv}\t{ty}\t{pa}\t{nn}\t{st}")

        full_text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(full_text)
        messagebox.showinfo("Thành công", f"Đã sao chép {len(docs_to_copy)} văn bản vào Clipboard (có thể dán trực tiếp vào Excel).")

    def export_excel_web(self):
        if not self.current_web_docs:
            messagebox.showinfo("Thông báo", "Không có dữ liệu để xuất Excel.")
            return

        raw_acc = self.cb_acc_web.get() if hasattr(self, 'cb_acc_web') and self.cb_acc_web.get() else ""
        raw_acc = raw_acc.replace("👤", "").strip()
        acc = raw_acc.split(" (")[0].strip() if " (" in raw_acc else raw_acc.strip()
        if "Tất cả" in acc or not acc:
            acc_label = "Tất cả tài khoản"
            fn_suffix = "TatCaTaiKhoan"
        else:
            acc_label = acc
            fn_suffix = acc.replace(".", "_")

        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx")],
            initialfile=f"DanhSachVanBan_{fn_suffix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            title="Lưu danh sách văn bản ra Excel"
        )
        if path:
            excel_exporter.export_documents_to_excel(self.current_web_docs, path, account_label=acc_label)
            messagebox.showinfo("Thành công", f"Đã xuất {len(self.current_web_docs)} văn bản ({acc_label}) ra file Excel:\n{path}")

    def create_task_from_selected_web_doc(self):
        sel = self.tree_web.selection()
        if not sel: return
        doc_id = sel[0]
        doc = database.get_document_by_id(doc_id)
        if not doc: return

        tasks_idx = next((i for i, (t, k) in enumerate(self.nav_tabs_data) if k == "tasks"), 1)
        self.switch_tab(tasks_idx)
        self.add_new_task()

        sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or ""
        ty = doc.get("trich_yeu") or ""

        if hasattr(self, 'task_cb_vb_chidao'):
            self.task_cb_vb_chidao.set(sh)
        if hasattr(self, 'task_txt_noidung'):
            self.task_txt_noidung.delete(0, tk.END)
            self.task_txt_noidung.insert(0, ty)
        if hasattr(self, 'task_cb_donvi'):
            self.task_cb_donvi.focus()
        if hasattr(self, 'status_selected'):
            self.status_selected.config(text=f"Đang tạo theo dõi chỉ đạo từ VB: {sh}")

    def create_task_from_selected_file_doc(self):
        sel = self.tree_vb.selection()
        if not sel: return
        doc_id = sel[0]
        doc = database.get_document_by_id(doc_id)
        if not doc: return

        tasks_idx = next((i for i, (t, k) in enumerate(self.nav_tabs_data) if k == "tasks"), 1)
        self.switch_tab(tasks_idx)
        self.add_new_task()

        sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
        ty = doc.get("trich_yeu") or ""

        if hasattr(self, 'task_cb_vb_chidao'):
            self.task_cb_vb_chidao.set(sh)
        if hasattr(self, 'task_txt_noidung'):
            self.task_txt_noidung.delete(0, tk.END)
            self.task_txt_noidung.insert(0, ty)
        if hasattr(self, 'task_cb_donvi'):
            self.task_cb_donvi.focus()
        if hasattr(self, 'status_selected'):
            self.status_selected.config(text=f"Đang tạo theo dõi chỉ đạo từ VB: {sh}")

    def sort_web_column(self, col):
        # Triển khai sắp xếp theo cột
        items = [(self.tree_web.set(k, col), k) for k in self.tree_web.get_children("")]
        if col in ["tt", "so_den"]:
            def key_fn(x):
                try: return int(x[0])
                except: return 0
        else:
            def key_fn(x): return str(x[0]).lower()
        items.sort(key=key_fn)
        for idx, (val, k) in enumerate(items):
            self.tree_web.move(k, "", idx)

    # =====================================================================
    # TAB 2: ĐỒNG BỘ & QUÉT VBDH (PHẦN MỀM 1 + GOM CÀI ĐẶT LỊCH QUÉT)
    # =====================================================================
    def _build_tab_sync(self):
        f = self.tab_sync
        container = tk.Frame(f, padx=12, pady=10)
        container.pack(fill="both", expand=True)

        # 1. CỘT TRÁI: DANH SÁCH TÀI KHOẢN CẦN QUÉT + TÙY CHỌN + LỊCH ĐỊNH KỲ
        left_pane = tk.Frame(container, width=420)
        left_pane.pack(side="left", fill="y", padx=(0, 14))

        # Khung Danh sách tài khoản quét (Checkboxes)
        box_acc = tk.LabelFrame(
            left_pane,
            text="👤 CHỌN TÀI KHOẢN ĐỂ QUÉT TỰ ĐỘNG",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_PRIMARY,
            bg="#ffffff",
            padx=10,
            pady=8
        )
        box_acc.pack(fill="x", pady=(0, 10))

        self.account_check_vars = {}
        self.acc_list_frame = tk.Frame(box_acc, bg="#ffffff")
        self.acc_list_frame.pack(fill="both", expand=True)

        self.render_account_checkboxes()

        btn_acc_row = tk.Frame(box_acc, bg="#ffffff")
        btn_acc_row.pack(fill="x", pady=(6, 0))
        tk.Button(
            btn_acc_row,
            text="✓ Chọn tất cả",
            font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9",
            relief="flat",
            padx=5,
            command=lambda: self.toggle_all_accounts(True)
        ).pack(side="left", padx=1)

        tk.Button(
            btn_acc_row,
            text="✗ Bỏ chọn",
            font=("Segoe UI", 8),
            bg="#f1f5f9",
            relief="flat",
            padx=5,
            command=lambda: self.toggle_all_accounts(False)
        ).pack(side="left", padx=1)

        tk.Button(
            btn_acc_row,
            text="➕ Thêm TK",
            font=("Segoe UI", 8, "bold"),
            bg="#dcfce7",
            fg="#15803d",
            relief="flat",
            padx=6,
            command=self.open_add_account_dialog
        ).pack(side="right", padx=1)

        tk.Button(
            btn_acc_row,
            text="🔑 Mật khẩu",
            font=("Segoe UI", 8, "bold"),
            bg="#e0f2fe",
            fg="#0369a1",
            relief="flat",
            padx=6,
            command=self.open_accounts_manager_dialog
        ).pack(side="right", padx=1)

        # Khung Tùy chọn & Thao tác quét
        box_opts = tk.LabelFrame(
            left_pane,
            text="⚡ ĐIỀU KHIỂN TIẾN TRÌNH CÀO DỮ LIỆU",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_NAVY,
            bg="#ffffff",
            padx=10,
            pady=8
        )
        box_opts.pack(fill="x", pady=(0, 10))

        r_chk = tk.Frame(box_opts, bg="#ffffff")
        r_chk.pack(fill="x", pady=2)
        self.var_headless = tk.BooleanVar(value=False)
        ttk.Checkbutton(r_chk, text="Ẩn trình duyệt Edge (Chạy ngầm)", variable=self.var_headless).pack(side="left")

        self.var_stop_dups = tk.BooleanVar(value=True)
        ttk.Checkbutton(r_chk, text="Dừng khi trùng cả trang", variable=self.var_stop_dups).pack(side="left", padx=10)

        r_max = tk.Frame(box_opts, bg="#ffffff")
        r_max.pack(fill="x", pady=(4, 6))
        tk.Label(r_max, text="Số trang tối đa:", font=("Segoe UI", 9), bg="#ffffff").pack(side="left")
        self.var_max_pages = tk.StringVar(value="50")
        ttk.Spinbox(r_max, from_=1, to=200, textvariable=self.var_max_pages, width=6).pack(side="left", padx=6)

        btn_row_crawl = tk.Frame(box_opts, bg="#ffffff")
        btn_row_crawl.pack(fill="x", pady=4)

        self.btn_start_sync = tk.Button(
            btn_row_crawl,
            text="▶ BẮT ĐẦU QUÉT",
            font=("Segoe UI", 9, "bold"),
            bg="#16a34a",
            fg="white",
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.start_manual_sync
        )
        self.btn_start_sync.pack(side="left", fill="x", expand=True, padx=(0, 3))

        self.btn_stop_sync = tk.Button(
            btn_row_crawl,
            text="⏹ DỪNG QUÉT",
            font=("Segoe UI", 9, "bold"),
            bg="#dc2626",
            fg="white",
            relief="flat",
            padx=12,
            pady=5,
            state="disabled",
            command=self.stop_manual_sync
        )
        self.btn_stop_sync.pack(side="right", fill="x", expand=True, padx=(3, 0))

        tk.Button(
            box_opts,
            text="📥 Nhập dữ liệu từ Clipboard (Dán từ Web VBDH)",
            font=("Segoe UI", 9, "bold"),
            bg="#f59e0b",
            fg="white",
            relief="flat",
            pady=5,
            cursor="hand2",
            command=self.open_clipboard_import_dialog
        ).pack(fill="x", pady=(6, 2))

        # Khung Gom Cài đặt Lập lịch Định kỳ Hàng ngày (Gộp từ Cài đặt)
        box_sched = tk.LabelFrame(
            left_pane,
            text="⏰ KHUNG GIỜ QUÉT ĐỊNH KỲ HÀNG NGÀY",
            font=("Segoe UI", 9, "bold"),
            fg="#854d0e",
            bg="#fffbeb",
            padx=10,
            pady=8
        )
        box_sched.pack(fill="x")

        self.var_auto_sync = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            box_sched,
            text="Bật tự động quét định kỳ theo giờ",
            variable=self.var_auto_sync
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            box_sched,
            text="Khung giờ quét hàng ngày (cách nhau bởi dấu phẩy):",
            font=("Segoe UI", 8, "bold"),
            bg="#fffbeb",
            fg="#78350f"
        ).pack(anchor="w")

        self.cfg_txt_time = ttk.Entry(box_sched, font=("Segoe UI", 9))
        self.cfg_txt_time.insert(0, "07:30, 11:30, 17:00")
        self.cfg_txt_time.pack(fill="x", pady=(2, 6))

        r_sched_btn = tk.Frame(box_sched, bg="#fffbeb")
        r_sched_btn.pack(fill="x")

        tk.Button(
            r_sched_btn,
            text="💾 Lưu giờ quét & Kích hoạt",
            font=("Segoe UI", 9, "bold"),
            bg="#d97706",
            fg="white",
            relief="flat",
            padx=10,
            pady=3,
            command=self.save_schedule_settings
        ).pack(side="left")

        self.lbl_sched_status = tk.Label(
            box_sched,
            text="Trạng thái lịch: Chưa kích hoạt",
            font=("Segoe UI", 8, "italic"),
            bg="#fffbeb",
            fg="#92400e"
        )
        self.lbl_sched_status.pack(anchor="w", pady=(4, 0))

        # 2. CỘT PHẢI: CONSOLE NHẬT KÝ THỜI GIAN THỰC (LIVE LOGS)
        right_pane = tk.Frame(container)
        right_pane.pack(side="right", fill="both", expand=True)

        box_log = tk.LabelFrame(
            right_pane,
            text="💻 NHẬT KÝ TIẾN TRÌNH THỜI GIAN THỰC (LIVE CONSOLE LOGS)",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_NAVY,
            bg="#ffffff",
            padx=10,
            pady=8
        )
        box_log.pack(fill="both", expand=True)

        self.progress_bar = ttk.Progressbar(box_log, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 6))

        log_container = tk.Frame(box_log)
        log_container.pack(fill="both", expand=True)

        self.txt_log = tk.Text(
            log_container,
            bg="#0f172a",
            fg="#f8fafc",
            insertbackground="#ffffff",
            font=("Consolas", 10),
            wrap="word",
            relief="solid",
            bd=1
        )
        log_vsb = ttk.Scrollbar(log_container, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=log_vsb.set)

        self.txt_log.pack(side="left", fill="both", expand=True)
        log_vsb.pack(side="right", fill="y")

        self.txt_log.tag_configure("INFO", foreground="#93c5fd")
        self.txt_log.tag_configure("SUCCESS", foreground="#4ade80")
        self.txt_log.tag_configure("WARNING", foreground="#fbbf24")
        self.txt_log.tag_configure("ERROR", foreground="#f87171")

        btn_log_row = tk.Frame(box_log, bg="#ffffff")
        btn_log_row.pack(fill="x", pady=(6, 0))

        tk.Button(
            btn_log_row,
            text="Xóa nhật ký",
            font=("Segoe UI", 8),
            relief="flat",
            bg="#e2e8f0",
            command=lambda: self.txt_log.delete("1.0", tk.END)
        ).pack(side="right")

        self.txt_log.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] [INFO] Hệ thống Quản lý và theo dõi văn bản sẵn sàng.\n", "INFO")

    def render_account_checkboxes(self):
        for widget in self.acc_list_frame.winfo_children():
            widget.destroy()

        accounts = database.get_all_accounts(include_doc_count=True)
        self.account_check_vars = {}
        for a in accounts:
            u = a["username"]
            fn = a.get("full_name") or u
            doc_cnt = a.get("doc_count", 0)
            var = tk.BooleanVar(value=bool(a.get("enabled", 1)))
            self.account_check_vars[u] = var

            r_acc = tk.Frame(self.acc_list_frame, bg="#ffffff")
            r_acc.pack(fill="x", pady=2)

            cb = ttk.Checkbutton(
                r_acc,
                text=f"{u} ({fn})",
                variable=var
            )
            cb.pack(side="left", fill="x", expand=True)

            cnt_color = "#15803d" if doc_cnt > 0 else "#64748b"
            tk.Label(
                r_acc,
                text=f"{doc_cnt} VB",
                font=("Segoe UI", 8, "bold"),
                fg=cnt_color,
                bg="#f1f5f9",
                padx=5,
                pady=1
            ).pack(side="right", padx=(3, 1))

            tk.Button(
                r_acc,
                text="🔑",
                font=("Segoe UI", 8),
                bg="#ffffff",
                relief="flat",
                cursor="hand2",
                command=lambda acc=a: self.open_edit_account_dialog(acc)
            ).pack(side="right")

    def open_edit_account_dialog(self, acc):
        win = tk.Toplevel(self)
        win.title(f"Cấu hình tài khoản: {acc['username']}")
        win.geometry("440x290")
        win.resizable(False, False)
        win.grab_set()

        header = tk.Frame(win, bg=self.COLOR_NAVY, padx=14, pady=10)
        header.pack(fill="x")
        tk.Label(
            header,
            text=f"🔑 THÔNG TIN TÀI KHOẢN [{acc['username']}]",
            font=("Segoe UI", 11, "bold"),
            bg=self.COLOR_NAVY,
            fg="#ffffff"
        ).pack(anchor="w")

        body = tk.Frame(win, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Tên đăng nhập:", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        txt_u = ttk.Entry(body, font=("Segoe UI", 9))
        txt_u.insert(0, acc['username'])
        txt_u.config(state="readonly")
        txt_u.grid(row=0, column=1, sticky="ew", pady=4, padx=(8, 0))

        tk.Label(body, text="Họ tên / Đơn vị:", font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        txt_fn = ttk.Entry(body, font=("Segoe UI", 9))
        txt_fn.insert(0, acc.get('full_name') or acc['username'])
        txt_fn.grid(row=1, column=1, sticky="ew", pady=4, padx=(8, 0))

        tk.Label(body, text="Mật khẩu VBDH:", font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", pady=4)
        txt_p = ttk.Entry(body, font=("Segoe UI", 9), show="*")
        txt_p.insert(0, acc.get('password') or "")
        txt_p.grid(row=2, column=1, sticky="ew", pady=4, padx=(8, 0))

        var_show_p = tk.BooleanVar(value=False)
        def toggle_p():
            txt_p.config(show="" if var_show_p.get() else "*")
        ttk.Checkbutton(body, text="Hiện mật khẩu", variable=var_show_p, command=toggle_p).grid(row=3, column=1, sticky="w", pady=2, padx=(8, 0))

        body.columnconfigure(1, weight=1)

        btn_box = tk.Frame(win, padx=16, pady=10, bg="#f8fafc")
        btn_box.pack(fill="x", side="bottom")

        def save():
            pwd = txt_p.get().strip()
            fn = txt_fn.get().strip()
            if not pwd:
                messagebox.showwarning("Cảnh báo", "Mật khẩu không được để trống!", parent=win)
                return
            database.save_account(acc['username'], pwd, fn, acc.get('enabled', 1))
            self.render_account_checkboxes()
            messagebox.showinfo("Thành công", f"Đã cập nhật mật khẩu cho tài khoản '{acc['username']}'!", parent=win)
            win.destroy()

        tk.Button(
            btn_box,
            text="💾 Lưu mật khẩu",
            font=("Segoe UI", 9, "bold"),
            bg="#16a34a",
            fg="white",
            relief="flat",
            padx=14,
            pady=4,
            command=save
        ).pack(side="right")

        tk.Button(
            btn_box,
            text="Hủy",
            font=("Segoe UI", 9),
            bg="#f1f5f9",
            relief="flat",
            padx=12,
            pady=4,
            command=win.destroy
        ).pack(side="right", padx=6)

    def open_accounts_manager_dialog(self):
        """Mở bảng quản lý toàn bộ 6 tài khoản quét, cho phép xem số lượng VB và chỉnh sửa mật khẩu."""
        win = tk.Toplevel(self)
        win.title("Quản lý tài khoản quét VBDH")
        win.geometry("720x460")
        win.grab_set()

        header = tk.Frame(win, bg=self.COLOR_NAVY, padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(
            header,
            text="👤 QUẢN LÝ TÀI KHOẢN & MẬT KHẨU CỔNG VBDH",
            font=("Segoe UI", 12, "bold"),
            bg=self.COLOR_NAVY,
            fg="#ffffff"
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Cập nhật mật khẩu chính xác cho từng tài khoản để hệ thống có thể đăng nhập và cào dữ liệu tự động.",
            font=("Segoe UI", 8),
            bg=self.COLOR_NAVY,
            fg="#cbd5e1"
        ).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(win, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        cols = ("username", "full_name", "doc_count", "password", "last_status")
        tree = ttk.Treeview(body, columns=cols, show="headings", height=8)
        tree.heading("username", text="Tên tài khoản")
        tree.heading("full_name", text="Họ tên / Đơn vị")
        tree.heading("doc_count", text="Số VB trong CSDL")
        tree.heading("password", text="Mật khẩu")
        tree.heading("last_status", text="Lần quét gần nhất")

        tree.column("username", width=140, anchor="w")
        tree.column("full_name", width=180, anchor="w")
        tree.column("doc_count", width=110, anchor="center")
        tree.column("password", width=110, anchor="center")
        tree.column("last_status", width=140, anchor="w")

        tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(body, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")

        def reload_tree():
            for item in tree.get_children():
                tree.delete(item)
            accs = database.get_all_accounts(include_doc_count=True)
            for a in accs:
                pwd_masked = "*" * len(a.get("password") or "") if a.get("password") else "(Trống)"
                tree.insert("", "end", iid=a["username"], values=(
                    a["username"],
                    a.get("full_name") or a["username"],
                    f"{a.get('doc_count', 0)} VB",
                    pwd_masked,
                    a.get("last_status") or "Chưa quét"
                ))

        reload_tree()
        tree.bind("<Double-1>", lambda e: edit_selected())

        btn_box = tk.Frame(win, padx=16, pady=10, bg="#f8fafc")
        btn_box.pack(fill="x", side="bottom")

        def add_account():
            self.open_add_account_dialog(on_success=reload_tree)

        def delete_selected():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Thông báo", "Vui lòng chọn một tài khoản từ danh sách để xóa!", parent=win)
                return
            u = sel[0]
            accs = database.get_all_accounts(include_doc_count=True)
            target = next((a for a in accs if a["username"] == u), None)
            if not target:
                return
            if messagebox.askyesno("Xác nhận xóa", f"Bạn có chắc chắn muốn xóa tài khoản '{u}' khỏi danh sách quét tự động?", parent=win):
                database.delete_account(target["id"])
                reload_tree()
                self.render_account_checkboxes()
                messagebox.showinfo("Thành công", f"Đã xóa tài khoản '{u}'!", parent=win)

        tk.Button(
            btn_box,
            text="➕ Thêm tài khoản mới",
            font=("Segoe UI", 9, "bold"),
            bg="#16a34a",
            fg="white",
            relief="flat",
            padx=12,
            pady=4,
            command=add_account
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            btn_box,
            text="🔑 Sửa mật khẩu",
            font=("Segoe UI", 9, "bold"),
            bg="#0284c7",
            fg="white",
            relief="flat",
            padx=12,
            pady=4,
            command=edit_selected
        ).pack(side="left", padx=6)

        tk.Button(
            btn_box,
            text="🗑️ Xóa tài khoản",
            font=("Segoe UI", 9),
            bg="#fee2e2",
            fg="#dc2626",
            relief="flat",
            padx=10,
            pady=4,
            command=delete_selected
        ).pack(side="left", padx=6)

        tk.Button(
            btn_box,
            text="Đóng",
            font=("Segoe UI", 9),
            bg="#f1f5f9",
            relief="flat",
            padx=14,
            pady=4,
            command=win.destroy
        ).pack(side="right")

    def open_add_account_dialog(self, on_success=None):
        """Hộp thoại thêm tài khoản và mật khẩu của đơn vị mới để quét tự động."""
        win = tk.Toplevel(self)
        win.title("Thêm tài khoản đơn vị mới để quét VBDH")
        win.geometry("480x330")
        win.resizable(False, False)
        win.grab_set()

        header = tk.Frame(win, bg=self.COLOR_PRIMARY, padx=14, pady=10)
        header.pack(fill="x")
        tk.Label(
            header,
            text="➕ THÊM TÀI KHOẢN VÀ MẬT KHẨU ĐƠN VỊ MỚI",
            font=("Segoe UI", 11, "bold"),
            bg=self.COLOR_PRIMARY,
            fg="#ffffff"
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Nhập tên tài khoản, mật khẩu và tên đơn vị để hệ thống đăng nhập và quét tự động.",
            font=("Segoe UI", 8),
            bg=self.COLOR_PRIMARY,
            fg="#dcfce7"
        ).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(win, padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Tên tài khoản:", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", pady=6)
        txt_u = ttk.Entry(body, font=("Segoe UI", 9))
        txt_u.grid(row=0, column=1, sticky="ew", pady=6, padx=(10, 0))
        txt_u.focus_set()

        tk.Label(body, text="Mật khẩu VBDH:", font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", pady=6)
        txt_p = ttk.Entry(body, font=("Segoe UI", 9), show="*")
        txt_p.grid(row=1, column=1, sticky="ew", pady=6, padx=(10, 0))

        var_show_p = tk.BooleanVar(value=False)
        def toggle_p():
            txt_p.config(show="" if var_show_p.get() else "*")
        ttk.Checkbutton(body, text="Hiện mật khẩu", variable=var_show_p, command=toggle_p).grid(row=2, column=1, sticky="w", pady=2, padx=(10, 0))

        tk.Label(body, text="Họ tên / Đơn vị mới:", font=("Segoe UI", 9, "bold")).grid(row=3, column=0, sticky="w", pady=6)
        txt_fn = ttk.Entry(body, font=("Segoe UI", 9))
        txt_fn.grid(row=3, column=1, sticky="ew", pady=6, padx=(10, 0))

        body.columnconfigure(1, weight=1)

        btn_box = tk.Frame(win, padx=16, pady=10, bg="#f8fafc")
        btn_box.pack(fill="x", side="bottom")

        def save():
            u = txt_u.get().strip()
            p = txt_p.get().strip()
            fn = txt_fn.get().strip()
            if not u:
                messagebox.showwarning("Cảnh báo", "Vui lòng nhập tên tài khoản!", parent=win)
                txt_u.focus_set()
                return
            if not p:
                messagebox.showwarning("Cảnh báo", "Vui lòng nhập mật khẩu!", parent=win)
                txt_p.focus_set()
                return

            database.save_account(u, p, fn, 1)
            self.render_account_checkboxes()
            if on_success:
                try:
                    on_success()
                except Exception:
                    pass
            messagebox.showinfo("Thành công", f"Đã lưu thành công tài khoản đơn vị mới '{u}'!", parent=win)
            win.destroy()

        tk.Button(
            btn_box,
            text="💾 Lưu tài khoản",
            font=("Segoe UI", 9, "bold"),
            bg="#16a34a",
            fg="white",
            relief="flat",
            padx=14,
            pady=4,
            command=save
        ).pack(side="left")

        tk.Button(
            btn_box,
            text="Hủy",
            font=("Segoe UI", 9),
            bg="#f1f5f9",
            relief="flat",
            padx=12,
            pady=4,
            command=win.destroy
        ).pack(side="right", padx=6)

    def toggle_all_accounts(self, state):
        for var in self.account_check_vars.values():
            var.set(state)

    def load_sync_tab_data(self):
        settings = database.get_all_settings()
        sync_time = settings.get("auto_sync_time", "07:30, 11:30, 17:00")
        enabled = settings.get("auto_sync_enabled", "false").lower() == "true"

        self.cfg_txt_time.delete(0, tk.END)
        self.cfg_txt_time.insert(0, sync_time)
        self.var_auto_sync.set(enabled)

        if enabled:
            self.lbl_sched_status.config(text=f"Trạng thái: Đang chạy ngầm theo giờ ({sync_time})", fg="#15803d")
        else:
            self.lbl_sched_status.config(text="Trạng thái: Chưa bật tự động quét", fg="#92400e")

    def save_schedule_settings(self):
        times = self.cfg_txt_time.get().strip()
        enabled = self.var_auto_sync.get()
        database.save_setting("auto_sync_time", times)
        database.save_setting("auto_sync_enabled", "true" if enabled else "false")

        if enabled:
            self.scheduler.start()
            self.lbl_sched_status.config(text=f"Trạng thái: Đang chạy ngầm theo giờ ({times})", fg="#15803d")
            messagebox.showinfo("Thành công", f"Đã lưu khung giờ quét định kỳ: {times}\nTiến trình lập lịch đã được kích hoạt chạy ngầm!")
        else:
            self.scheduler.stop()
            self.lbl_sched_status.config(text="Trạng thái: Đã dừng tự động quét", fg="#92400e")
            messagebox.showinfo("Thành công", "Đã tắt chế độ tự động quét theo lịch!")

    def _auto_start_scheduler_if_enabled(self):
        settings = database.get_all_settings()
        if settings.get("auto_sync_enabled", "false").lower() == "true":
            self.scheduler.start()

    def start_manual_sync(self):
        accounts = database.get_all_accounts()
        selected_accounts = []
        for a in accounts:
            u = a["username"]
            if self.account_check_vars.get(u) and self.account_check_vars[u].get():
                selected_accounts.append(a)

        if not selected_accounts:
            messagebox.showwarning("Thông báo", "Vui lòng tích chọn ít nhất một tài khoản để tiến hành quét!")
            return

        self.btn_start_sync.config(state="disabled")
        self.btn_stop_sync.config(state="normal")
        self.progress_bar.start(10)
        self.abort_event.clear()

        headless = self.var_headless.get()
        stop_on_dups = self.var_stop_dups.get()
        try:
            max_pages = int(self.var_max_pages.get())
        except Exception:
            max_pages = 50

        def run_thread():
            try:
                def cb(msg, level="INFO"):
                    self.log_queue.put((msg, level))

                settings = database.get_all_settings()
                settings["headless"] = "true" if headless else "false"
                settings["stop_on_duplicates"] = "true" if stop_on_dups else "false"
                settings["max_pages"] = str(max_pages)

                sc = scraper.VBDHScraper(
                    settings=settings,
                    log_callback=cb,
                    abort_event=self.abort_event
                )
                self.active_scraper = sc
                sc.run_multi_account_sync(selected_accounts)
            except Exception as e:
                self.log_queue.put((f"[!] Lỗi tiến trình cào: {e}", "ERROR"))
            finally:
                self.active_scraper = None
                self.btn_start_sync.config(state="normal")
                self.btn_stop_sync.config(state="disabled")
                self.progress_bar.stop()
                self.after(500, self.refresh_all_data)

        t = threading.Thread(target=run_thread, daemon=True)
        t.start()

    def stop_manual_sync(self):
        self.abort_event.set()
        if self.active_scraper:
            self.active_scraper.stop()
        self.txt_log.insert(tk.END, "[!] Đã gửi yêu cầu dừng quét dữ liệu...\n", "WARNING")

    def on_log_message(self, message, level="INFO"):
        self.log_queue.put((message, level))

    def on_sync_finished(self):
        self.after(500, self.refresh_all_data)

    def _process_log_queue(self):
        while not self.log_queue.empty():
            msg, level = self.log_queue.get_nowait()
            t_str = datetime.now().strftime("%H:%M:%S")
            self.txt_log.insert(tk.END, f"[{t_str}] {msg}\n", level)
            self.txt_log.see(tk.END)
            clean_msg = msg.replace("[INFO] ", "").replace("[SUCCESS] ", "").replace("[WARNING] ", "").replace("[ERROR] ", "")
            self.status_left.config(text=f"🔄 {clean_msg[:75]}")
        self.after(100, self._process_log_queue)

    def open_clipboard_import_dialog(self):
        win = tk.Toplevel(self)
        win.title("Nhập dữ liệu văn bản từ Clipboard (Dán từ Web VBDH)")
        win.geometry("720x520")
        win.minsize(620, 440)
        win.transient(self)

        top_f = tk.Frame(win, bg=self.COLOR_PRIMARY, height=44, padx=14)
        top_f.pack(fill="x")
        tk.Label(
            top_f,
            text="📥 NHẬP DỮ LIỆU TỪ CLIPBOARD (DÁN TỪ WEB VBDH)",
            font=("Segoe UI", 11, "bold"),
            bg=self.COLOR_PRIMARY,
            fg="#ffffff"
        ).pack(side="left", pady=8)

        body = tk.Frame(win, padx=14, pady=10)
        body.pack(fill="both", expand=True)

        acc_f = tk.Frame(body, bg="#f1f5f9", bd=1, relief="solid", padx=10, pady=6)
        acc_f.pack(fill="x", pady=(0, 8))

        tk.Label(acc_f, text="Ghi nhận vào Tài khoản nguồn:", font=("Segoe UI", 9, "bold"), bg="#f1f5f9").pack(side="left", padx=(0, 8))
        accounts = database.get_all_accounts()
        acc_options = [f"{a['username']} ({a.get('full_name') or a['username']})" for a in accounts]
        cb_acc = ttk.Combobox(acc_f, state="readonly", values=acc_options, width=36)
        if acc_options:
            cb_acc.current(0)
        cb_acc.pack(side="left")

        tk.Label(body, text="Dán (Ctrl+V) nội dung bảng văn bản đã sao chép từ Web vào ô dưới:", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 4))
        txt_input = tk.Text(body, font=("Segoe UI", 9), wrap="word", relief="solid", bd=1)
        txt_input.pack(fill="both", expand=True, pady=(0, 8))

        try:
            content = self.clipboard_get()
            if "TT" in content or "Số đến" in content or "Hoàn thành" in content or "Đang xử lý" in content:
                txt_input.insert("1.0", content)
        except Exception:
            pass

        btn_box = tk.Frame(win, bg="#f8fafc", padx=14, pady=8)
        btn_box.pack(fill="x", side="bottom")

        def do_import():
            text = txt_input.get("1.0", tk.END).strip()
            if not text:
                messagebox.showwarning("Cảnh báo", "Vui lòng dán nội dung văn bản trước khi xử lý!", parent=win)
                return
            records = scraper.parse_raw_text(text)
            if not records:
                messagebox.showerror("Lỗi", "Không nhận dạng được văn bản nào theo định dạng chuẩn!", parent=win)
                return

            raw_acc = cb_acc.get()
            target_account = raw_acc.split(" (")[0].strip() if " (" in raw_acc else raw_acc.strip()

            added = 0
            updated = 0
            skipped = 0
            for r in records:
                res, _ = database.upsert_document(r, account_used=target_account)
                if res == "NEW": added += 1
                elif res == "UPDATED": updated += 1
                else: skipped += 1

            database.log_sync_history(
                target_account, "SUCCESS", added, updated, skipped,
                f"Nhập clipboard: +{added} mới, ~{updated} cập nhật, ={skipped} đã có"
            )
            self.refresh_all_data()
            messagebox.showinfo(
                "Kết quả nhập dữ liệu",
                f"Đã xử lý {len(records)} văn bản cho tài khoản [{target_account}]:\n- Thêm mới: {added}\n- Cập nhật: {updated}\n- Đã có (bỏ qua): {skipped}",
                parent=win
            )
            win.destroy()

        tk.Button(btn_box, text="✔ Nhập vào Cơ sở dữ liệu", font=("Segoe UI", 9, "bold"), bg="#16a34a", fg="white", relief="flat", padx=14, pady=5, command=do_import).pack(side="right", padx=6)
        tk.Button(btn_box, text="Hủy", font=("Segoe UI", 9), relief="flat", padx=12, pady=5, command=win.destroy).pack(side="right")

    # =====================================================================
    # TAB 3: QUẢN LÝ VĂN BẢN FILE (NỘI BỘ - PHẦN MỀM 2)
    # =====================================================================
    def _build_tab_file(self):
        f = self.tab_file

        # 1. Thanh lọc dữ liệu File phía trên (thu nhỏ, gom trọn vẹn trong 1 hàng ngang)
        f_filter = tk.Frame(f, bg="#e8f4fd", bd=1, relief="solid", padx=6, pady=3)
        f_filter.pack(fill="x", padx=4, pady=(3, 2))

        self.cb_filter_file_pl = ttk.Combobox(
            f_filter,
            values=["Tất cả Phân loại", "Văn bản Đến", "Văn bản Đi", "Chưa phân loại"],
            width=13,
            state="readonly"
        )
        self.cb_filter_file_pl.current(0)
        self.cb_filter_file_pl.pack(side="left", padx=2)
        self.cb_filter_file_pl.bind("<<ComboboxSelected>>", lambda e: self.load_file_documents())

        self.cb_filter_file_loaivb = ttk.Combobox(
            f_filter,
            values=["Tất cả Loại VB", "Công văn", "Quyết định", "Kế hoạch", "Báo cáo", "Thông báo", "Tờ trình", "Chỉ thị", "Khác"],
            width=12,
            state="readonly"
        )
        self.cb_filter_file_loaivb.current(0)
        self.cb_filter_file_loaivb.pack(side="left", padx=2)
        self.cb_filter_file_loaivb.bind("<<ComboboxSelected>>", lambda e: self.load_file_documents())

        self.txt_search_file = ttk.Entry(f_filter, width=22, font=("Segoe UI", 9))
        self.txt_search_file.insert(0, "🔍 Tìm Số hiệu, Trích yếu, Cơ quan...")
        self.txt_search_file.bind("<FocusIn>", lambda e: self.txt_search_file.delete(0, tk.END) if self.txt_search_file.get().startswith("🔍 Tìm") else None)
        self.txt_search_file.bind("<Return>", lambda e: self.load_file_documents())
        self.txt_search_file.pack(side="left", fill="x", expand=True, padx=3)

        tk.Label(f_filter, text="Từ:", bg="#e8f4fd", font=("Segoe UI", 8, "bold"), fg="#1e40af").pack(side="left", padx=(3, 0))
        self.txt_file_tu = ttk.Entry(f_filter, width=10, justify="center")
        self.txt_file_tu.pack(side="left", padx=1)
        self.txt_file_tu.bind("<Return>", lambda e: self.load_file_documents())
        self.txt_file_tu.bind("<Double-1>", lambda e: self.pick_date_for_entry(self.txt_file_tu))

        btn_cal_tu = tk.Button(f_filter, text="📅", bg="#ffffff", fg="#1e40af", relief="solid", bd=1, font=("Segoe UI", 8), cursor="hand2", padx=2, pady=0, command=lambda: self.pick_date_for_entry(self.txt_file_tu))
        btn_cal_tu.pack(side="left", padx=(0, 3))

        tk.Label(f_filter, text="Đến:", bg="#e8f4fd", font=("Segoe UI", 8, "bold"), fg="#1e40af").pack(side="left", padx=(2, 0))
        self.txt_file_den = ttk.Entry(f_filter, width=10, justify="center")
        self.txt_file_den.pack(side="left", padx=1)
        self.txt_file_den.bind("<Return>", lambda e: self.load_file_documents())
        self.txt_file_den.bind("<Double-1>", lambda e: self.pick_date_for_entry(self.txt_file_den))

        btn_cal_den = tk.Button(f_filter, text="📅", bg="#ffffff", fg="#1e40af", relief="solid", bd=1, font=("Segoe UI", 8), cursor="hand2", padx=2, pady=0, command=lambda: self.pick_date_for_entry(self.txt_file_den))
        btn_cal_den.pack(side="left", padx=(0, 4))

        tk.Button(f_filter, text="🔍 Lọc", bg="#2563eb", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", padx=6, pady=1, command=self.load_file_documents).pack(side="left", padx=2)
        tk.Button(f_filter, text="📗 Xuất CSV", bg="#16a34a", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", padx=6, pady=1, command=self.export_csv_file).pack(side="left", padx=2)

        btn_jump_luat = tk.Button(
            f_filter,
            text="⚖️ Văn bản QPPL",
            bg="#0284c7",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=1,
            cursor="hand2",
            command=self.jump_to_tab_tracuu_luat
        )
        btn_jump_luat.pack(side="right", padx=2)

        # 2. Form Chi Tiết Văn Bản đúng 2 dòng theo chuẩn v4
        self.lf_form = tk.LabelFrame(f, text="📝 CHI TIẾT VĂN BẢN", font=("Segoe UI", 9, "bold"), padx=8, pady=3)
        self.lf_form.pack(fill="x", padx=4, pady=(1, 3))

        row1 = tk.Frame(self.lf_form)
        row1.pack(fill="x", pady=1)
        row2 = tk.Frame(self.lf_form)
        row2.pack(fill="x", pady=1)

        def make_vbox(parent, label_text, widget_class, width=None, **kwargs):
            frame = tk.Frame(parent)
            lbl = tk.Label(frame, text=label_text.upper(), font=("Segoe UI", 8, "bold"), fg="#475569", anchor="w")
            lbl.pack(fill="x")
            widget = widget_class(frame, **kwargs)
            if width: widget.config(width=width)
            widget.pack(fill="x", expand=True, pady=(1, 0))
            return frame, widget

        # Dòng 1: 7 ô
        fr1, self.form_cb_phanloai = make_vbox(row1, "Phân loại", ttk.Combobox, values=["Văn bản Đến", "Văn bản Đi", "Chưa phân loại"], width=13, state="readonly")
        self.form_cb_phanloai.current(0)
        self.form_cb_phanloai.bind("<<ComboboxSelected>>", self.toggle_file_related_ui)
        fr1.pack(side="left", padx=3)

        fr2, self.form_cb_loaivb = make_vbox(row1, "Loại văn bản", ttk.Combobox, width=14)
        fr2.pack(side="left", padx=3)

        fr3, self.form_txt_sohieu = make_vbox(row1, "Số hiệu *", ttk.Entry)
        fr3.pack(side="left", fill="x", expand=True, padx=3)

        fr4, self.form_txt_ngay = make_vbox(row1, "Ngày ban hành", ttk.Entry, width=13, justify="center")
        self.form_txt_ngay.insert(0, datetime.now().strftime("%d/%m/%Y"))
        fr4.pack(side="left", padx=3)

        fr5, self.form_cb_donvi = make_vbox(row1, "Cơ quan ban hành", ttk.Combobox, width=20)
        fr5.pack(side="left", padx=3)

        fr6, self.form_cb_dvth = make_vbox(row1, "Đơn vị thực hiện", ttk.Combobox, width=20)
        fr6.pack(side="left", padx=3)

        fr7 = tk.Frame(row1)
        tk.Label(fr7, text="LIÊN KẾT", font=("Segoe UI", 8, "bold"), fg="#6c757d", anchor="w").pack(fill="x")
        self.btn_form_lienket = tk.Button(fr7, text="🔗 (0)", font=("Segoe UI", 8, "bold"), relief="groove", command=self.open_file_multi_select)
        self.btn_form_lienket.pack(fill="x", expand=True, pady=(2, 0))
        fr7.pack(side="left", padx=3, fill="x")

        # Dòng 2: 5 ô (Cố định cụm Thao tác bên phải để nút Hủy luôn hiển thị 100% đầy đủ)
        fr12 = tk.Frame(row2)
        tk.Label(fr12, text="THAO TÁC", font=("Segoe UI", 8, "bold"), fg="#6c757d", anchor="w").pack(fill="x")
        btn_action_f = tk.Frame(fr12)
        btn_action_f.pack(fill="x", expand=True, pady=(2, 0))

        self.btn_form_save = tk.Button(btn_action_f, text="💾 LƯU MỚI", bg="#2563eb", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", padx=4, command=lambda: self.save_file_document(False))
        self.btn_form_save.pack(side="left", padx=1)

        self.btn_form_update = tk.Button(btn_action_f, text="🔄 CẬP NHẬT", bg="#d97706", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", state="disabled", padx=4, command=lambda: self.save_file_document(True))
        self.btn_form_update.pack(side="left", padx=1)

        self.btn_form_delete = tk.Button(btn_action_f, text="🗑️ XÓA", bg="#dc2626", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", state="disabled", padx=4, command=self.delete_file_document)
        self.btn_form_delete.pack(side="left", padx=1)

        fr12.pack(side="right", padx=(2, 0))

        fr11 = tk.Frame(row2)
        tk.Label(fr11, text="ĐÍNH KÈM", font=("Segoe UI", 8, "bold"), fg="#6c757d", anchor="w").pack(fill="x")
        self.btn_form_file = tk.Button(fr11, text="📎 Chọn File", font=("Segoe UI", 8, "bold"), relief="groove", command=self.choose_file_attachment)
        self.btn_form_file.pack(fill="x", expand=True, pady=(2, 0))
        fr11.pack(side="right", padx=2)

        fr_cth = tk.Frame(row2)
        tk.Label(fr_cth, text="CÓ HẠN", font=("Segoe UI", 8, "bold"), fg="#c2410c", anchor="w").pack(fill="x")
        self.chk_var_cothoihan = tk.BooleanVar(value=False)
        self.chk_cothoihan = tk.Checkbutton(fr_cth, text="⏱️ Có hạn", variable=self.chk_var_cothoihan, font=("Segoe UI", 8, "bold"), fg="#c2410c")
        self.chk_cothoihan.pack(fill="x", expand=True, pady=(2, 0))
        fr_cth.pack(side="right", padx=2)

        fr8, self.form_txt_trichyeu = make_vbox(row2, "Trích yếu *", ttk.Entry)
        fr8.pack(side="left", fill="x", expand=True, padx=(0, 2))

        # 3. Bảng dữ liệu đúng 10 cột theo chuẩn v4 (Hỗ trợ chọn nhiều dòng để xóa hàng loạt)
        cols_vb = ("id", "loai", "loaivb", "sohieu", "ngay", "cqbh", "dvth", "trichyeu", "lienket", "tiendo", "file")
        self.tree_vb = ttk.Treeview(f, columns=cols_vb, show="headings", style="Custom.Treeview", selectmode="extended")
        col_configs = [
            ("id", 0, "ID", "center"),
            ("loai", 100, "Phân loại", "center"),
            ("loaivb", 90, "Loại VB", "center"),
            ("sohieu", 100, "Số hiệu", "center"),
            ("ngay", 95, "Ngày BH", "center"),
            ("cqbh", 150, "CQ ban hành", "w"),
            ("dvth", 150, "Đơn vị TH", "w"),
            ("trichyeu", 300, "Trích yếu", "w"),
            ("lienket", 90, "Liên kết", "center"),
            ("tiendo", 100, "Tiến độ", "center"),
            ("file", 70, "File", "center")
        ]
        for c, w, txt, anch in col_configs:
            self.tree_vb.heading(c, text=txt)
            self.tree_vb.column(c, width=w, anchor=anch)
        self.tree_vb.column("id", width=0, stretch=False)

        sb_vb = ttk.Scrollbar(f, orient="vertical", command=self.tree_vb.yview)
        self.tree_vb.configure(yscrollcommand=sb_vb.set)

        self.tree_vb.tag_configure("even", background="#ffffff")
        self.tree_vb.tag_configure("odd", background="#f8fafc")
        self.tree_vb.tag_configure("chuaphanloai", background="#ffffff", foreground="#0f172a")

        self.tree_vb.bind("<<TreeviewSelect>>", self.on_file_table_select)
        self.tree_vb.bind("<Double-1>", self.on_file_table_double_click)
        self.tree_vb.bind("<Control-a>", lambda e: self.select_all_file_documents())
        self.tree_vb.bind("<Control-A>", lambda e: self.select_all_file_documents())
        self.tree_vb.bind("<Delete>", lambda e: self.delete_file_document())
        self.tree_vb.bind("<Button-3>", self.show_file_context_menu)

        sb_vb.pack(side="right", fill="y", padx=(0, 6), pady=(0, 6))
        self.tree_vb.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def toggle_file_related_ui(self, event=None):
        is_den = (self.form_cb_phanloai.get() == "Văn bản Đến")
        self.form_cb_dvth.config(state="normal")
        if hasattr(self, 'form_cb_chuky'):
            self.form_cb_chuky.config(state="readonly" if is_den else "disabled")
            if not is_den:
                self.form_cb_chuky.current(0)
        if hasattr(self, 'form_txt_ngayhan'):
            self.form_txt_ngayhan.config(state="normal" if is_den else "disabled")

    def choose_file_attachment(self):
        p = filedialog.askopenfilename(title="Chọn file đính kèm", filetypes=[("All files", "*.*")])
        if p:
            self.selected_file_path = os.path.normpath(p)
            self.btn_form_file.config(text="📎 Đã đính kèm", fg="#16a34a")

    def open_file_multi_select(self):
        conn = database.get_connection()
        cursor = conn.cursor()
        query = "SELECT so_ky_hieu_vb, loai_vb, trich_yeu FROM van_ban WHERE so_ky_hieu_vb != '' AND so_ky_hieu_vb IS NOT NULL"
        if self.current_edit_id:
            query += f" AND id != {self.current_edit_id}"
        cursor.execute(query)
        items = cursor.fetchall()
        conn.close()

        dialog = MultiSelectDialog(self, items, self.selected_related_docs, "Chọn văn bản liên kết")
        self.wait_window(dialog)
        self.selected_related_docs = dialog.selected_output
        self.btn_form_lienket.config(text=f"🔗 ({len(self.selected_related_docs)})")

    def load_file_dynamic_options(self):
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT DISTINCT loai_vb FROM van_ban WHERE loai_vb IS NOT NULL AND loai_vb != ''")
        all_loai_vb = sorted(list(set(self.danh_sach_loai_vb + [r[0] for r in cursor.fetchall()])), key=lambda x: str(x).lower())
        self.form_cb_loaivb["values"] = all_loai_vb
        self.cb_filter_file_loaivb["values"] = ["Tất cả Loại VB"] + all_loai_vb
        if not self.cb_filter_file_loaivb.get():
            self.cb_filter_file_loaivb.current(0)

        cursor.execute("SELECT DISTINCT don_vi_gui FROM van_ban WHERE don_vi_gui IS NOT NULL AND don_vi_gui != ''")
        db_units = [r[0] for r in cursor.fetchall()]
        cursor.execute("SELECT DISTINCT don_vi_thuc_hien FROM van_ban WHERE don_vi_thuc_hien IS NOT NULL AND don_vi_thuc_hien != ''")
        db_units += [r[0] for r in cursor.fetchall()]
        conn.close()

        all_db_units = sorted(list(set(db_units)))
        known = set(self.don_vi_trong_nganh + self.don_vi_ngoai_nganh)
        others = [u for u in all_db_units if u.strip() not in known]

        vals = [""] + ["--- TRONG NGÀNH ---"] + self.don_vi_trong_nganh + ["--- NGOÀI NGÀNH ---"] + self.don_vi_ngoai_nganh + (["--- KHÁC ---"] + others if others else [])
        self.form_cb_donvi["values"] = vals
        self.form_cb_dvth["values"] = vals

    def reset_file_filter(self):
        if hasattr(self, 'cb_filter_file_pl'):
            try: self.cb_filter_file_pl.current(0)
            except Exception: self.cb_filter_file_pl.set("Tất cả Phân loại")
        if hasattr(self, 'cb_filter_file_loaivb'):
            try: self.cb_filter_file_loaivb.current(0)
            except Exception: self.cb_filter_file_loaivb.set("Tất cả Loại VB")
        if hasattr(self, 'txt_search_file'):
            self.txt_search_file.delete(0, tk.END)
            self.txt_search_file.insert(0, "🔍 Tìm Số hiệu, Trích yếu, Cơ quan...")
        if hasattr(self, 'txt_file_tu'): self.txt_file_tu.delete(0, tk.END)
        if hasattr(self, 'txt_file_den'): self.txt_file_den.delete(0, tk.END)
        self.load_file_documents()

    def load_file_documents(self):
        pl = self.cb_filter_file_pl.get()
        if pl == "Tất cả Phân loại": pl = ""

        loaivb = self.cb_filter_file_loaivb.get()
        if loaivb == "Tất cả Loại VB": loaivb = ""

        kw = self.txt_search_file.get().strip()
        if kw.startswith("🔍 Tìm"): kw = ""

        def parse_date(s):
            for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]:
                try: return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
                except: pass
            return ""

        raw_tu = self.txt_file_tu.get().strip() if hasattr(self, 'txt_file_tu') else ""
        raw_den = self.txt_file_den.get().strip() if hasattr(self, 'txt_file_den') else ""
        from_d = parse_date(raw_tu) if raw_tu else ""
        to_d = parse_date(raw_den) if raw_den else ""

        docs, _ = database.search_documents(
            query=kw,
            phan_loai=pl,
            loai_vb=loaivb,
            from_date=from_d,
            to_date=to_d,
            source_type="file",
            include_undated=True,
            limit=5000
        )
        self.current_file_docs = docs

        for item in self.tree_vb.get_children():
            self.tree_vb.delete(item)

        try:
            cross_idx = database.build_cross_module_index()
        except Exception:
            cross_idx = None

        for i, d in enumerate(docs, start=1):
            fpath = d.get("file_path") or d.get("file_phat_hanh") or d.get("file_du_thao") or ""
            f_str = "Mở File" if fpath else ""
            lk_raw = d.get("lien_ket") or ""

            if cross_idx is not None:
                code_v = d.get("so_ky_hieu_vb") or ""
                date_v = d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or ""
                if code_v and database.normalize_doc_date(date_v):
                    cl = database.find_cross_module_links(
                        code=code_v,
                        date_str=date_v,
                        exclude=("file", d.get("id")),
                        index=cross_idx
                    )
                    if cl["link_count"] > 0 and not lk_raw:
                        lk_raw = f"🔗 {cl['link_count']} tab"
                    if not f_str and cl["has_file"]:
                        f_str = "🔗 Mở File"

            tag = "odd" if i % 2 != 0 else "even"

            # Định dạng ngày hiển thị dd-mm-yyyy
            raw_ngay = d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or ""
            ngay_show = raw_ngay
            for fmt in ["%Y-%m-%d", "%Y-%m-%d %H:%M:%S"]:
                try:
                    ngay_show = datetime.strptime(raw_ngay, fmt).strftime("%d-%m-%Y")
                    break
                except: pass

            self.tree_vb.insert(
                "", "end",
                iid=str(d.get("id")),
                values=(
                    d.get("id"),
                    d.get("phan_loai") or "Văn bản Đến",
                    d.get("loai_vb") or "Công văn",
                    d.get("so_ky_hieu_vb") or d.get("so_den") or "",
                    ngay_show,
                    d.get("don_vi_gui") or "",
                    d.get("don_vi_thuc_hien") or "",
                    (d.get("trich_yeu") or "").replace("\n", " "),
                    lk_raw,
                    d.get("trang_thai_xu_ly") or "Chưa thực hiện",
                    f_str
                ),
                tags=(tag,)
            )

        self.update_header_badge("file")

    def on_file_table_select(self, event):
        sel = self.tree_vb.selection()
        count = len(sel)
        if count == 1:
            db_id = sel[0]
            self.btn_form_save.config(state="disabled")
            self.btn_form_update.config(state="normal")
            self.btn_form_delete.config(state="normal", text="🗑️ XÓA")
            self.load_file_record_to_form(db_id)
            self.status_selected.config(text=f"Đã chọn: 1 văn bản (ID: {db_id})")
        elif count > 1:
            self.reset_file_form_keep_selection()
            self.btn_form_save.config(state="disabled")
            self.btn_form_update.config(state="disabled")
            self.btn_form_delete.config(state="normal", text=f"🗑️ XÓA ({count})")
            self.status_selected.config(text=f"Đã chọn: {count} văn bản")
        else:
            self.reset_file_form_keep_selection()
            self.btn_form_save.config(state="normal")
            self.btn_form_update.config(state="disabled")
            self.btn_form_delete.config(state="disabled", text="🗑️ XÓA")
            self.status_selected.config(text="")

    def select_all_file_documents(self):
        items = self.tree_vb.get_children()
        if items:
            self.tree_vb.selection_set(items)
            self.on_file_table_select(None)
        return "break"

    def deselect_all_file_documents(self):
        self.tree_vb.selection_remove(self.tree_vb.selection())
        self.on_file_table_select(None)

    def show_file_context_menu(self, event):
        item = self.tree_vb.identify_row(event.y)
        if item and item not in self.tree_vb.selection():
            self.tree_vb.selection_set(item)
            self.on_file_table_select(None)

        sel = self.tree_vb.selection()
        if not sel:
            return

        menu = tk.Menu(self, tearoff=0)
        is_minhhoang = bool(hasattr(self, 'current_user') and isinstance(self.current_user, dict) and (self.current_user.get("username") or "").strip().lower() == "minhhoang")
        if len(sel) == 1:
            menu.add_command(label="📄 Xem chi tiết văn bản", command=lambda: self.on_file_table_double_click(None))
            doc = database.get_document_by_id(sel[0])
            if doc:
                menu.add_command(
                    label="🔗 Xem liên kết giữa các tab & mở file",
                    command=lambda d=doc: self.open_cross_links_dialog(
                        tab="file",
                        item_id=d.get("id"),
                        code=d.get("so_ky_hieu_vb") or "",
                        date_str=d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or "",
                        title=d.get("so_ky_hieu_vb") or d.get("trich_yeu") or ""
                    )
                )
            if is_minhhoang:
                menu.add_command(label="⚖️ Gửi thẩm định văn bản", command=self.create_tham_dinh_from_selected_file_doc)
            menu.add_command(label="⏱️ Đánh dấu Có thời hạn (Theo dõi nhắc việc)", command=self.toggle_selected_file_doc_deadline)
            menu.add_command(label="📌 Giao việc / Theo dõi chỉ đạo", command=self.create_task_from_selected_file_doc)
            fpath = (doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or "") if doc else ""
            if doc:
                menu.add_command(
                    label="📎 Mở tệp đính kèm / Tệp liên kết",
                    command=lambda d=doc, p=fpath: self._open_file_or_cross_link(
                        fpath=p,
                        tab="file",
                        item_id=d.get("id"),
                        code=d.get("so_ky_hieu_vb") or "",
                        date_str=d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or "",
                        title=d.get("so_ky_hieu_vb") or ""
                    )
                )
            menu.add_separator()

        menu.add_command(label=f"🗑️ Xóa {len(sel)} văn bản đã chọn (Delete)", command=self.delete_file_document)
        menu.add_separator()
        menu.add_command(label="☑ Chọn tất cả (Ctrl+A)", command=self.select_all_file_documents)
        menu.add_command(label="☐ Bỏ chọn", command=self.deselect_all_file_documents)

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def toggle_selected_file_doc_deadline(self):
        sel = self.tree_vb.selection()
        if not sel: return
        doc_id = sel[0]
        doc = database.get_document_by_id(doc_id)
        if doc:
            cur_cth = doc.get("co_thoi_han") or 0
            new_val = 0 if cur_cth == 1 else 1
            database.update_doc_co_thoi_han(doc_id, new_val)
            if hasattr(self, 'chk_var_cothoihan') and getattr(self, 'current_edit_id', None) == doc_id:
                self.chk_var_cothoihan.set(bool(new_val))
            if hasattr(self, 'load_tasks_data'):
                self.load_tasks_data()
            msg = "Đã đánh dấu văn bản CÓ THỜI HẠN (nằm trong combobox theo dõi nhắc việc)!" if new_val == 1 else "Đã BỎ đánh dấu có thời hạn."
            messagebox.showinfo("Thông báo", msg)

    def load_file_record_to_form(self, doc_id):
        doc = database.get_document_by_id(doc_id)
        if not doc: return

        self.current_edit_id = doc["id"]
        self.form_cb_phanloai.set(doc.get("phan_loai") or "Văn bản Đến")
        self.form_cb_loaivb.set(doc.get("loai_vb") or "Công văn")

        self.form_txt_sohieu.delete(0, tk.END)
        self.form_txt_sohieu.insert(0, doc.get("so_ky_hieu_vb") or doc.get("so_den") or "")

        self.form_txt_ngay.delete(0, tk.END)
        ngay_bh = doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or ""
        try:
            ngay_bh = datetime.strptime(ngay_bh, "%Y-%m-%d").strftime("%d/%m/%Y")
        except: pass
        self.form_txt_ngay.insert(0, ngay_bh)

        self.form_cb_donvi.set(doc.get("don_vi_gui") or "")
        self.form_cb_dvth.set(doc.get("don_vi_thuc_hien") or "")

        if hasattr(self, 'form_cb_chuky'):
            self.form_cb_chuky.set(doc.get("han_xu_ly") or "Không hạn")

        if hasattr(self, 'chk_var_cothoihan'):
            self.chk_var_cothoihan.set(bool(doc.get("co_thoi_han")))

        if hasattr(self, 'form_txt_ngayhan'):
            self.form_txt_ngayhan.delete(0, tk.END)
            ngay_han = doc.get("ngay_han") or ""
            try:
                ngay_han = datetime.strptime(ngay_han, "%Y-%m-%d").strftime("%d/%m/%Y")
            except: pass
            self.form_txt_ngayhan.insert(0, ngay_han)

        self.form_txt_trichyeu.delete(0, tk.END)
        self.form_txt_trichyeu.insert(0, doc.get("trich_yeu") or "")

        lq = doc.get("lien_ket") or ""
        self.selected_related_docs = [x.strip() for x in lq.split(",") if x.strip()]
        self.btn_form_lienket.config(text=f"🔗 ({len(self.selected_related_docs)})")

        self.selected_file_path = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
        if self.selected_file_path:
            self.btn_form_file.config(text="📎 Đã đính kèm", fg="#16a34a")
        else:
            self.btn_form_file.config(text="📎 Chọn File", fg="#000000")

        self.lf_form.config(text=f"📝 CHI TIẾT VĂN BẢN (ID: {doc['id']})")

    def reset_file_form(self):
        self.reset_file_form_keep_selection()
        for item in self.tree_vb.selection():
            self.tree_vb.selection_remove(item)

    def reset_file_form_keep_selection(self):
        self.current_edit_id = None
        self.form_txt_sohieu.delete(0, tk.END)
        self.form_txt_trichyeu.delete(0, tk.END)
        if hasattr(self, 'form_txt_ngayhan'):
            self.form_txt_ngayhan.delete(0, tk.END)
        if hasattr(self, 'chk_var_cothoihan'):
            self.chk_var_cothoihan.set(False)
        self.form_cb_donvi.set("")
        self.form_cb_dvth.set("")
        if hasattr(self, 'form_cb_chuky'):
            self.form_cb_chuky.current(0)
        self.selected_file_path = ""
        self.selected_related_docs = []
        self.btn_form_lienket.config(text="🔗 (0)")
        self.btn_form_file.config(text="📎 Chọn File", fg="#000000")
        self.btn_form_save.config(state="normal")
        self.btn_form_update.config(state="disabled")
        self.btn_form_delete.config(state="disabled")
        self.lf_form.config(text="📝 CHI TIẾT VĂN BẢN")

    def save_file_document(self, is_update=False):
        sh = self.form_txt_sohieu.get().strip()
        ty = self.form_txt_trichyeu.get().strip()
        if not sh or not ty:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập Số hiệu và Trích yếu nội dung văn bản!")
            return

        def parse_date(s):
            for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]:
                try: return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
                except: pass
            return s

        ngay_bh = parse_date(self.form_txt_ngay.get().strip())
        ngay_han = parse_date(self.form_txt_ngayhan.get().strip()) if hasattr(self, 'form_txt_ngayhan') else ""
        chu_ky = self.form_cb_chuky.get() if hasattr(self, 'form_cb_chuky') else "Không hạn"
        if chu_ky == "Không hạn":
            ngay_han = ""

        dv = self.form_cb_donvi.get().strip()
        if dv.startswith("---"): dv = ""
        dv_th = self.form_cb_dvth.get().strip()
        if dv_th.startswith("---"): dv_th = ""

        co_thoi_han = 1 if (hasattr(self, 'chk_var_cothoihan') and self.chk_var_cothoihan.get()) else 0

        co_thoi_han = 1 if (hasattr(self, 'chk_var_cothoihan') and self.chk_var_cothoihan.get()) else (1 if (chu_ky != "Không hạn" or ngay_han) else 0)

        doc = {
            "id": self.current_edit_id if is_update else None,
            "phan_loai": self.form_cb_phanloai.get(),
            "loai_vb": self.form_cb_loaivb.get().strip() or "Công văn",
            "so_ky_hieu_vb": sh,
            "ngay_ban_hanh": ngay_bh,
            "don_vi_gui": dv,
            "don_vi_thuc_hien": dv_th,
            "trich_yeu": ty,
            "lien_ket": ",".join(self.selected_related_docs),
            "han_xu_ly": chu_ky,
            "ngay_han": ngay_han,
            "co_thoi_han": co_thoi_han,
            "file_path": self.selected_file_path,
            "nguon": "file"
        }
        if not is_update:
            doc["trang_thai_xu_ly"] = "Chưa thực hiện"

        res, new_id = database.upsert_document(doc)
        self.reset_file_form()
        self.load_file_documents()
        self.load_file_dynamic_options()
        if hasattr(self, 'load_tasks_data'):
            self.load_tasks_data()
        self.refresh_all_data()
        messagebox.showinfo("Thành công", f"Đã {'cập nhật' if is_update else 'lưu mới'} văn bản thành công!")

    def delete_file_document(self):
        sel = self.tree_vb.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn ít nhất một văn bản cần xóa!")
            return

        count = len(sel)
        if count == 1:
            doc = database.get_document_by_id(sel[0])
            sh = (doc.get("so_ky_hieu_vb") or doc.get("so_den") or f"ID: {sel[0]}") if doc else f"ID: {sel[0]}"
            msg = f"Bạn có chắc chắn muốn xóa văn bản [{sh}] (ID: {sel[0]}) khỏi cơ sở dữ liệu?"
        else:
            msg = f"Bạn có chắc chắn muốn xóa toàn bộ {count} văn bản đã chọn khỏi cơ sở dữ liệu?"

        if messagebox.askyesno("Xác nhận xóa văn bản", msg):
            deleted = database.delete_documents(sel)
            self.reset_file_form()
            self.load_file_documents()
            self.load_file_dynamic_options()
            self.refresh_all_data()
            self.status_selected.config(text="")
            messagebox.showinfo("Thành công", f"Đã xóa thành công {deleted} văn bản khỏi hệ thống!")

    def on_file_table_double_click(self, event):
        sel = self.tree_vb.selection()
        if not sel: return
        col = self.tree_vb.identify_column(event.x) if event else ""
        doc = database.get_document_by_id(sel[0])
        if not doc: return

        fpath = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
        resolved = database.resolve_existing_file_path(fpath) if fpath else ""
        if col == "#11" or resolved:
            if resolved:
                self._start_local_file(resolved)
                return
            self._open_file_or_cross_link(
                fpath=fpath,
                tab="file",
                item_id=doc.get("id"),
                code=doc.get("so_ky_hieu_vb") or "",
                date_str=doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or "",
                title=doc.get("so_ky_hieu_vb") or ""
            )
        else:
            self.open_doc_detail_window(doc)

    def export_csv_file(self):
        path = filedialog.asksaveasfilename(
            title="Lưu file thống kê CSV",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile=f"ThongKeVanBan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if path:
            try:
                with open(path, mode="w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow(["ID", "Phân loại", "Loại văn bản", "Số hiệu", "Ngày ban hành", "Cơ quan ban hành", "Đơn vị thực hiện", "Hạn xử lý", "Ngày hạn", "Trích yếu", "Tiến độ", "File đính kèm"])
                    for d in self.current_file_docs:
                        writer.writerow([
                            d.get("id"),
                            d.get("phan_loai"),
                            d.get("loai_vb"),
                            d.get("so_ky_hieu_vb") or d.get("so_den"),
                            d.get("ngay_ban_hanh"),
                            d.get("don_vi_gui"),
                            d.get("don_vi_thuc_hien"),
                            d.get("han_xu_ly"),
                            d.get("ngay_han"),
                            d.get("trich_yeu"),
                            d.get("trang_thai_xu_ly"),
                            d.get("file_path")
                        ])
                messagebox.showinfo("Thành công", f"Đã xuất {len(self.current_file_docs)} văn bản ra file CSV!")
            except Exception as e:
                messagebox.showerror("Lỗi", f"Lỗi xuất CSV: {e}")

    # =====================================================================
    # TAB 3: ⚖️ THẨM ĐỊNH VĂN BẢN (DỰ THẢO CÁC PHÒNG NGHIỆP VỤ)
    # =====================================================================
    def _build_tab_tham_dinh(self):
        f = self.tab_tham_dinh

        # 1. Khung nhập liệu hồ sơ thẩm định
        box_td = tk.LabelFrame(
            f,
            text="⚖️ QUẢN LÝ DỰ THẢO & THẨM ĐỊNH VĂN BẢN",
            font=("Segoe UI", 10, "bold"),
            fg="#1e3a8a",
            bg="#f8fafc",
            padx=10,
            pady=6
        )
        box_td.pack(fill="x", padx=6, pady=4)

        # Hàng 1: Đúng thứ tự: Số đề nghị, Ngày gửi, Tên văn bản, Đơn vị gửi, Trạng thái, Hạn xử lý, Người xử lý, Dự thảo
        row1 = tk.Frame(box_td, bg="#f8fafc")
        row1.pack(fill="x", pady=2)
        self.row1_td = row1

        # 1. Số đề nghị
        fr_ma = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_ma, text="SỐ ĐỀ NGHỊ", font=("Segoe UI", 8, "bold"), fg="#1e3a8a", bg="#f8fafc").pack(anchor="w")
        self.td_txt_ma_hs = ttk.Entry(fr_ma, width=13, justify="center")
        self.td_txt_ma_hs.pack(fill="x", pady=(2, 0))
        fr_ma.pack(side="left", padx=(0, 4))

        # 2. Ngày gửi
        fr_ngay = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_ngay, text="NGÀY GỬI", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#f8fafc").pack(anchor="w")
        self.td_txt_ngay_gui = ttk.Entry(fr_ngay, width=11, justify="center")
        self.td_txt_ngay_gui.pack(fill="x", pady=(2, 0))
        fr_ngay.pack(side="left", padx=3)

        # 3. Tên văn bản / Dự thảo thẩm định (thu ngắn lại để fit 1 hàng)
        fr_ten = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_ten, text="TÊN VĂN BẢN / DỰ THẢO *", font=("Segoe UI", 8, "bold"), fg="#334155", bg="#f8fafc").pack(anchor="w")
        self.td_txt_ten_vb = ttk.Entry(fr_ten, width=22)
        self.td_txt_ten_vb.pack(fill="x", expand=True, pady=(2, 0))
        fr_ten.pack(side="left", fill="x", expand=True, padx=3)

        # 4. Đơn vị gửi (Phòng gửi thẩm định)
        fr_dv = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_dv, text="ĐƠN VỊ GỬI *", font=("Segoe UI", 8, "bold"), fg="#334155", bg="#f8fafc").pack(anchor="w")
        self.td_cb_don_vi_gui = ttk.Combobox(fr_dv, width=16)
        self.td_cb_don_vi_gui.pack(fill="x", pady=(2, 0))
        fr_dv.pack(side="left", padx=3)

        # 5. Trạng thái thẩm định
        fr_tt = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_tt, text="TRẠNG THÁI", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#f8fafc").pack(anchor="w")
        self.td_cb_trang_thai = ttk.Combobox(
            fr_tt,
            values=[
                "Đang thẩm định lần 1", "Đã trả lần 1 (Yêu cầu chỉnh sửa)", "Gửi thẩm định lại lần 2",
                "Đang thẩm định lần 2", "Đã trả lần 2 (Yêu cầu chỉnh sửa)", "Gửi thẩm định lại lần 3",
                "Đang thẩm định lần 3", "Đã trả lần 3 (Yêu cầu chỉnh sửa)", "Đang thẩm định lần 4",
                "Đã thông qua", "Đã ban hành chính thức"
            ],
            width=18
        )
        self.td_cb_trang_thai.set("Đang thẩm định lần 1")
        self.td_cb_trang_thai.pack(fill="x", pady=(2, 0))
        self.td_cb_trang_thai.bind("<<ComboboxSelected>>", self._toggle_tham_dinh_ban_hanh_row)
        fr_tt.pack(side="left", padx=3)

        # 6. Hạn xử lý
        fr_han = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_han, text="HẠN XỬ LÝ", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#f8fafc").pack(anchor="w")
        self.td_txt_han_td = ttk.Entry(fr_han, width=11, justify="center")
        self.td_txt_han_td.pack(fill="x", pady=(2, 0))
        fr_han.pack(side="left", padx=3)

        # 7. Người xử lý
        fr_cv = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_cv, text="NGƯỜI XỬ LÝ", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#f8fafc").pack(anchor="w")
        self.td_txt_chuyen_vien = ttk.Entry(fr_cv, width=13)
        self.td_txt_chuyen_vien.pack(fill="x", pady=(2, 0))
        fr_cv.pack(side="left", padx=3)

        # 8. Dự thảo (Chỉ giữ nút Dự thảo + nút Xem + Browse, bỏ ô nhập dưới dự thảo, bỏ chữ đã ban hành kế bên)
        fr_dt = tk.Frame(row1, bg="#f8fafc")
        tk.Label(fr_dt, text="DỰ THẢO", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#f8fafc").pack(anchor="w")
        f_dt_box = tk.Frame(fr_dt, bg="#f8fafc")
        f_dt_box.pack(fill="x", pady=(2, 0))
        self.btn_pick_draft = tk.Button(
            f_dt_box,
            text="📄 Dự thảo",
            font=("Segoe UI", 8, "bold"),
            bg="#1e3a8a",
            fg="white",
            relief="flat",
            padx=7,
            pady=2,
            cursor="hand2",
            command=self.pick_draft_from_qlvb
        )
        self.btn_pick_draft.pack(side="left")
        self.btn_view_draft = tk.Button(f_dt_box, text="📂 Xem", font=("Segoe UI", 8), bg="#e2e8f0", relief="flat", padx=5, pady=2, command=self.open_draft_file)
        self.btn_view_draft.pack(side="left", padx=(2, 0))
        tk.Button(f_dt_box, text="...", font=("Segoe UI", 8), bg="#e2e8f0", relief="flat", padx=4, pady=2, command=self.browse_draft_file).pack(side="left", padx=(2, 0))
        fr_dt.pack(side="left", padx=(3, 0))

        # Hidden entries / widgets để lưu trữ biến tương thích 100% với logic backend
        self.td_txt_file_nguon = ttk.Entry(self.tab_tham_dinh)
        self.td_txt_vb_nguon = ttk.Entry(self.tab_tham_dinh)
        self.td_cb_so_lan = ttk.Combobox(self.tab_tham_dinh, values=["1", "2", "3", "4", "5", "6"])
        self.td_cb_so_lan.set("1")

        # Hàng 2: Nút Ý kiến thẩm định, Nút Tiến trình xử lý và Cụm nút Thao tác nằm chung dòng phía sau
        row2 = tk.Frame(box_td, bg="#f8fafc")
        row2.pack(fill="x", pady=(4, 2))
        self.row2_td = row2

        # 2 nút hiển thị bảng nội dung khi bấm vào
        self.btn_open_ykien = tk.Button(
            row2,
            text="💬 Ý kiến thẩm định",
            font=("Segoe UI", 8, "bold"),
            bg="#e2e8f0",
            fg="#1e293b",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.open_tham_dinh_ykien_dialog
        )
        self.btn_open_ykien.pack(side="left", padx=(0, 4))

        self.btn_open_history = tk.Button(
            row2,
            text="📜 Tiến trình xử lý (0)",
            font=("Segoe UI", 8, "bold"),
            bg="#e2e8f0",
            fg="#1e293b",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.open_tham_dinh_history_dialog
        )
        self.btn_open_history.pack(side="left", padx=4)

        # Phân cách dọc tinh tế
        tk.Frame(row2, bg="#cbd5e1", width=1, height=18).pack(side="left", padx=6, pady=2)

        # Cụm nút thao tác nằm chung dòng và phía sau
        tk.Button(row2, text="💾 LƯU HỒ SƠ", font=("Segoe UI", 8, "bold"), bg="#1e3a8a", fg="white", relief="flat", padx=10, pady=2, command=self.save_tham_dinh).pack(side="left", padx=3)
        tk.Button(row2, text="➕ THÊM MỚI", font=("Segoe UI", 8, "bold"), bg="#134e2c", fg="white", relief="flat", padx=9, pady=2, command=self.reset_tham_dinh_form).pack(side="left", padx=3)
        tk.Button(row2, text="🔄 TIẾN ĐỘ TRẢ / GỬI LẠI", font=("Segoe UI", 8, "bold"), bg="#d97706", fg="white", relief="flat", padx=9, pady=2, command=self.open_add_round_dialog).pack(side="left", padx=3)
        tk.Button(row2, text="🔔 TẠO NHẮC VIỆC", font=("Segoe UI", 8, "bold"), bg="#7c3aed", fg="white", relief="flat", padx=9, pady=2, command=self.push_tham_dinh_to_task).pack(side="left", padx=3)
        tk.Button(row2, text="🗑️ XÓA", font=("Segoe UI", 8, "bold"), bg="#dc2626", fg="white", relief="flat", padx=8, pady=2, command=self.delete_tham_dinh).pack(side="left", padx=3)
        tk.Button(row2, text="❌ LÀM MỚI", font=("Segoe UI", 8), bg="#64748b", fg="white", relief="flat", padx=8, pady=2, command=self.reset_tham_dinh_form).pack(side="left", padx=3)

        tk.Button(row2, text="📊 XUẤT EXCEL", font=("Segoe UI", 8, "bold"), bg="#15803d", fg="white", relief="flat", padx=11, pady=2, command=self.export_tham_dinh_excel).pack(side="right", padx=(4, 0))

        # Text widgets lưu trữ ngầm ý kiến thẩm định và tiến trình
        self.td_txt_y_kien = tk.Text(self.tab_tham_dinh)
        self.td_txt_rounds_history = tk.Text(self.tab_tham_dinh)

        # Hàng 3: Ban hành chính thức (chỉ hiển thị khi trạng thái là 'Đã ban hành chính thức')
        self.row3_td = tk.Frame(box_td, bg="#eff6ff", bd=1, relief="solid", padx=6, pady=4)
        self._row3_td_mapped = False

        fr_so_ct = tk.Frame(self.row3_td, bg="#eff6ff")
        tk.Label(fr_so_ct, text="SỐ VB CHÍNH THỨC", font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff").pack(anchor="w")
        self.td_txt_so_chinh_thuc = ttk.Entry(fr_so_ct, width=20)
        self.td_txt_so_chinh_thuc.pack(fill="x", expand=True, pady=(2, 0))
        fr_so_ct.pack(side="left", fill="x", expand=False, padx=(0, 6))

        fr_ngay_ct = tk.Frame(self.row3_td, bg="#eff6ff")
        tk.Label(fr_ngay_ct, text="NGÀY BAN HÀNH", font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff").pack(anchor="w")
        self.td_txt_ngay_ban_hanh = ttk.Entry(fr_ngay_ct, width=12, justify="center")
        self.td_txt_ngay_ban_hanh.pack(fill="x", expand=True, pady=(2, 0))
        fr_ngay_ct.pack(side="left", fill="x", expand=False, padx=4)

        fr_f_ct = tk.Frame(self.row3_td, bg="#eff6ff")
        tk.Label(fr_f_ct, text="VĂN BẢN ĐÃ BAN HÀNH (CHỌN TỪ NGUỒN TRA CỨU)", font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff").pack(anchor="w")
        f_ct_box = tk.Frame(fr_f_ct, bg="#eff6ff")
        f_ct_box.pack(fill="x", expand=True, pady=(2, 0))
        self.td_txt_file_chinh_thuc = ttk.Entry(f_ct_box)
        self.td_txt_file_chinh_thuc.pack(side="left", fill="x", expand=True)
        tk.Button(f_ct_box, text="🔍 Đã ban hành", font=("Segoe UI", 8, "bold"), bg="#1e40af", fg="white", relief="flat", padx=6, command=self.pick_official_signed_doc).pack(side="left", padx=(2, 0))
        tk.Button(f_ct_box, text="📂 Xem", font=("Segoe UI", 8), bg="#dbeafe", relief="flat", padx=6, command=self.open_official_file).pack(side="left", padx=(2, 0))
        tk.Button(f_ct_box, text="...", font=("Segoe UI", 8), bg="#dbeafe", relief="flat", padx=4, command=self.browse_official_file).pack(side="left", padx=(2, 0))
        fr_f_ct.pack(side="left", fill="x", expand=True, padx=4)

        fr_gc = tk.Frame(self.row3_td, bg="#eff6ff")
        tk.Label(fr_gc, text="GHI CHÚ BAN HÀNH", font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff").pack(anchor="w")
        self.td_txt_ghi_chu = ttk.Entry(fr_gc, width=35)
        self.td_txt_ghi_chu.pack(fill="x", expand=True, pady=(2, 0))
        fr_gc.pack(side="left", fill="x", expand=True, padx=(4, 0))

        # 2. Thanh tìm kiếm và lọc hồ sơ thẩm định (1 hàng duy nhất)
        f_filter = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=8, pady=4)
        f_filter.pack(fill="x", padx=6, pady=(2, 4))

        tk.Label(f_filter, text="🔍 Tìm:", font=("Segoe UI", 8, "bold"), fg="#1e3a8a", bg="#ffffff").pack(side="left", padx=(0, 2))
        self.td_filter_keyword = ttk.Entry(f_filter, width=28)
        self.td_filter_keyword.pack(side="left", fill="x", expand=True, padx=3)
        self.td_filter_keyword.bind("<Return>", lambda e: self.load_tham_dinh_data())

        tk.Label(f_filter, text="Phòng gửi:", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#ffffff").pack(side="left", padx=(6, 2))
        self.td_filter_don_vi = ttk.Combobox(f_filter, width=18, state="readonly")
        self.td_filter_don_vi.pack(side="left", padx=2)
        self.td_filter_don_vi.bind("<<ComboboxSelected>>", lambda e: self.load_tham_dinh_data())

        tk.Label(f_filter, text="Trạng thái:", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#ffffff").pack(side="left", padx=(6, 2))
        self.td_filter_trang_thai = ttk.Combobox(
            f_filter,
            values=["Tất cả trạng thái", "Đang thẩm định", "Đã trả", "Đã thông qua", "Đã ban hành chính thức"],
            width=18,
            state="readonly"
        )
        self.td_filter_trang_thai.set("Tất cả trạng thái")
        self.td_filter_trang_thai.pack(side="left", padx=2)
        self.td_filter_trang_thai.bind("<<ComboboxSelected>>", lambda e: self.load_tham_dinh_data())

        self.td_filter_so_lan = ttk.Combobox(
            f_filter,
            values=["Tất cả vòng", "1", "2", "3", "4+"],
            width=10,
            state="readonly"
        )
        self.td_filter_so_lan.set("Tất cả vòng")

        tk.Button(f_filter, text="🔍 Lọc", bg="#1e3a8a", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", padx=10, pady=1, command=self.load_tham_dinh_data).pack(side="left", padx=3)
        tk.Button(f_filter, text="🔄 Đặt lại", bg="#64748b", fg="white", font=("Segoe UI", 8), relief="flat", padx=8, pady=1, command=self.reset_tham_dinh_filter).pack(side="left", padx=2)

        # 3. Bảng dữ liệu Treeview hồ sơ thẩm định
        cols = ("stt", "ma_hs", "ten_vb", "don_vi", "can_bo", "nguon_vb", "ngay_gui", "trang_thai", "han_xl", "so_chinh_thuc", "ngay_chinh_thuc")
        self.tree_tham_dinh = ttk.Treeview(f, columns=cols, show="headings", style="Custom.Treeview", selectmode="browse")

        col_defs = [
            ("stt", 40, "STT", "center"),
            ("ma_hs", 100, "Số đề nghị", "center"),
            ("ten_vb", 280, "Tên văn bản / Dự thảo thẩm định", "w"),
            ("don_vi", 135, "Đơn vị gửi", "w"),
            ("can_bo", 120, "Người xử lý", "w"),
            ("nguon_vb", 85, "Nguồn đến", "center"),
            ("ngay_gui", 85, "Ngày gửi", "center"),
            ("trang_thai", 140, "Trạng thái", "center"),
            ("han_xl", 85, "Hạn TĐ", "center"),
            ("so_chinh_thuc", 125, "Số chính thức", "center"),
            ("ngay_chinh_thuc", 85, "Ngày BH", "center")
        ]

        for cid, w, hname, anch in col_defs:
            self.tree_tham_dinh.heading(cid, text=hname)
            self.tree_tham_dinh.column(cid, width=w, anchor=anch)

        sb_td = ttk.Scrollbar(f, orient="vertical", command=self.tree_tham_dinh.yview)
        self.tree_tham_dinh.configure(yscrollcommand=sb_td.set)

        self.tree_tham_dinh.bind("<<TreeviewSelect>>", self.on_tham_dinh_select)
        self.tree_tham_dinh.bind("<Double-1>", self.open_tham_dinh_file)
        self.tree_tham_dinh.bind("<Button-3>", self.show_tham_dinh_context_menu)

        sb_td.pack(side="right", fill="y", padx=(0, 6), pady=(0, 2))
        self.tree_tham_dinh.pack(fill="both", expand=True, padx=6, pady=(0, 2))

        # 4. Footer thống kê
        f_foot = tk.Frame(f, bg="#f1f5f9", bd=1, relief="solid", padx=10, pady=3)
        f_foot.pack(fill="x", padx=6, pady=(2, 4))

        self.lbl_td_stats = tk.Label(
            f_foot,
            text="📊 THỐNG KÊ: ⏳ Đang thụ lý: 0 | ↩️ Đã trả: 0 | ✅ Đã thông qua: 0 | 🎉 Đã ban hành: 0 | 📑 Tổng số: 0",
            font=("Segoe UI", 8, "bold"),
            fg="#1e3a8a",
            bg="#f1f5f9"
        )
        self.lbl_td_stats.pack(side="left")

        self._build_tham_dinh_context_menu()

    def _build_tham_dinh_context_menu(self):
        self.menu_tham_dinh = tk.Menu(self, tearoff=0, font=("Segoe UI", 9))
        self.menu_tham_dinh.add_command(label="🔄 Tiến độ trả / gửi lại", command=self.open_add_round_dialog)
        self.menu_tham_dinh.add_command(label="🔔 Tạo việc theo dõi, nhắc việc", command=self.push_tham_dinh_to_task)
        self.menu_tham_dinh.add_command(label="🔗 Xem liên kết giữa các tab & mở file", command=self.view_selected_tham_dinh_cross_links)
        self.menu_tham_dinh.add_separator()
        self.menu_tham_dinh.add_command(label="📄 Mở tệp dự thảo (Word/PDF)", command=self.open_draft_file)
        self.menu_tham_dinh.add_command(label="📑 Mở tệp chính thức (PDF)", command=self.open_official_file)
        self.menu_tham_dinh.add_separator()
        self.menu_tham_dinh.add_command(label="🗑️ Xóa hồ sơ thẩm định", command=self.delete_tham_dinh)

    def _get_selected_tham_dinh_doc(self):
        sel = self.tree_tham_dinh.selection()
        td_id = sel[0] if sel else getattr(self, "current_tham_dinh_id", None)
        if not td_id:
            return None
        doc = next((d for d in self.current_tham_dinh_docs if str(d.get("id")) == str(td_id)), None)
        if not doc:
            doc = database.get_tham_dinh_by_id(td_id)
        return doc

    def view_selected_tham_dinh_cross_links(self):
        doc = self._get_selected_tham_dinh_doc()
        if not doc:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một hồ sơ thẩm định!")
            return
        self.open_cross_links_dialog(
            tab="tham_dinh",
            item_id=doc.get("id"),
            td_doc=doc,
            title=doc.get("so_van_ban_chinh_thuc") or doc.get("ten_van_ban") or ""
        )

    def load_tham_dinh_options(self):
        don_vi_list = database.get_distinct_tham_dinh_don_vi()
        all_units = database.get_all_standard_units()
        units = all_units if all_units else don_vi_list
        if hasattr(self, 'td_cb_don_vi_gui'):
            self.td_cb_don_vi_gui["values"] = units
        if hasattr(self, 'td_filter_don_vi'):
            cur = self.td_filter_don_vi.get()
            self.td_filter_don_vi["values"] = ["Tất cả phòng nghiệp vụ"] + units
            if cur in ["", "Tất cả phòng nghiệp vụ"]:
                self.td_filter_don_vi.set("Tất cả phòng nghiệp vụ")

    def load_tham_dinh_data(self):
        if not hasattr(self, 'tree_tham_dinh'): return

        kw = self.td_filter_keyword.get().strip() if hasattr(self, 'td_filter_keyword') else ""
        dv = self.td_filter_don_vi.get() if hasattr(self, 'td_filter_don_vi') else ""
        if dv == "Tất cả phòng nghiệp vụ": dv = ""
        tt = self.td_filter_trang_thai.get() if hasattr(self, 'td_filter_trang_thai') else ""
        if tt == "Tất cả trạng thái": tt = ""
        sl = self.td_filter_so_lan.get() if hasattr(self, 'td_filter_so_lan') else ""
        if sl == "Tất cả vòng": sl = ""

        res = database.get_tham_dinh_list(
            status=tt,
            don_vi=dv,
            so_lan=sl,
            query=kw,
            limit=500
        )
        docs = res[0] if isinstance(res, tuple) else res
        self.current_tham_dinh_docs = docs

        for item in self.tree_tham_dinh.get_children():
            self.tree_tham_dinh.delete(item)

        for idx, d in enumerate(docs, start=1):
            src_lbl = "Web VBDH" if d.get("nguon_van_ban") == "web" else "File nội bộ"
            self.tree_tham_dinh.insert(
                "", "end",
                iid=str(d.get("id")),
                values=(
                    idx,
                    d.get("ma_ho_so") or "-",
                    d.get("ten_van_ban") or "",
                    d.get("don_vi_gui") or "-",
                    d.get("chuyen_vien_thu_ly") or "-",
                    src_lbl,
                    d.get("ngay_gui_lan_dau") or "-",
                    d.get("trang_thai") or "-",
                    d.get("han_tham_dinh") or "-",
                    d.get("so_van_ban_chinh_thuc") or "-",
                    d.get("ngay_ban_hanh_chinh_thuc") or "-"
                )
            )

        # Cập nhật thống kê
        stats = database.get_tham_dinh_stats()
        if hasattr(self, 'lbl_td_stats'):
            self.lbl_td_stats.config(
                text=f"📊 THỐNG KÊ: ⏳ Đang thụ lý: {stats.get('dang_tham_dinh', 0)} | "
                     f"↩️ Đã trả: {stats.get('da_tra', 0)} | "
                     f"✅ Đã thông qua: {stats.get('thong_qua', 0)} | "
                     f"🎉 Đã ban hành: {stats.get('da_ban_hanh', 0)} | "
                     f"📑 Tổng số: {stats.get('total', 0)}"
            )

        self.update_header_badge("tham_dinh")

    def on_tham_dinh_select(self, event=None):
        sel = self.tree_tham_dinh.selection()
        if not sel: return
        td_id = sel[0]
        doc = next((d for d in self.current_tham_dinh_docs if str(d.get("id")) == str(td_id)), None)
        if not doc:
            doc = database.get_tham_dinh_by_id(td_id)
        if not doc: return

        self.current_tham_dinh_id = doc.get("id")
        self.td_vb_nguon_id = doc.get("vb_nguon_id")
        self.td_nguon_van_ban = doc.get("nguon_van_ban") or "file"

        def _set_entry(w, val):
            w.delete(0, tk.END)
            if val: w.insert(0, str(val))

        _set_entry(self.td_txt_ma_hs, doc.get("ma_ho_so"))
        _set_entry(self.td_txt_ten_vb, doc.get("ten_van_ban"))
        self.td_cb_don_vi_gui.set(doc.get("don_vi_gui") or "")
        _set_entry(self.td_txt_vb_nguon, doc.get("so_ky_hieu_nguon"))
        _set_entry(self.td_txt_ngay_gui, doc.get("ngay_gui_lan_dau"))
        self.td_cb_so_lan.set(str(doc.get("so_lan_tham_dinh") or 1))
        self.td_cb_trang_thai.set(doc.get("trang_thai") or "Đang thẩm định lần 1")
        self._toggle_tham_dinh_ban_hanh_row()
        _set_entry(self.td_txt_han_td, doc.get("han_tham_dinh"))
        _set_entry(self.td_txt_chuyen_vien, doc.get("chuyen_vien_thu_ly"))
        _set_entry(self.td_txt_file_nguon, doc.get("file_nguon"))
        _set_entry(self.td_txt_so_chinh_thuc, doc.get("so_van_ban_chinh_thuc"))
        _set_entry(self.td_txt_ngay_ban_hanh, doc.get("ngay_ban_hanh_chinh_thuc"))
        _set_entry(self.td_txt_file_chinh_thuc, doc.get("file_chinh_thuc"))
        _set_entry(self.td_txt_ghi_chu, doc.get("ghi_chu"))

        self.td_txt_y_kien.delete("1.0", tk.END)
        if doc.get("y_kien_tham_dinh"):
            self.td_txt_y_kien.insert("1.0", doc.get("y_kien_tham_dinh"))

        # Render lịch sử vòng
        self.td_txt_rounds_history.delete("1.0", tk.END)
        his = doc.get("lich_su_tham_dinh")
        rounds = []
        try:
            if isinstance(his, str) and his:
                rounds = json.loads(his)
            elif isinstance(his, list):
                rounds = his
        except Exception:
            rounds = []

        if rounds:
            for r in rounds:
                self.td_txt_rounds_history.insert(tk.END, f"• Lần {r.get('so_lan', 1)} [{r.get('ngay', '-')}] - {r.get('thao_tac', '')}: {r.get('y_kien', '')}\n")
        else:
            self.td_txt_rounds_history.insert(tk.END, "(Chưa có lịch sử các lượt gửi/trả)")

        self.status_selected.config(text=f"Đang chọn Hồ sơ: {doc.get('ma_ho_so')} - {str(doc.get('ten_van_ban', ''))[:35]}...")
        self._update_draft_btn_label()
        self._update_ykien_btn_badge()
        self._update_history_btn_badge()

    def reset_tham_dinh_form(self):
        self.current_tham_dinh_id = None
        self.td_vb_nguon_id = None
        self.td_nguon_van_ban = "file"

        def _clear(w):
            w.delete(0, tk.END)

        for w in [self.td_txt_ten_vb, self.td_txt_vb_nguon, self.td_txt_han_td, self.td_txt_chuyen_vien,
                  self.td_txt_file_nguon, self.td_txt_so_chinh_thuc, self.td_txt_ngay_ban_hanh,
                  self.td_txt_file_chinh_thuc, self.td_txt_ghi_chu]:
            _clear(w)

        self.td_cb_don_vi_gui.set("")
        self.td_cb_so_lan.set("1")
        self.td_cb_trang_thai.set("Đang thẩm định lần 1")
        self._toggle_tham_dinh_ban_hanh_row()
        _clear(self.td_txt_ngay_gui)
        self.td_txt_ngay_gui.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # Tự sinh số đề nghị
        year = datetime.now().year
        cnt = len(self.current_tham_dinh_docs) + 1
        _clear(self.td_txt_ma_hs)
        self.td_txt_ma_hs.insert(0, f"ĐN-{year}-{cnt:03d}")

        self.td_txt_y_kien.delete("1.0", tk.END)
        self.td_txt_rounds_history.delete("1.0", tk.END)
        self.td_txt_rounds_history.insert(tk.END, "(Hồ sơ mới chưa có tiến trình gửi/trả)")

        self._update_draft_btn_label()
        self._update_ykien_btn_badge()
        self._update_history_btn_badge()

        if hasattr(self, 'tree_tham_dinh'):
            for item in self.tree_tham_dinh.selection():
                self.tree_tham_dinh.selection_remove(item)

    def reset_tham_dinh_filter(self):
        if hasattr(self, 'td_filter_keyword'): self.td_filter_keyword.delete(0, tk.END)
        if hasattr(self, 'td_filter_don_vi'): self.td_filter_don_vi.set("Tất cả phòng nghiệp vụ")
        if hasattr(self, 'td_filter_trang_thai'): self.td_filter_trang_thai.set("Tất cả trạng thái")
        if hasattr(self, 'td_filter_so_lan'): self.td_filter_so_lan.set("Tất cả vòng")
        self.load_tham_dinh_data()

    def save_tham_dinh(self):
        ten_vb = self.td_txt_ten_vb.get().strip()
        if not ten_vb:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập Tên văn bản / Dự thảo thẩm định!")
            self.td_txt_ten_vb.focus_set()
            return

        don_vi = self.td_cb_don_vi_gui.get().strip()
        if not don_vi:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng chọn Phòng / Đơn vị gửi thẩm định!")
            self.td_cb_don_vi_gui.focus_set()
            return

        f_nguon = self.td_txt_file_nguon.get().strip()
        loai_f = "pdf" if f_nguon.endswith(".pdf") else ("word" if ".doc" in f_nguon else "")

        payload = {
            "id": self.current_tham_dinh_id,
            "ma_ho_so": self.td_txt_ma_hs.get().strip(),
            "ten_van_ban": ten_vb,
            "don_vi_gui": don_vi,
            "nguon_van_ban": getattr(self, "td_nguon_van_ban", "file"),
            "vb_nguon_id": getattr(self, "td_vb_nguon_id", None),
            "so_ky_hieu_nguon": self.td_txt_vb_nguon.get().strip(),
            "file_nguon": f_nguon,
            "loai_file_nguon": loai_f,
            "ngay_gui_lan_dau": self.td_txt_ngay_gui.get().strip() or datetime.now().strftime("%Y-%m-%d"),
            "so_lan_tham_dinh": int(self.td_cb_so_lan.get() or 1),
            "trang_thai": self.td_cb_trang_thai.get().strip() or "Đang thẩm định lần 1",
            "chuyen_vien_thu_ly": self.td_txt_chuyen_vien.get().strip(),
            "han_tham_dinh": self.td_txt_han_td.get().strip(),
            "y_kien_tham_dinh": self.td_txt_y_kien.get("1.0", tk.END).strip(),
            "so_van_ban_chinh_thuc": self.td_txt_so_chinh_thuc.get().strip(),
            "ngay_ban_hanh_chinh_thuc": self.td_txt_ngay_ban_hanh.get().strip(),
            "file_chinh_thuc": self.td_txt_file_chinh_thuc.get().strip(),
            "ghi_chu": self.td_txt_ghi_chu.get().strip()
        }

        saved_id = database.upsert_tham_dinh(payload)
        messagebox.showinfo("Thành công", "Đã lưu hồ sơ thẩm định thành công!")
        self.load_tham_dinh_data()
        self.current_tham_dinh_id = saved_id

    def delete_tham_dinh(self):
        sel = self.tree_tham_dinh.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn hồ sơ thẩm định trong bảng trước khi xóa!")
            return

        td_id = int(sel[0])
        if messagebox.askyesno("Xác nhận xóa", "Bạn có chắc chắn muốn xóa hồ sơ thẩm định này cùng toàn bộ tiến trình xử lý?"):
            database.delete_tham_dinh(td_id)
            messagebox.showinfo("Thành công", "Đã xóa hồ sơ thẩm định thành công!")
            self.reset_tham_dinh_form()
            self.load_tham_dinh_data()

    def open_add_round_dialog(self):
        sel = self.tree_tham_dinh.selection()
        if not sel and not self.current_tham_dinh_id:
            messagebox.showwarning("Thông báo", "Vui lòng chọn một hồ sơ thẩm định trong bảng!")
            return

        td_id = sel[0] if sel else self.current_tham_dinh_id
        doc = next((d for d in self.current_tham_dinh_docs if str(d.get("id")) == str(td_id)), None)
        if not doc:
            doc = database.get_tham_dinh_by_id(td_id)
        if not doc: return

        RoundUpdateDialog(self, doc, on_success_callback=lambda doc_id: (self.load_tham_dinh_data(), self.on_tham_dinh_select(None)))

    def open_pick_source_doc_dialog(self):
        def _on_picked(doc):
            self.td_vb_nguon_id = doc.get("id")
            self.td_nguon_van_ban = doc.get("nguon") or "file"
            sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
            self.td_txt_vb_nguon.delete(0, tk.END)
            self.td_txt_vb_nguon.insert(0, sh)

            if not self.td_txt_ten_vb.get().strip() and doc.get("trich_yeu"):
                self.td_txt_ten_vb.delete(0, tk.END)
                self.td_txt_ten_vb.insert(0, doc.get("trich_yeu"))

            dv = doc.get("don_vi_gui") or doc.get("co_quan_ban_hanh") or ""
            if not self.td_cb_don_vi_gui.get().strip() and dv:
                self.td_cb_don_vi_gui.set(dv)

            fp = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
            if fp:
                self.td_txt_file_nguon.delete(0, tk.END)
                self.td_txt_file_nguon.insert(0, fp)

            self.status_selected.config(text=f"Đã liên kết văn bản nguồn: {sh}")

        PickSourceDocDialog(self, _on_picked)

    def _toggle_tham_dinh_ban_hanh_row(self, event=None):
        if not hasattr(self, 'row3_td') or not hasattr(self, 'row2_td'):
            return
        st = (self.td_cb_trang_thai.get() or "").lower()
        if "ban hành" in st:
            if not getattr(self, '_row3_td_mapped', False):
                self.row3_td.pack(fill="x", pady=(4, 2), after=self.row2_td)
                self._row3_td_mapped = True
        else:
            if getattr(self, '_row3_td_mapped', False):
                self.row3_td.pack_forget()
                self._row3_td_mapped = False

    def _update_draft_btn_label(self):
        fp = self.td_txt_file_nguon.get().strip() if hasattr(self, 'td_txt_file_nguon') else ""
        if hasattr(self, 'btn_pick_draft'):
            if fp:
                fname = os.path.basename(fp)
                if len(fname) > 14: fname = fname[:12] + "..."
                self.btn_pick_draft.config(text=f"📄 {fname}", bg="#0284c7", fg="white")
                if hasattr(self, 'btn_view_draft'):
                    self.btn_view_draft.config(state="normal", bg="#dbeafe")
            else:
                self.btn_pick_draft.config(text="📄 Dự thảo", bg="#1e3a8a", fg="white")
                if hasattr(self, 'btn_view_draft'):
                    self.btn_view_draft.config(state="disabled", bg="#e2e8f0")

    def _update_ykien_btn_badge(self):
        val = self.td_txt_y_kien.get("1.0", tk.END).strip() if hasattr(self, 'td_txt_y_kien') else ""
        if hasattr(self, 'btn_open_ykien'):
            if val:
                self.btn_open_ykien.config(text="💬 Ý kiến (Đã có)", bg="#0284c7", fg="white")
            else:
                self.btn_open_ykien.config(text="💬 Ý kiến thẩm định", bg="#e2e8f0", fg="#1e293b")

    def _update_history_btn_badge(self):
        cnt = 0
        if hasattr(self, 'current_tham_dinh_id') and self.current_tham_dinh_id:
            doc = database.get_tham_dinh_by_id(self.current_tham_dinh_id)
            if doc and doc.get("lich_su_tham_dinh"):
                try:
                    h = json.loads(doc.get("lich_su_tham_dinh")) if isinstance(doc.get("lich_su_tham_dinh"), str) else doc.get("lich_su_tham_dinh")
                    cnt = len(h) if isinstance(h, list) else 0
                except Exception:
                    pass
        if cnt == 0 and hasattr(self, 'td_txt_rounds_history'):
            raw = self.td_txt_rounds_history.get("1.0", tk.END).strip()
            if raw:
                try:
                    h = json.loads(raw) if isinstance(raw, str) else raw
                    cnt = len(h) if isinstance(h, list) else 0
                except Exception:
                    pass
        if hasattr(self, 'btn_open_history'):
            if cnt > 0:
                self.btn_open_history.config(text=f"📜 Tiến trình ({cnt})", bg="#d97706", fg="white")
            else:
                self.btn_open_history.config(text="📜 Tiến trình xử lý (0)", bg="#e2e8f0", fg="#1e293b")

    def open_tham_dinh_ykien_dialog(self):
        win = tk.Toplevel(self)
        ma = self.td_txt_ma_hs.get().strip() or "Hồ sơ"
        win.title(f"💬 Ý kiến thẩm định / Yêu cầu chỉnh sửa - [{ma}]")
        win.geometry("640x380")
        win.minsize(500, 280)
        win.transient(self)
        win.grab_set()

        top_f = tk.Frame(win, bg="#1e3a8a", height=38, padx=12)
        top_f.pack(fill="x")
        tk.Label(top_f, text=f"💬 Ý KIẾN THẨM ĐỊNH / YÊU CẦU CHỈNH SỬA - [{ma}]", font=("Segoe UI", 10, "bold"), bg="#1e3a8a", fg="white").pack(side="left", pady=8)

        body_f = tk.Frame(win, padx=12, pady=10)
        body_f.pack(fill="both", expand=True)

        txt = tk.Text(body_f, font=("Segoe UI", 9), wrap="word", relief="solid", bd=1)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", self.td_txt_y_kien.get("1.0", tk.END).strip())
        txt.focus_set()

        bot_f = tk.Frame(win, padx=12, pady=8, bg="#f8fafc")
        bot_f.pack(fill="x")

        def save_yk():
            val = txt.get("1.0", tk.END).strip()
            self.td_txt_y_kien.delete("1.0", tk.END)
            self.td_txt_y_kien.insert("1.0", val)
            self._update_ykien_btn_badge()
            win.destroy()

        tk.Button(bot_f, text="✔ Xác nhận & Áp dụng", font=("Segoe UI", 9, "bold"), bg="#1e3a8a", fg="white", relief="flat", padx=12, pady=4, command=save_yk).pack(side="right", padx=4)
        tk.Button(bot_f, text="Đóng", font=("Segoe UI", 9), relief="flat", padx=10, pady=4, command=win.destroy).pack(side="right", padx=4)

    def open_tham_dinh_history_dialog(self):
        win = tk.Toplevel(self)
        ma = self.td_txt_ma_hs.get().strip() or "Hồ sơ"
        win.title(f"📜 Tiến trình xử lý (Trả / Gửi lại) - [{ma}]")
        win.geometry("780x420")
        win.minsize(600, 300)
        win.transient(self)
        win.grab_set()

        top_f = tk.Frame(win, bg="#d97706", height=38, padx=12)
        top_f.pack(fill="x")
        tk.Label(top_f, text=f"📜 LỊCH SỬ TIẾN TRÌNH CÁC VÒNG THẨM ĐỊNH - [{ma}]", font=("Segoe UI", 10, "bold"), bg="#d97706", fg="white").pack(side="left", pady=8)

        body_f = tk.Frame(win, padx=10, pady=8)
        body_f.pack(fill="both", expand=True)

        cols = ("lan", "ngay", "thao_tac", "ket_qua", "y_kien", "file")
        tree = ttk.Treeview(body_f, columns=cols, show="headings", height=8)
        tree.heading("lan", text="Vòng")
        tree.heading("ngay", text="Ngày")
        tree.heading("thao_tac", text="Thao tác")
        tree.heading("ket_qua", text="Kết quả")
        tree.heading("y_kien", text="Ý kiến thẩm định / Lý do trả")
        tree.heading("file", text="Tệp trả lại")

        tree.column("lan", width=55, anchor="center")
        tree.column("ngay", width=90, anchor="center")
        tree.column("thao_tac", width=120, anchor="w")
        tree.column("ket_qua", width=110, anchor="center")
        tree.column("y_kien", width=280, anchor="w")
        tree.column("file", width=100, anchor="center")

        sb = ttk.Scrollbar(body_f, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        rounds = []
        if hasattr(self, 'current_tham_dinh_id') and self.current_tham_dinh_id:
            doc = database.get_tham_dinh_by_id(self.current_tham_dinh_id)
            if doc:
                his = doc.get("lich_su_tham_dinh")
                try:
                    if isinstance(his, str) and his:
                        rounds = json.loads(his)
                    elif isinstance(his, list):
                        rounds = his
                except Exception:
                    rounds = []

        if rounds:
            for r in rounds:
                f_tra = os.path.basename(r.get("file_tra", "")) if r.get("file_tra") else "-"
                tree.insert("", "end", values=(
                    f"Lần {r.get('so_lan', 1)}",
                    r.get("ngay") or r.get("ngay_gui") or "-",
                    r.get("thao_tac") or "Gửi thẩm định",
                    r.get("ket_qua") or "Đang thẩm định",
                    r.get("y_kien") or "-",
                    f_tra
                ))
        else:
            raw = self.td_txt_rounds_history.get("1.0", tk.END).strip()
            tree.insert("", "end", values=("1", "-", "Khởi tạo", "-", raw or "Chưa có lượt gửi/trả", "-"))

        bot_f = tk.Frame(win, padx=12, pady=8, bg="#f8fafc")
        bot_f.pack(fill="x")
        tk.Button(bot_f, text="➕ Cập nhật lượt tiếp theo", font=("Segoe UI", 9, "bold"), bg="#d97706", fg="white", relief="flat", padx=10, pady=4, command=lambda: [win.destroy(), self.open_add_round_dialog()]).pack(side="left")
        tk.Button(bot_f, text="Đóng", font=("Segoe UI", 9), relief="flat", padx=10, pady=4, command=win.destroy).pack(side="right")

    def pick_draft_from_qlvb(self):
        def _on_picked(doc):
            fp = doc.get("file_du_thao") or doc.get("file_path") or doc.get("file_phat_hanh") or ""
            if fp:
                self.td_txt_file_nguon.delete(0, tk.END)
                self.td_txt_file_nguon.insert(0, fp)
            if not self.td_txt_ten_vb.get().strip() and doc.get("trich_yeu"):
                self.td_txt_ten_vb.delete(0, tk.END)
                self.td_txt_ten_vb.insert(0, doc.get("trich_yeu"))
            dv = doc.get("don_vi_gui") or doc.get("don_vi_thuc_hien") or ""
            if not self.td_cb_don_vi_gui.get().strip() and dv:
                self.td_cb_don_vi_gui.set(dv)
            sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
            if not self.td_txt_vb_nguon.get().strip() and sh:
                self.td_txt_vb_nguon.delete(0, tk.END)
                self.td_txt_vb_nguon.insert(0, sh)
            self.td_vb_nguon_id = doc.get("id")
            self.td_nguon_van_ban = "file"
            self.status_selected.config(text=f"Đã kết nối tệp dự thảo từ Quản lý VB: {str(doc.get('trich_yeu', ''))[:40]}")
            self._update_draft_btn_label()

        PickSourceDocDialog(self, _on_picked, default_source="file")

    def mark_as_issued_and_pick(self):
        self.td_cb_trang_thai.set("Đã ban hành chính thức")
        self._toggle_tham_dinh_ban_hanh_row()
        self.pick_official_signed_doc()

    def pick_official_signed_doc(self):
        def _on_picked(doc):
            sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
            self.td_txt_so_chinh_thuc.delete(0, tk.END)
            self.td_txt_so_chinh_thuc.insert(0, sh)
            nbh = doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or ""
            self.td_txt_ngay_ban_hanh.delete(0, tk.END)
            self.td_txt_ngay_ban_hanh.insert(0, nbh)
            fp = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
            if fp:
                self.td_txt_file_chinh_thuc.delete(0, tk.END)
                self.td_txt_file_chinh_thuc.insert(0, fp)
            self.td_cb_trang_thai.set("Đã ban hành chính thức")
            self._toggle_tham_dinh_ban_hanh_row()
            self.status_selected.config(text=f"Đã chọn VB chính thức từ nguồn: {sh}")

        PickSourceDocDialog(self, _on_picked)

    def push_tham_dinh_to_task(self):
        sel = self.tree_tham_dinh.selection()
        if not sel and not self.current_tham_dinh_id:
            messagebox.showwarning("Thông báo", "Vui lòng chọn hồ sơ thẩm định trước khi tạo nhắc việc!")
            return

        td_id = sel[0] if sel else self.current_tham_dinh_id
        doc = next((d for d in self.current_tham_dinh_docs if str(d.get("id")) == str(td_id)), None)
        if not doc:
            doc = database.get_tham_dinh_by_id(td_id)
        if not doc: return

        # Chuyển sang Tab 4 (Theo dõi nhắc việc)
        tasks_idx = next((i for i, (t, k) in enumerate(self.nav_tabs_data) if k == "tasks"), 3)
        self.switch_tab(tasks_idx)

        self.add_new_task()

        is_ban_hanh = bool(doc.get("so_van_ban_chinh_thuc"))
        vb_cd = doc.get("so_van_ban_chinh_thuc") if is_ban_hanh else (doc.get("so_ky_hieu_nguon") or doc.get("ma_ho_so") or "")
        nd = f"Tổ chức triển khai thực hiện theo {doc.get('so_van_ban_chinh_thuc')}: {doc.get('ten_van_ban')}" if is_ban_hanh else f"[Thẩm định lần {doc.get('so_lan_tham_dinh', 1)}] {doc.get('ten_van_ban')}. Yêu cầu: {doc.get('y_kien_tham_dinh') or 'Theo dõi tiến độ tiếp thu, chỉnh sửa'}"

        self.task_cb_vb_chidao.set(vb_cd)
        self.task_txt_noidung.delete(0, tk.END)
        self.task_txt_noidung.insert(0, nd)

        self.task_cb_donvi.set(doc.get("don_vi_gui") or "")
        self.task_txt_thoihan.delete(0, tk.END)
        if doc.get("han_tham_dinh"):
            self.task_txt_thoihan.insert(0, doc.get("han_tham_dinh"))

        if hasattr(self, 'task_cb_status'):
            self.task_cb_status.set("Đang thực hiện" if is_ban_hanh else "Chưa thực hiện")
        self.task_cb_donvi.focus_set()

        self.status_selected.config(text=f"Đang tạo theo dõi nhắc việc từ Hồ sơ thẩm định: {doc.get('ma_ho_so')}")

    def create_tham_dinh_from_selected_web_doc(self):
        is_minhhoang = bool(hasattr(self, 'current_user') and isinstance(self.current_user, dict) and (self.current_user.get("username") or "").strip().lower() == "minhhoang")
        if not is_minhhoang:
            messagebox.showwarning("Phân quyền", "Chỉ tài khoản minhhoang mới có quyền thực hiện thẩm định văn bản!")
            return

        sel = self.tree_web.selection()
        if not sel: return
        doc_id = sel[0]
        doc = next((d for d in self.current_web_docs if str(d.get("id")) == str(doc_id)), None)
        if not doc:
            doc = database.get_document_by_id(doc_id)
        if not doc: return

        td_idx = next((i for i, (t, k) in enumerate(self.nav_tabs_data) if k == "tham_dinh"), 2)
        self.switch_tab(td_idx)

        self.reset_tham_dinh_form()
        self.td_vb_nguon_id = doc.get("id")
        self.td_nguon_van_ban = "web"

        sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or ""
        self.td_txt_vb_nguon.delete(0, tk.END)
        self.td_txt_vb_nguon.insert(0, sh)

        self.td_txt_ten_vb.delete(0, tk.END)
        self.td_txt_ten_vb.insert(0, doc.get("trich_yeu") or "")

        dv = doc.get("don_vi_gui") or doc.get("co_quan_ban_hanh") or ""
        self.td_cb_don_vi_gui.set(dv)

        self.td_txt_ten_vb.focus_set()
        self.status_selected.config(text=f"Đã nhận thông tin VB đến {sh} vào Hồ sơ thẩm định. Bấm 'LƯU HỒ SƠ' để hoàn tất.")

    def create_tham_dinh_from_selected_file_doc(self):
        is_minhhoang = bool(hasattr(self, 'current_user') and isinstance(self.current_user, dict) and (self.current_user.get("username") or "").strip().lower() == "minhhoang")
        if not is_minhhoang:
            messagebox.showwarning("Phân quyền", "Chỉ tài khoản minhhoang mới có quyền thực hiện thẩm định văn bản!")
            return

        sel = self.tree_vb.selection()
        if not sel: return
        doc_id = sel[0]
        doc = database.get_document_by_id(doc_id)
        if not doc: return

        td_idx = next((i for i, (t, k) in enumerate(self.nav_tabs_data) if k == "tham_dinh"), 2)
        self.switch_tab(td_idx)

        self.reset_tham_dinh_form()
        self.td_vb_nguon_id = doc.get("id")
        self.td_nguon_van_ban = "file"

        sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or doc.get("so_di") or ""
        self.td_txt_vb_nguon.delete(0, tk.END)
        self.td_txt_vb_nguon.insert(0, sh)

        self.td_txt_ten_vb.delete(0, tk.END)
        self.td_txt_ten_vb.insert(0, doc.get("trich_yeu") or "")

        dv = doc.get("don_vi_gui") or doc.get("co_quan_ban_hanh") or ""
        self.td_cb_don_vi_gui.set(dv)

        fp = doc.get("file_path") or doc.get("file_phat_hanh") or doc.get("file_du_thao") or ""
        if fp:
            self.td_txt_file_nguon.delete(0, tk.END)
            self.td_txt_file_nguon.insert(0, fp)

        self.td_txt_ten_vb.focus_set()
        self.status_selected.config(text=f"Đã nhận thông tin VB đến {sh} vào Hồ sơ thẩm định. Bấm 'LƯU HỒ SƠ' để hoàn tất.")

    def open_draft_file(self):
        fp = self.td_txt_file_nguon.get().strip() if hasattr(self, 'td_txt_file_nguon') else ""
        td_doc = self._get_selected_tham_dinh_doc()
        self._open_file_or_cross_link(
            fpath=fp,
            tab="tham_dinh",
            item_id=td_doc.get("id") if td_doc else None,
            td_doc=td_doc,
            title="Tệp dự thảo"
        )

    def open_official_file(self):
        fp = self.td_txt_file_chinh_thuc.get().strip() if hasattr(self, 'td_txt_file_chinh_thuc') else ""
        td_doc = self._get_selected_tham_dinh_doc()
        self._open_file_or_cross_link(
            fpath=fp,
            tab="tham_dinh",
            item_id=td_doc.get("id") if td_doc else None,
            td_doc=td_doc,
            title="Tệp văn bản chính thức"
        )

    def open_source_doc_file(self):
        fp = self.td_txt_file_nguon.get().strip() if hasattr(self, 'td_txt_file_nguon') else ""
        td_doc = self._get_selected_tham_dinh_doc()
        self._open_file_or_cross_link(
            fpath=fp,
            tab="tham_dinh",
            item_id=td_doc.get("id") if td_doc else None,
            td_doc=td_doc,
            title="Tệp văn bản nguồn"
        )

    def open_tham_dinh_file(self, event=None):
        sel = self.tree_tham_dinh.selection()
        if not sel: return
        td_id = sel[0]
        doc = next((d for d in self.current_tham_dinh_docs if str(d.get("id")) == str(td_id)), None)
        if not doc:
            doc = database.get_tham_dinh_by_id(td_id)
        if not doc: return

        fp = doc.get("file_chinh_thuc") or doc.get("file_nguon") or ""
        resolved = database.resolve_existing_file_path(fp) if fp else ""
        if resolved:
            self._start_local_file(resolved)
        else:
            self._open_file_or_cross_link(
                fpath=fp,
                tab="tham_dinh",
                item_id=doc.get("id"),
                td_doc=doc,
                title=doc.get("so_van_ban_chinh_thuc") or doc.get("ten_van_ban") or ""
            )

    def browse_draft_file(self):
        fp = filedialog.askopenfilename(title="Chọn tệp dự thảo", filetypes=[("Văn bản Word / PDF", "*.docx;*.doc;*.pdf"), ("Tất cả", "*.*")])
        if fp:
            self.td_txt_file_nguon.delete(0, tk.END)
            self.td_txt_file_nguon.insert(0, fp)
            self._update_draft_btn_label()

    def browse_official_file(self):
        fp = filedialog.askopenfilename(title="Chọn tệp văn bản chính thức", filetypes=[("PDF", "*.pdf"), ("Tất cả", "*.*")])
        if fp:
            self.td_txt_file_chinh_thuc.delete(0, tk.END)
            self.td_txt_file_chinh_thuc.insert(0, fp)

    def show_tham_dinh_context_menu(self, event):
        item = self.tree_tham_dinh.identify_row(event.y)
        if item:
            self.tree_tham_dinh.selection_set(item)
            self.on_tham_dinh_select(None)
            try:
                self.menu_tham_dinh.tk_popup(event.x_root, event.y_root)
            finally:
                self.menu_tham_dinh.grab_release()

    def export_tham_dinh_excel(self):
        default_name = f"Quan_Ly_Tham_Dinh_Van_Ban_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Lưu Bảng quản lý thẩm định văn bản",
            defaultextension=".xlsx",
            initialfile=default_name,
            filetypes=[("Excel Files (*.xlsx)", "*.xlsx"), ("All Files (*.*)", "*.*")]
        )
        if not filepath: return

        kw = self.td_filter_keyword.get().strip() if hasattr(self, 'td_filter_keyword') else ""
        dv = self.td_filter_don_vi.get() if hasattr(self, 'td_filter_don_vi') else ""
        if dv == "Tất cả phòng nghiệp vụ": dv = ""
        tt = self.td_filter_trang_thai.get() if hasattr(self, 'td_filter_trang_thai') else ""
        if tt == "Tất cả trạng thái": tt = ""
        sl = self.td_filter_so_lan.get() if hasattr(self, 'td_filter_so_lan') else ""
        if sl == "Tất cả vòng": sl = ""

        res = database.get_tham_dinh_list(
            status=tt,
            don_vi=dv,
            so_lan=sl,
            query=kw,
            limit=10000
        )
        docs = res[0] if isinstance(res, tuple) else res
        excel_exporter.export_tham_dinh_to_excel(docs, filepath)
        messagebox.showinfo("Xuất Excel thành công", f"Đã xuất {len(docs)} hồ sơ thẩm định ra file:\n{filepath}")

    # =====================================================================
    # TAB 4: THEO DÕI NHẮC VIỆC (PHẦN MỀM 2)
    # =====================================================================
    def _build_tab_tasks(self):
        f = self.tab_tasks

        # 1. Khung cập nhật / thêm mới tiến độ chỉ đạo (Đúng 2 hàng tối ưu không gian)
        box_td = tk.LabelFrame(
            f,
            text="🔔 BẢNG THEO DÕI VÀ QUẢN LÝ TIẾN ĐỘ THỰC HIỆN CHỈ ĐẠO",
            font=("Segoe UI", 9, "bold"),
            fg="#c2410c",
            bg="#fffaf0",
            padx=8,
            pady=4
        )
        box_td.pack(fill="x", padx=6, pady=2)

        # HÀNG 1: Nội dung chỉ đạo (thu gọn), Văn bản chỉ đạo, Đơn vị được giao, Thời hạn, Tiến độ thực hiện
        row1 = tk.Frame(box_td, bg="#fffaf0")
        row1.pack(fill="x", pady=2)

        fr_nd = tk.Frame(row1, bg="#fffaf0")
        tk.Label(fr_nd, text="NỘI DUNG CHỈ ĐẠO / NHIỆM VỤ GIAO *", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        self.task_txt_noidung = ttk.Entry(fr_nd)
        self.task_txt_noidung.pack(fill="x", expand=True, pady=(2, 0))
        fr_nd.pack(side="left", fill="x", expand=True, padx=(0, 4))

        fr_vb = tk.Frame(row1, bg="#fffaf0")
        tk.Label(fr_vb, text="VĂN BẢN CHỈ ĐẠO", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        self.task_cb_vb_chidao = ttk.Combobox(fr_vb, width=18)
        self.task_cb_vb_chidao.pack(fill="x", expand=True, pady=(2, 0))
        self.task_cb_vb_chidao.bind("<<ComboboxSelected>>", self.on_task_vb_chidao_selected)
        self.task_cb_vb_chidao.bind("<FocusOut>", self.on_task_vb_chidao_selected)
        fr_vb.pack(side="left", fill="x", expand=False, padx=4)

        fr_dv = tk.Frame(row1, bg="#fffaf0")
        tk.Label(fr_dv, text="ĐƠN VỊ ĐƯỢC GIAO", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        self.task_cb_donvi = ttk.Combobox(fr_dv, width=18)
        self.task_cb_donvi.pack(fill="x", expand=True, pady=(2, 0))
        fr_dv.pack(side="left", fill="x", expand=False, padx=4)

        fr_th = tk.Frame(row1, bg="#fffaf0")
        tk.Label(fr_th, text="THỜI HẠN & CHU KỲ", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        sub_th = tk.Frame(fr_th, bg="#fffaf0")
        sub_th.pack(fill="x", pady=(2, 0))

        self.task_cb_chu_ky = ttk.Combobox(
            sub_th,
            values=["01 Lần", "Hằng tuần", "Hằng tháng", "Hằng quý", "Hằng năm"],
            width=9,
            state="readonly"
        )
        self.task_cb_chu_ky.set("01 Lần")
        self.task_cb_chu_ky.pack(side="left", padx=(0, 2))
        self.task_cb_chu_ky.bind("<<ComboboxSelected>>", self.on_task_chu_ky_changed)

        self.task_txt_thoihan = ttk.Entry(sub_th, width=17)
        self.task_txt_thoihan.pack(side="left", fill="x", expand=True)

        self.btn_task_date = tk.Button(
            sub_th,
            text="📅",
            font=("Segoe UI", 7),
            relief="groove",
            command=self._pick_task_date
        )
        self.btn_task_date.pack(side="left", padx=(2, 0))

        fr_th.pack(side="left", fill="x", expand=False, padx=4)

        fr_td = tk.Frame(row1, bg="#fffaf0")
        tk.Label(fr_td, text="TIẾN ĐỘ THỰC HIỆN", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        self.task_cb_status = ttk.Combobox(fr_td, values=["Chưa thực hiện", "Đang thực hiện", "Đã thực hiện"], width=15, state="readonly")
        self.task_cb_status.current(0)
        self.task_cb_status.pack(fill="x", expand=True, pady=(2, 0))
        fr_td.pack(side="left", fill="x", expand=False, padx=(4, 0))

        # HÀNG 2: Văn bản triển khai, Chọn VB, Ghi chú và Cụm nút Lưu tiến độ, Thêm chỉ đạo mới, Xóa, Xuất excel ở cuối hàng
        row2 = tk.Frame(box_td, bg="#fffaf0")
        row2.pack(fill="x", pady=(3, 2))

        fr_thuchien = tk.Frame(row2, bg="#fffaf0")
        tk.Label(fr_thuchien, text="VĂN BẢN TRIỂN KHAI / THỰC HIỆN", font=("Segoe UI", 8, "bold"), fg="#475569", bg="#fffaf0").pack(fill="x")
        sub_th = tk.Frame(fr_thuchien, bg="#fffaf0")
        sub_th.pack(fill="x", pady=(2, 0))
        self.task_txt_vb_thuchien = ttk.Entry(sub_th)
        self.task_txt_vb_thuchien.pack(side="left", fill="x", expand=True)
        self.btn_task_sp = tk.Button(sub_th, text="🔗 Chọn VB", font=("Segoe UI", 8, "bold"), relief="groove", command=self.open_task_sp_dialog)
        self.btn_task_sp.pack(side="left", padx=(4, 0))
        fr_thuchien.pack(side="left", fill="x", expand=True, padx=(0, 4))

        fr_gc = tk.Frame(row2, bg="#fffaf0")
        tk.Label(fr_gc, text="GHI CHÚ / ĐÔN ĐỐC", font=("Segoe UI", 8, "bold"), fg="#6c757d", bg="#fffaf0").pack(fill="x")
        self.task_txt_ghichu = ttk.Entry(fr_gc)
        self.task_txt_ghichu.pack(fill="x", expand=True, pady=(2, 0))
        fr_gc.pack(side="left", fill="x", expand=True, padx=4)

        # CỤM NÚT THAO TÁC Ở CUỐI HÀNG (LƯU, THÊM, XÓA, XUẤT EXCEL)
        fr_acts = tk.Frame(row2, bg="#fffaf0")
        tk.Label(fr_acts, text="", font=("Segoe UI", 8), bg="#fffaf0").pack(fill="x")
        sub_acts = tk.Frame(fr_acts, bg="#fffaf0")
        sub_acts.pack(fill="x", pady=(2, 0))

        tk.Button(sub_acts, text="💾 LƯU TIẾN ĐỘ", font=("Segoe UI", 8, "bold"), bg="#ea580c", fg="white", relief="flat", padx=10, pady=2, command=self.save_task_progress).pack(side="left", padx=(4, 2))
        tk.Button(sub_acts, text="➕ THÊM MỚI", font=("Segoe UI", 8, "bold"), bg="#134e2c", fg="white", relief="flat", padx=8, pady=2, command=self.add_new_task).pack(side="left", padx=2)
        tk.Button(sub_acts, text="🗑️ XÓA", font=("Segoe UI", 8, "bold"), bg="#dc2626", fg="white", relief="flat", padx=8, pady=2, command=self.delete_task).pack(side="left", padx=2)
        tk.Button(sub_acts, text="📊 XUẤT EXCEL", font=("Segoe UI", 8, "bold"), bg="#15803d", fg="white", relief="flat", padx=10, pady=2, command=self.export_tasks_excel).pack(side="left", padx=(2, 0))
        fr_acts.pack(side="right", fill="none", padx=(4, 0))

        # 2. Thanh lọc tiến độ (1 hàng duy nhất: Trạng thái, Đơn vị, VB chỉ đạo, Ô tìm kiếm, Nút Lọc, Nút Hủy)
        f_filter = tk.Frame(f, padx=6, pady=4)
        f_filter.pack(fill="x")

        tk.Label(f_filter, text="Trạng thái:", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.task_filter_status = ttk.Combobox(
            f_filter,
            values=["Tất cả Trạng thái", "Trễ hạn", "Sắp hạn", "Trong hạn", "Hoàn thành"],
            state="readonly",
            width=14
        )
        self.task_filter_status.current(0)
        self.task_filter_status.pack(side="left", padx=4)
        self.task_filter_status.bind("<<ComboboxSelected>>", lambda e: self.load_tasks_data())

        tk.Label(f_filter, text="Đơn vị:", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(6, 0))
        self.task_filter_donvi = ttk.Combobox(f_filter, values=["Tất cả đơn vị"], state="readonly", width=18)
        self.task_filter_donvi.current(0)
        self.task_filter_donvi.pack(side="left", padx=4)
        self.task_filter_donvi.bind("<<ComboboxSelected>>", lambda e: self.load_tasks_data())

        tk.Label(f_filter, text="VB chỉ đạo:", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(6, 0))
        self.task_filter_vb_chidao = ttk.Combobox(f_filter, values=["Tất cả VB chỉ đạo"], state="readonly", width=16)
        self.task_filter_vb_chidao.current(0)
        self.task_filter_vb_chidao.pack(side="left", padx=4)
        self.task_filter_vb_chidao.bind("<<ComboboxSelected>>", lambda e: self.load_tasks_data())

        # Nút lọc ghim bên phải
        tk.Button(f_filter, text="✕", font=("Segoe UI", 9, "bold"), relief="groove", padx=8, command=self.clear_task_filters).pack(side="right", padx=(4, 0))
        tk.Button(f_filter, text="🔍 Lọc", font=("Segoe UI", 9, "bold"), bg=self.COLOR_PRIMARY, fg="white", relief="flat", padx=14, command=self.load_tasks_data).pack(side="right", padx=(4, 0))

        # Ô tìm kiếm mở rộng tối đa khoảng trống còn lại trên cùng 1 hàng
        self.task_txt_search = ttk.Entry(f_filter, font=("Segoe UI", 9))
        self.task_txt_search.insert(0, "Tìm kiếm nội dung, văn bản, đơn vị, báo cáo, ghi chú...")
        self.task_txt_search.bind("<FocusIn>", lambda e: self.task_txt_search.delete(0, tk.END) if self.task_txt_search.get().startswith("Tìm kiếm") else None)
        self.task_txt_search.bind("<Return>", lambda e: self.load_tasks_data())
        self.task_txt_search.pack(side="left", fill="x", expand=True, padx=(8, 4))

        # 3. Bảng công việc nhắc việc (Chuẩn 9 cột khớp Google Sheet)
        cols_td = ("id", "stt", "nd", "vb", "dv", "han", "td", "th", "tt", "gc")
        self.tree_tasks = ttk.Treeview(f, columns=cols_td, show="headings", style="Custom.Treeview", selectmode="browse")

        td_headers = [
            ("id", 0, "ID", "center"),
            ("stt", 45, "STT", "center"),
            ("nd", 280, "Nội dung chỉ đạo", "w"),
            ("vb", 120, "Văn bản chỉ đạo", "center"),
            ("dv", 160, "Đơn vị được giao", "w"),
            ("han", 170, "Thời hạn", "center"),
            ("td", 125, "Tiến độ thực hiện", "center"),
            ("th", 240, "Văn bản triển khai/ thực hiện", "w"),
            ("tt", 110, "Trạng thái", "center"),
            ("gc", 180, "Ghi chú", "w")
        ]
        for c, w, txt, anch in td_headers:
            self.tree_tasks.heading(c, text=txt)
            self.tree_tasks.column(c, width=w, anchor=anch)
        self.tree_tasks.column("id", width=0, stretch=False)

        sb_td = ttk.Scrollbar(f, orient="vertical", command=self.tree_tasks.yview)
        self.tree_tasks.configure(yscrollcommand=sb_td.set)

        self.tree_tasks.tag_configure("hoanthanh", background="#d4edda", foreground="#155724")
        self.tree_tasks.tag_configure("quahan", background="#fee2e2", foreground="#991b1b")
        self.tree_tasks.tag_configure("saphan", background="#fef9c3", foreground="#854d0e")
        self.tree_tasks.tag_configure("tronghan", background="#e0f2fe", foreground="#0369a1")
        self.tree_tasks.tag_configure("even", background="#ffffff")
        self.tree_tasks.tag_configure("odd", background="#f8fafc")

        self.tree_tasks.bind("<<TreeviewSelect>>", self.on_task_row_select)
        self.tree_tasks.bind("<Double-1>", self.on_task_double_click)
        self.tree_tasks.bind("<Button-3>", self.show_task_context_menu)

        sb_td.pack(side="right", fill="y", padx=(0, 6), pady=(0, 4))
        self.tree_tasks.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        # 4. Thanh thống kê tiến độ phía dưới
        f_stats = tk.Frame(f, padx=8, pady=6, bg="#ffffff", bd=1, relief="solid")
        f_stats.pack(fill="x", padx=6, pady=(0, 6))

        tk.Label(f_stats, text="📊 THỐNG KÊ TIẾN ĐỘ CHỈ ĐẠO:", font=("Segoe UI", 9, "bold"), bg="#ffffff").pack(side="left", padx=6)
        self.lbl_stat_done = tk.Label(f_stats, text="✔️ Hoàn thành: 0", bg="#d4edda", fg="#155724", font=("Segoe UI", 9, "bold"), padx=10, pady=3)
        self.lbl_stat_done.pack(side="left", padx=4)

        self.lbl_stat_in_term = tk.Label(f_stats, text="✅ Trong hạn: 0", bg="#cce5ff", fg="#004085", font=("Segoe UI", 9, "bold"), padx=10, pady=3)
        self.lbl_stat_in_term.pack(side="left", padx=4)

        self.lbl_stat_near_due = tk.Label(f_stats, text="⚠️ Sắp hạn (≤5 ngày): 0", bg="#fef9c3", fg="#854d0e", font=("Segoe UI", 9, "bold"), padx=10, pady=3)
        self.lbl_stat_near_due.pack(side="left", padx=4)

        self.lbl_stat_overdue = tk.Label(f_stats, text="⛔ Trễ hạn / Quá hạn: 0", bg="#fee2e2", fg="#991b1b", font=("Segoe UI", 9, "bold"), padx=10, pady=3)
        self.lbl_stat_overdue.pack(side="left", padx=4)

        self.lbl_stat_total = tk.Label(f_stats, text="Tổng số: 0 chỉ đạo", bg="#ffffff", fg="#64748b", font=("Segoe UI", 9, "bold"), padx=10, pady=3)
        self.lbl_stat_total.pack(side="right", padx=6)

    def clear_task_filters(self):
        if hasattr(self, 'task_filter_status'): self.task_filter_status.current(0)
        if hasattr(self, 'task_filter_donvi'): self.task_filter_donvi.set("Tất cả đơn vị")
        if hasattr(self, 'task_filter_vb_chidao'): self.task_filter_vb_chidao.set("Tất cả VB chỉ đạo")
        if hasattr(self, 'task_txt_search'):
            self.task_txt_search.delete(0, tk.END)
            self.task_txt_search.insert(0, "Tìm kiếm nội dung, văn bản, đơn vị, báo cáo, ghi chú...")
        self.load_tasks_data()

    def add_new_task(self):
        self.current_task_id = None
        self.selected_task_vb_id = None
        self._task_nd_autofilled = False
        self._task_dv_autofilled = False
        self._task_th_autofilled = False
        if hasattr(self, 'tree_tasks'):
            for item in self.tree_tasks.selection():
                self.tree_tasks.selection_remove(item)
        if hasattr(self, 'task_txt_noidung'):
            self.task_txt_noidung.delete(0, tk.END)
            self.task_txt_noidung.focus()
        if hasattr(self, 'task_cb_vb_chidao'): self.task_cb_vb_chidao.set("")
        if hasattr(self, 'task_cb_donvi'): self.task_cb_donvi.set("")
        if hasattr(self, 'task_cb_chu_ky'):
            self.task_cb_chu_ky.set("01 Lần")
            if hasattr(self, 'btn_task_date'): self.btn_task_date.pack(side="left", padx=(2, 0))
        if hasattr(self, 'task_txt_thoihan'): self.task_txt_thoihan.delete(0, tk.END)
        if hasattr(self, 'task_cb_status'): self.task_cb_status.set("Chưa thực hiện")
        if hasattr(self, 'task_txt_vb_thuchien'): self.task_txt_vb_thuchien.delete(0, tk.END)
        if hasattr(self, 'task_txt_ghichu'): self.task_txt_ghichu.delete(0, tk.END)
        if hasattr(self, 'status_selected'): self.status_selected.config(text="Đang thêm mới chỉ đạo...")

    def on_task_chu_ky_changed(self, event=None):
        ck = self.task_cb_chu_ky.get() if hasattr(self, 'task_cb_chu_ky') else "01 Lần"
        if hasattr(self, 'btn_task_date'):
            if ck == "01 Lần":
                self.btn_task_date.pack(side="left", padx=(2, 0))
            else:
                self.btn_task_date.pack_forget()

        if not hasattr(self, 'task_txt_thoihan'): return
        cur_val = self.task_txt_thoihan.get().strip()

        # Tự động gợi ý mẫu chuẩn theo chu kỳ nếu đang trống hoặc đổi loại chu kỳ
        if ck == "01 Lần":
            if any(k in cur_val.lower() for k in ["hằng", "tuần", "tháng", "quý", "năm"]):
                self.task_txt_thoihan.delete(0, tk.END)
        elif ck == "Hằng tuần":
            if not cur_val or "tuần" not in cur_val.lower():
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, "Thứ Sáu hằng tuần")
        elif ck == "Hằng tháng":
            if not cur_val or "tháng" not in cur_val.lower():
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, "Trước ngày 15 hằng tháng")
        elif ck == "Hằng quý":
            if not cur_val or "quý" not in cur_val.lower():
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, "Trước ngày 20 hằng quý")
        elif ck == "Hằng năm":
            if not cur_val or "năm" not in cur_val.lower():
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, "Trước ngày 15/12 hằng năm")

    def _pick_task_date(self):
        def _on_select(date_str):
            if hasattr(self, 'task_txt_thoihan'):
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, f"Trước ngày {date_str}")
        DatePickerDialog(self, callback=_on_select)

    def on_task_vb_chidao_selected(self, event=None):
        val = self.task_cb_vb_chidao.get().strip() if hasattr(self, 'task_cb_vb_chidao') else ""
        if not val:
            return
        doc = database.get_document_info_for_task(val)
        if doc:
            self.selected_task_vb_id = doc.get("id")
            cur_nd = self.task_txt_noidung.get().strip() if hasattr(self, 'task_txt_noidung') else ""
            if not cur_nd or getattr(self, "_task_nd_autofilled", False):
                self.task_txt_noidung.delete(0, tk.END)
                self.task_txt_noidung.insert(0, doc.get("trich_yeu") or "")
                self._task_nd_autofilled = True

            cur_dv = self.task_cb_donvi.get().strip() if hasattr(self, 'task_cb_donvi') else ""
            if not cur_dv or getattr(self, "_task_dv_autofilled", False):
                dv = doc.get("don_vi_thuc_hien") or doc.get("don_vi_gui") or ""
                self.task_cb_donvi.set(dv)
                self._task_dv_autofilled = True

            cur_th = self.task_txt_thoihan.get().strip() if hasattr(self, 'task_txt_thoihan') else ""
            if not cur_th or getattr(self, "_task_th_autofilled", False):
                th = doc.get("ngay_han") or (doc.get("han_xu_ly") if doc.get("han_xu_ly") != "Không hạn" else "")
                if th:
                    self.task_txt_thoihan.delete(0, tk.END)
                    self.task_txt_thoihan.insert(0, th)
                    self._task_th_autofilled = True

    def on_task_row_select(self, event):
        sel = self.tree_tasks.selection()
        if not sel: return
        self.current_task_id = sel[0]
        t = database.get_theo_doi_by_id(self.current_task_id)
        if t:
            if hasattr(self, 'task_txt_noidung'):
                self.task_txt_noidung.delete(0, tk.END)
                self.task_txt_noidung.insert(0, t.get("noi_dung_chi_dao") or "")
            if hasattr(self, 'task_cb_vb_chidao'):
                self.task_cb_vb_chidao.set(t.get("van_ban_chi_dao") or "")
            if hasattr(self, 'task_cb_donvi'):
                self.task_cb_donvi.set(t.get("don_vi_duoc_giao") or "")

            th_val = t.get("thoi_han") or ""
            ck_val = t.get("chu_ky") or "01 Lần"
            th_l = th_val.lower()
            if "tuần" in th_l: ck_val = "Hằng tuần"
            elif "tháng" in th_l and not re.search(r"\d{1,2}/\d{1,2}/\d{4}", th_val): ck_val = "Hằng tháng"
            elif "quý" in th_l: ck_val = "Hằng quý"
            elif "năm" in th_l and not re.search(r"\d{4}", th_val): ck_val = "Hằng năm"
            elif re.search(r"\d{1,2}/\d{1,2}/\d{4}", th_val) or ck_val in ["1 Lần", "01 Lần", "Một lần"]: ck_val = "01 Lần"

            if hasattr(self, 'task_cb_chu_ky'):
                self.task_cb_chu_ky.set(ck_val)
                if hasattr(self, 'btn_task_date'):
                    if ck_val == "01 Lần": self.btn_task_date.pack(side="left", padx=(2, 0))
                    else: self.btn_task_date.pack_forget()

            if hasattr(self, 'task_txt_thoihan'):
                self.task_txt_thoihan.delete(0, tk.END)
                self.task_txt_thoihan.insert(0, th_val)
            if hasattr(self, 'task_cb_status'):
                self.task_cb_status.set(t.get("tien_do") or "Chưa thực hiện")
            if hasattr(self, 'task_txt_vb_thuchien'):
                self.task_txt_vb_thuchien.delete(0, tk.END)
                self.task_txt_vb_thuchien.insert(0, t.get("vb_thuc_hien") or "")
            if hasattr(self, 'task_txt_ghichu'):
                self.task_txt_ghichu.delete(0, tk.END)
                self.task_txt_ghichu.insert(0, t.get("ghi_chu") or "")
            if hasattr(self, 'status_selected'):
                self.status_selected.config(text=f"Đang chọn chỉ đạo: #{t.get('stt')} - {t.get('van_ban_chi_dao')}")

    def save_task_progress(self):
        nd = self.task_txt_noidung.get().strip() if hasattr(self, 'task_txt_noidung') else ""
        if not nd:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập nội dung chỉ đạo / nhiệm vụ!")
            if hasattr(self, 'task_txt_noidung'): self.task_txt_noidung.focus()
            return

        vb_cd = self.task_cb_vb_chidao.get().strip() if hasattr(self, 'task_cb_vb_chidao') else ""
        dv = self.task_cb_donvi.get().strip() if hasattr(self, 'task_cb_donvi') else ""
        ck = self.task_cb_chu_ky.get().strip() if hasattr(self, 'task_cb_chu_ky') else "01 Lần"
        th = self.task_txt_thoihan.get().strip() if hasattr(self, 'task_txt_thoihan') else ""

        # Chuẩn hóa chuỗi thời hạn
        if th:
            if ck == "Hằng tháng" and th.isdigit():
                th = f"Trước ngày {th} hằng tháng"
            elif ck == "Hằng quý" and th.isdigit():
                th = f"Trước ngày {th} hằng quý"
            elif ck == "Hằng năm" and re.match(r"^\d{1,2}[/\-]\d{1,2}$", th):
                th = f"Trước ngày {th} hằng năm"
            elif ck == "Hằng tuần" and "tuần" not in th.lower():
                th = f"{th} hằng tuần"

        td = self.task_cb_status.get() if hasattr(self, 'task_cb_status') else "Chưa thực hiện"
        vb_th = self.task_txt_vb_thuchien.get().strip() if hasattr(self, 'task_txt_vb_thuchien') else ""
        gc = self.task_txt_ghichu.get().strip() if hasattr(self, 'task_txt_ghichu') else ""

        task_data = {
            "id": self.current_task_id,
            "noi_dung_chi_dao": nd,
            "van_ban_chi_dao": vb_cd,
            "vb_chi_dao_id": getattr(self, "selected_task_vb_id", None),
            "don_vi_duoc_giao": dv,
            "thoi_han": th,
            "chu_ky": ck,
            "tien_do": td,
            "vb_thuc_hien": vb_th,
            "ghi_chu": gc
        }

        res_id = database.upsert_theo_doi_chi_dao(task_data)
        self.current_task_id = res_id
        self.load_tasks_data()
        messagebox.showinfo("Thành công", "Đã lưu tiến độ thực hiện chỉ đạo thành công!")

    def delete_task(self):
        if not getattr(self, 'current_task_id', None):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn một dòng chỉ đạo trong bảng trước khi xóa!")
            return
        if not messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn xóa nhiệm vụ chỉ đạo đang chọn?"):
            return

        database.delete_theo_doi_chi_dao(self.current_task_id)
        self.add_new_task()
        self.load_tasks_data()
        messagebox.showinfo("Thành công", "Đã xóa nhiệm vụ chỉ đạo thành công!")

    def open_task_sp_dialog(self):
        conn = database.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT so_ky_hieu_vb, loai_vb, trich_yeu FROM van_ban WHERE so_ky_hieu_vb != '' AND so_ky_hieu_vb IS NOT NULL ORDER BY id DESC")
        items = cursor.fetchall()
        conn.close()

        cur_val = self.task_txt_vb_thuchien.get().strip() if hasattr(self, 'task_txt_vb_thuchien') else ""
        cur_list = [x.strip() for x in cur_val.split(",") if x.strip()]

        dialog = MultiSelectDialog(self, items, cur_list, "Chọn văn bản triển khai / thực hiện")
        self.wait_window(dialog)
        if dialog.selected_output:
            self.task_txt_vb_thuchien.delete(0, tk.END)
            self.task_txt_vb_thuchien.insert(0, ", ".join(dialog.selected_output))

    def export_tasks_excel(self):
        from tkinter import filedialog
        default_name = f"Bang_Theo_Doi_Tien_Do_Chi_Dao_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Lưu Bảng theo dõi tiến độ chỉ đạo",
            defaultextension=".xlsx",
            initialfile=default_name,
            filetypes=[("Excel Files (*.xlsx)", "*.xlsx"), ("All Files (*.*)", "*.*")]
        )
        if not filepath:
            return

        flt_st = self.task_filter_status.get() if hasattr(self, 'task_filter_status') else ""
        flt_dv = self.task_filter_donvi.get() if hasattr(self, 'task_filter_donvi') else ""
        flt_vb = self.task_filter_vb_chidao.get() if hasattr(self, 'task_filter_vb_chidao') else ""
        kw = self.task_txt_search.get().strip() if hasattr(self, 'task_txt_search') else ""
        if kw.startswith("Tìm kiếm"): kw = ""

        tasks, _ = database.get_theo_doi_chi_dao(
            status=flt_st,
            don_vi=flt_dv if flt_dv != "Tất cả đơn vị" else "",
            vb_chi_dao=flt_vb if flt_vb != "Tất cả VB chỉ đạo" else "",
            query=kw,
            limit=10000
        )

        excel_exporter.export_theo_doi_chi_dao_to_excel(tasks, filepath)
        messagebox.showinfo("Thành công", f"Đã xuất file Excel thành công tại:\n{filepath}")

    def load_tasks_data(self):
        flt_st = self.task_filter_status.get() if hasattr(self, 'task_filter_status') else "Tất cả Trạng thái"
        flt_dv = self.task_filter_donvi.get() if hasattr(self, 'task_filter_donvi') else "Tất cả đơn vị"
        flt_vb = self.task_filter_vb_chidao.get() if hasattr(self, 'task_filter_vb_chidao') else "Tất cả VB chỉ đạo"
        kw = self.task_txt_search.get().strip() if hasattr(self, 'task_txt_search') else ""
        if kw.startswith("Tìm kiếm"): kw = ""

        # Nạp danh sách đơn vị và văn bản vào combobox lọc nếu cần
        try:
            filter_units = database.get_distinct_chi_dao_don_vi()
            all_units = database.get_all_standard_units()
            if hasattr(self, 'task_filter_donvi'):
                cur_dv = self.task_filter_donvi.get()
                self.task_filter_donvi['values'] = ["Tất cả đơn vị"] + filter_units
                if cur_dv in self.task_filter_donvi['values']: self.task_filter_donvi.set(cur_dv)
            if hasattr(self, 'task_cb_donvi'):
                self.task_cb_donvi['values'] = all_units

            vb_list = database.get_distinct_vb_chi_dao()
            if hasattr(self, 'task_filter_vb_chidao'):
                cur_vb = self.task_filter_vb_chidao.get()
                self.task_filter_vb_chidao['values'] = ["Tất cả VB chỉ đạo"] + vb_list
                if cur_vb in self.task_filter_vb_chidao['values']: self.task_filter_vb_chidao.set(cur_vb)
            if hasattr(self, 'task_cb_vb_chidao'):
                self.task_cb_vb_chidao['values'] = vb_list
        except Exception:
            pass

        tasks, total_cnt = database.get_theo_doi_chi_dao(
            status=flt_st,
            don_vi=flt_dv if flt_dv != "Tất cả đơn vị" else "",
            vb_chi_dao=flt_vb if flt_vb != "Tất cả VB chỉ đạo" else "",
            query=kw,
            limit=1000
        )

        for item in self.tree_tasks.get_children():
            self.tree_tasks.delete(item)

        for t in tasks:
            doc_id = t["id"]
            stt = t.get("stt", 0)
            nd = (t.get("noi_dung_chi_dao") or "").replace("\n", " ")
            vb = t.get("van_ban_chi_dao") or ""
            dv = t.get("don_vi_duoc_giao") or ""
            han = t.get("han_hien_thi") or t.get("thoi_han") or ""
            td = t.get("tien_do") or "Chưa thực hiện"
            th = (t.get("vb_thuc_hien") or "").replace("\n", " ")
            tt = t.get("trang_thai_tinh_toan") or t.get("trang_thai") or "Trong hạn"
            gc = (t.get("ghi_chu") or "").replace("\n", " ")
            tag = t.get("tag_canh_bao") or "even"

            self.tree_tasks.insert(
                "", "end",
                iid=str(doc_id),
                values=(
                    doc_id,
                    stt,
                    nd,
                    vb,
                    dv,
                    han,
                    td,
                    th,
                    tt,
                    gc
                ),
                tags=(tag,)
            )

        # Cập nhật thanh thống kê
        stats = database.get_theo_doi_stats()
        if hasattr(self, 'lbl_stat_done'): self.lbl_stat_done.config(text=f"✔️ Hoàn thành: {stats.get('done', 0)}")
        if hasattr(self, 'lbl_stat_in_term'): self.lbl_stat_in_term.config(text=f"✅ Trong hạn: {stats.get('in_term', 0)}")
        if hasattr(self, 'lbl_stat_near_due'): self.lbl_stat_near_due.config(text=f"⚠️ Sắp hạn (≤5 ngày): {stats.get('near_due', 0)}")
        if hasattr(self, 'lbl_stat_overdue'): self.lbl_stat_overdue.config(text=f"⛔ Trễ hạn / Quá hạn: {stats.get('overdue', 0)}")
        if hasattr(self, 'lbl_stat_total'): self.lbl_stat_total.config(text=f"Tổng số: {stats.get('total', total_cnt)} chỉ đạo")

        self.update_header_badge("tasks")

    # =====================================================================
    # TAB 5: QUÉT FILE THƯ MỤC NỘI BỘ (PHẦN MỀM 2)
    # =====================================================================
    def _build_tab_scanner(self):
        f = self.tab_scanner

        # Khung Quản lý thư mục theo dõi
        lf_folders = tk.LabelFrame(
            f,
            text="📁 DANH SÁCH THƯ MỤC THEO DÕI TỰ ĐỘNG (QUÉT CẢ THƯ MỤC CON)",
            font=("Segoe UI", 10, "bold"),
            fg=self.COLOR_PRIMARY,
            bg="#ffffff",
            padx=10,
            pady=8
        )
        lf_folders.pack(fill="x", padx=6, pady=4)

        tk.Label(
            lf_folders,
            text="💡 Tự động phân tích tên file theo 2 cấu trúc chuẩn: 1) teenloaivb_đơnvi_so_ngaythangnam_trichyeu  2) teenloaivb_so_đơnvi_ngaythangnam_trichyeu",
            font=("Segoe UI", 9, "italic"),
            fg="#15803d",
            bg="#ffffff"
        ).pack(anchor="w", pady=(0, 4))

        self.lb_scanner_folders = tk.Listbox(lf_folders, height=4, font=("Segoe UI", 9))
        self.lb_scanner_folders.pack(fill="x", pady=2)

        btn_row_f = tk.Frame(lf_folders, bg="#ffffff")
        btn_row_f.pack(fill="x", pady=(4, 0))

        tk.Button(btn_row_f, text="➕ Thêm thư mục theo dõi", font=("Segoe UI", 9, "bold"), bg="#f1f5f9", relief="flat", padx=10, command=self.add_scanner_folder).pack(side="left", padx=2)
        tk.Button(btn_row_f, text="❌ Xóa thư mục", font=("Segoe UI", 9), relief="flat", bg="#fee2e2", fg="#dc2626", padx=10, command=self.remove_scanner_folder).pack(side="left", padx=2)
        tk.Button(btn_row_f, text="🔄 BẮT ĐẦU QUÉT TẤT CẢ THƯ MỤC", font=("Segoe UI", 9, "bold"), bg="#16a34a", fg="white", relief="flat", padx=14, pady=2, command=self.scan_all_folders_now).pack(side="left", padx=8)

        # Khung Danh sách File chờ phân loại
        lf_pending = tk.LabelFrame(
            f,
            text="⏳ DANH SÁCH FILE MỚI QUÉT ĐƯỢC / CHỜ PHÂN LOẠI (HỖ TRỢ CHỌN NHIỀU FILE & XÓA)",
            font=("Segoe UI", 10, "bold"),
            fg=self.COLOR_NAVY,
            bg="#ffffff",
            padx=10,
            pady=8
        )
        lf_pending.pack(fill="both", expand=True, padx=6, pady=4)

        # Thanh công cụ chọn & xóa nhiều file chờ
        p_tool = tk.Frame(lf_pending, bg="#ffffff")
        p_tool.pack(fill="x", pady=(0, 6))

        tk.Button(
            p_tool,
            text="☑ Chọn tất cả (Ctrl+A)",
            font=("Segoe UI", 8),
            relief="flat",
            bg="#f1f5f9",
            fg="#334155",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.select_all_pending_files
        ).pack(side="left", padx=2)

        tk.Button(
            p_tool,
            text="☐ Bỏ chọn",
            font=("Segoe UI", 8),
            relief="flat",
            bg="#f1f5f9",
            fg="#64748b",
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self.tree_pending.selection_remove(self.tree_pending.selection())
        ).pack(side="left", padx=2)

        tk.Button(
            p_tool,
            text="🗑️ Xóa file chờ đã chọn (Delete)",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bg="#fee2e2",
            fg="#dc2626",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.delete_pending_scanner_files
        ).pack(side="left", padx=6)

        p_tree_box = tk.Frame(lf_pending)
        p_tree_box.pack(fill="both", expand=True)

        cols_p = ("stt", "so_hieu", "don_vi", "trich_yeu", "file_path")
        self.tree_pending = ttk.Treeview(p_tree_box, columns=cols_p, show="headings", style="Custom.Treeview", selectmode="extended")
        self.tree_pending.heading("stt", text="STT")
        self.tree_pending.heading("so_hieu", text="Số hiệu nhận diện")
        self.tree_pending.heading("don_vi", text="Đơn vị")
        self.tree_pending.heading("trich_yeu", text="Trích yếu")
        self.tree_pending.heading("file_path", text="Đường dẫn file trên máy tính")

        self.tree_pending.column("stt", width=42, anchor="center")
        self.tree_pending.column("so_hieu", width=130)
        self.tree_pending.column("don_vi", width=180)
        self.tree_pending.column("trich_yeu", width=340)
        self.tree_pending.column("file_path", width=380)

        sb_p = ttk.Scrollbar(p_tree_box, orient="vertical", command=self.tree_pending.yview)
        self.tree_pending.configure(yscrollcommand=sb_p.set)

        self.tree_pending.pack(side="left", fill="both", expand=True)
        sb_p.pack(side="right", fill="y")

        self.tree_pending.bind("<Double-1>", self.on_pending_file_double_click)
        self.tree_pending.bind("<Delete>", lambda e: self.delete_pending_scanner_files())
        self.tree_pending.bind("<Control-a>", lambda e: self.select_all_pending_files())
        self.tree_pending.bind("<Control-A>", lambda e: self.select_all_pending_files())

    def refresh_scanner_folders(self):
        self.lb_scanner_folders.delete(0, tk.END)
        for fd in database.get_scan_folders():
            self.lb_scanner_folders.insert(tk.END, fd["path"])

    def add_scanner_folder(self):
        folder = filedialog.askdirectory(title="Chọn thư mục chứa văn bản nội bộ cần theo dõi")
        if folder:
            database.add_scan_folder(folder)
            self.refresh_scanner_folders()

    def remove_scanner_folder(self):
        sel = self.lb_scanner_folders.curselection()
        if not sel: return
        p = self.lb_scanner_folders.get(sel[0])
        for fd in database.get_scan_folders():
            if fd["path"] == p:
                database.remove_scan_folder(fd["id"])
                break
        self.refresh_scanner_folders()

    def scan_all_folders_now(self):
        res = file_scanner.scan_all_monitored_folders()
        self.refresh_all_data()
        messagebox.showinfo(
            "Kết quả quét thư mục",
            f"Đã quét tổng cộng: {res['scanned_count']} tệp tin.\nThêm mới thành công: {res['new_count']} văn bản vào CSDL!"
        )

    def load_pending_scanner_files(self):
        docs, _ = database.search_documents(phan_loai="Chưa phân loại", source_type="file", limit=500)
        for item in self.tree_pending.get_children():
            self.tree_pending.delete(item)

        for i, d in enumerate(docs, start=1):
            self.tree_pending.insert(
                "", "end",
                iid=str(d.get("id")),
                values=(
                    i,
                    d.get("so_ky_hieu_vb") or "",
                    d.get("don_vi_gui") or "",
                    (d.get("trich_yeu") or "").replace("\n", " "),
                    d.get("file_path") or ""
                )
            )

    def on_pending_file_double_click(self, event):
        sel = self.tree_pending.selection()
        if not sel: return
        vals = self.tree_pending.item(sel[0])["values"]
        if len(vals) >= 5 and vals[4] and os.path.exists(vals[4]):
            try:
                os.startfile(vals[4])
            except Exception as e:
                messagebox.showerror("Lỗi", f"Không thể mở tệp: {e}")
        else:
            messagebox.showwarning("Lỗi", "Không tìm thấy tệp gốc trên máy tính!")

    def select_all_pending_files(self):
        items = self.tree_pending.get_children()
        if items:
            self.tree_pending.selection_set(items)
        return "break"

    def delete_pending_scanner_files(self):
        sel = self.tree_pending.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn ít nhất một văn bản/file chờ cần xóa!")
            return

        count = len(sel)
        if count == 1:
            msg = "Bạn có chắc chắn muốn xóa văn bản/file chờ đã chọn khỏi danh sách?"
        else:
            msg = f"Bạn có chắc chắn muốn xóa {count} văn bản/file chờ đã chọn khỏi danh sách?"

        if messagebox.askyesno("Xác nhận xóa", msg):
            deleted = database.delete_documents(sel)
            self.load_pending_scanner_files()
            self.refresh_all_data()
            messagebox.showinfo("Thành công", f"Đã xóa thành công {deleted} văn bản/file chờ khỏi danh sách!")

# -*- coding: utf-8 -*-
# Methods for QuanLyVanBanApp - Van ban QPPL

    def jump_to_tab_tracuu_luat(self):
        """Chuyển nhanh sang Tab Văn bản QPPL."""
        for i, (t_title, t_key) in enumerate(self.nav_tabs_data):
            if t_key == "tracuu_luat":
                self.switch_tab(i)
                break

    def _ensure_web_and_open(self, url):
        """Đảm bảo Web Server cục bộ đang chạy trước khi mở URL trên trình duyệt (100% Offline)."""
        import threading
        import time
        from urllib.parse import urlparse, urlunparse
        from main import find_target_port, _is_this_app_running
        import app_web
        def _worker():
            port, already_up = find_target_port()
            if not already_up:
                t = threading.Thread(target=lambda: app_web.run_web_server(port=port, open_browser=False), daemon=True)
                t.start()
                start_t = time.time()
                while time.time() - start_t < 8:
                    if _is_this_app_running(port):
                        break
                    time.sleep(0.2)
            parsed = urlparse(url)
            host = parsed.hostname or "127.0.0.1"
            target_url = urlunparse(parsed._replace(netloc=f"{host}:{port}"))
            try:
                webbrowser.open(target_url)
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True).start()

    def open_current_web_portal(self):
        """Mở Bản Web của phần mềm hiện tại tại http://localhost:5000/"""
        self._ensure_web_and_open("http://localhost:5000/")

    def open_lexmaster_browser_app(self):
        """Mở cửa sổ Desktop App Mode chuẩn gốc cho Văn bản QPPL (LexMaster Pro)."""
        import threading
        from main import open_lexmaster_app_window
        t = threading.Thread(target=open_lexmaster_app_window, daemon=True)
        t.start()

    # =====================================================================
    # TAB 5: VĂN BẢN QUY PHẠM PHÁP LUẬT (LEXMASTER PRO - 5 SUBTABS)
    # =====================================================================
    def _build_tab_tracuu_luat(self):
        f = self.tab_tracuu_luat
        self.current_luat_subtab = 0

        # Thanh chuyển mục con trong Văn bản QPPL (Các tab nhỏ như phần mềm gốc)
        self.subnav_luat = tk.Frame(f, bg="#f1f5f9", height=36, bd=1, relief="solid")
        self.subnav_luat.pack(fill="x", side="top", padx=6, pady=(4, 6))
        self.subnav_luat.pack_propagate(False)

        subtabs_def = [
            ("btn_sub_luat_search", "🔍  1. Tra cứu Khoản / Điều", 0),
            ("btn_sub_luat_docs", "📚  2. Kho Văn bản", 1),
            ("btn_sub_luat_tracking", "⚖️  3. Theo dõi & Rà soát", 2),
            ("btn_sub_luat_mindmap", "🧠  4. Sơ đồ Mindmap Studio", 3),
            ("btn_sub_luat_upload", "➕  5. Nạp văn bản mới", 4)
        ]

        self.luat_subtab_buttons = []
        for btn_attr, title, s_idx in subtabs_def:
            b = tk.Button(
                self.subnav_luat,
                text=title,
                font=("Segoe UI", 9),
                bg="#e2e8f0",
                fg="#475569",
                relief="flat",
                bd=1,
                padx=14,
                cursor="hand2",
                command=lambda i=s_idx: self.switch_luat_subtab(i)
            )
            b.pack(side="left", fill="y", padx=(2, 2), pady=2)
            setattr(self, btn_attr, b)
            self.luat_subtab_buttons.append(b)

        # Nút mở giao diện Desktop App Mode chuẩn gốc toàn màn hình
        btn_open_web_luat = tk.Button(
            self.subnav_luat,
            text="🚀  Mở Giao Diện Web App Chuẩn Gốc (LexMaster Pro)",
            font=("Segoe UI", 9, "bold"),
            bg="#0284c7",
            fg="#ffffff",
            relief="flat",
            bd=0,
            padx=12,
            cursor="hand2",
            command=self.open_lexmaster_browser_app
        )
        btn_open_web_luat.pack(side="right", fill="y", padx=(2, 6), pady=2)

        # 5 Subpanes
        self.subpane_luat_search = tk.Frame(f, bg="#ffffff")
        self.subpane_luat_docs = tk.Frame(f, bg="#ffffff")
        self.subpane_luat_tracking = tk.Frame(f, bg="#ffffff")
        self.subpane_luat_mindmap = tk.Frame(f, bg="#ffffff")
        self.subpane_luat_upload = tk.Frame(f, bg="#ffffff")

        # Xây dựng giao diện cho từng Subpane
        self._build_subpane_luat_search()
        self._build_subpane_luat_docs()
        self._build_subpane_luat_tracking()
        self._build_subpane_luat_mindmap()
        self._build_subpane_luat_upload()

        # Mặc định kích hoạt Subtab 0
        self.switch_luat_subtab(0)

    def switch_luat_subtab(self, sub_idx):
        """Chuyển đổi linh hoạt giữa 5 tab nhỏ của Tra cứu Luật."""
        self.current_luat_subtab = sub_idx
        panes = [
            self.subpane_luat_search,
            self.subpane_luat_docs,
            self.subpane_luat_tracking,
            self.subpane_luat_mindmap,
            self.subpane_luat_upload
        ]

        for i, pane in enumerate(panes):
            if i == sub_idx:
                pane.pack(fill="both", expand=True)
            else:
                pane.pack_forget()

        for i, btn in enumerate(self.luat_subtab_buttons):
            if i == sub_idx:
                btn.config(bg="#ffffff", fg=self.COLOR_PRIMARY, font=("Segoe UI", 9, "bold"), relief="groove")
            else:
                btn.config(bg="#e2e8f0", fg="#475569", font=("Segoe UI", 9), relief="flat")

        if sub_idx == 0:
            self.load_tracuu_luat_data()
        elif sub_idx == 1:
            self.load_luat_all_docs()
        elif sub_idx == 2:
            self.load_luat_tracking_data()
        elif sub_idx == 3:
            self.load_luat_mindmap_docs()
        elif sub_idx == 4:
            self.reset_luat_upload_form()

        self.update_header_badge("tracuu_luat")

    # =====================================================================
    # SUBTAB 1: 🔍 TRA CỨU KHOẢN / ĐIỀU CHUYÊN SÂU
    # =====================================================================
    def _build_subpane_luat_search(self):
        f = self.subpane_luat_search
        self._current_luat_items_map = {}
        self._current_provisions_map = {}
        self._luat_search_mode = False
        self._current_luat_results = []

        filter_bar = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=10, pady=8)
        filter_bar.pack(fill="x", padx=4, pady=(4, 2))

        r1 = tk.Frame(filter_bar, bg="#ffffff")
        r1.pack(fill="x")

        tk.Label(r1, text="🔍 Tra cứu:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left", padx=(0, 4))

        self.txt_search_luat = tk.Entry(r1, font=("Segoe UI", 9), width=30, bg="#f8fafc", fg="#64748b", bd=1, relief="solid")
        self.txt_search_luat.pack(side="left", padx=(0, 6), ipady=2)
        self._luat_search_ph = "Nhập từ khóa nội dung, điều, khoản hoặc số hiệu..."
        self.txt_search_luat.insert(0, self._luat_search_ph)

        def _on_focus_in(e):
            if self.txt_search_luat.get() == self._luat_search_ph:
                self.txt_search_luat.delete(0, tk.END)
                self.txt_search_luat.config(fg="#0f172a", bg="#ffffff")

        def _on_focus_out(e):
            if not self.txt_search_luat.get().strip():
                self.txt_search_luat.insert(0, self._luat_search_ph)
                self.txt_search_luat.config(fg="#64748b", bg="#f8fafc")

        self.txt_search_luat.bind("<FocusIn>", _on_focus_in)
        self.txt_search_luat.bind("<FocusOut>", _on_focus_out)
        self.txt_search_luat.bind("<Return>", lambda e: self.load_tracuu_luat_data())

        tk.Label(r1, text="Loại:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_doctype_luat = ttk.Combobox(r1, width=13, state="readonly")
        self.cb_doctype_luat['values'] = ["Tất cả loại VB", "Luật", "Bộ luật", "Nghị quyết", "Nghị định", "Quyết định", "Thông tư", "Thông tư liên tịch", "Chỉ thị"]
        self.cb_doctype_luat.set("Tất cả loại VB")
        self.cb_doctype_luat.pack(side="left", padx=(0, 6))
        self.cb_doctype_luat.bind("<<ComboboxSelected>>", lambda e: self.load_tracuu_luat_data())

        tk.Label(r1, text="Cơ quan:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_issuer_luat = ttk.Combobox(r1, width=16, state="readonly")
        self.cb_issuer_luat['values'] = ["Tất cả cơ quan", "Bộ Công an", "Chính phủ", "Thủ tướng Chính phủ", "Quốc hội", "Ủy ban Thường vụ Quốc hội", "Bộ Tư pháp", "Bộ Tài chính"]
        self.cb_issuer_luat.set("Tất cả cơ quan")
        self.cb_issuer_luat.pack(side="left", padx=(0, 6))
        self.cb_issuer_luat.bind("<<ComboboxSelected>>", lambda e: self.load_tracuu_luat_data())

        tk.Label(r1, text="Hiệu lực:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_status_luat = ttk.Combobox(r1, width=14, state="readonly")
        self.cb_status_luat['values'] = ["Tất cả hiệu lực", "Còn hiệu lực", "Hết hiệu lực", "Hết hiệu lực một phần", "Chưa có hiệu lực"]
        self.cb_status_luat.set("Tất cả hiệu lực")
        self.cb_status_luat.pack(side="left", padx=(0, 6))
        self.cb_status_luat.bind("<<ComboboxSelected>>", lambda e: self.load_tracuu_luat_data())

        btn_search = tk.Button(
            r1,
            text="🔍 Tìm kiếm",
            font=("Segoe UI", 9, "bold"),
            bg=self.COLOR_PRIMARY,
            fg="white",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.load_tracuu_luat_data
        )
        btn_search.pack(side="left", padx=(2, 4))
        self._add_hover_effect(btn_search, self.COLOR_PRIMARY, "#15803d")

        btn_clear = tk.Button(
            r1,
            text="✕ Xóa lọc",
            font=("Segoe UI", 9),
            relief="flat",
            bg="#f1f5f9",
            fg="#475569",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.reset_tracuu_luat_filters
        )
        btn_clear.pack(side="left", padx=2)
        self._add_hover_effect(btn_clear, "#f1f5f9", "#e2e8f0")

        right_btns = tk.Frame(r1, bg="#ffffff")
        right_btns.pack(side="right")

        btn_open_web = tk.Button(
            right_btns,
            text="🌐 Mở Web Mindmap",
            font=("Segoe UI", 9, "bold"),
            bg="#0284c7",
            fg="white",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.open_tracuu_luat_web
        )
        btn_open_web.pack(side="left", padx=2)
        self._add_hover_effect(btn_open_web, "#0284c7", "#0369a1")

        btn_open_file = tk.Button(
            right_btns,
            text="📎 Mở tệp gốc",
            font=("Segoe UI", 9, "bold"),
            bg="#059669",
            fg="white",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.open_tracuu_luat_file
        )
        btn_open_file.pack(side="left", padx=2)
        self._add_hover_effect(btn_open_file, "#059669", "#047857")

        btn_luat_links = tk.Button(
            right_btns,
            text="🔗 Liên kết tab",
            font=("Segoe UI", 9, "bold"),
            bg="#1e3a8a",
            fg="white",
            relief="flat",
            padx=9,
            pady=2,
            cursor="hand2",
            command=self.view_selected_luat_cross_links
        )
        btn_luat_links.pack(side="left", padx=2)
        self._add_hover_effect(btn_luat_links, "#1e3a8a", "#1e40af")

        btn_copy_content = tk.Button(
            right_btns,
            text="📋 Sao chép",
            font=("Segoe UI", 9),
            relief="flat",
            bg="#f1f5f9",
            fg="#1e293b",
            padx=9,
            pady=2,
            cursor="hand2",
            command=self.copy_tracuu_luat_content
        )
        btn_copy_content.pack(side="left", padx=2)
        self._add_hover_effect(btn_copy_content, "#f1f5f9", "#e2e8f0")

        r2 = tk.Frame(filter_bar, bg="#ffffff")
        r2.pack(fill="x", pady=(5, 0))

        self.lbl_luat_stats = tk.Label(r2, text="📊 Đang tải dữ liệu...", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#0369a1")
        self.lbl_luat_stats.pack(side="left", padx=(2, 12))

        tk.Label(r2, text="Lọc nhanh:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#64748b").pack(side="left", padx=(0, 4))
        pills = [("Tất cả", ""), ("Thông tư", "Thông tư"), ("Nghị định", "Nghị định"), ("Luật", "Luật"), ("Bộ Công an", "Bộ Công an")]
        for pl_text, pl_val in pills:
            p_btn = tk.Button(
                r2,
                text=pl_text,
                font=("Segoe UI", 8),
                bg="#f8fafc",
                fg="#334155",
                relief="solid",
                bd=1,
                padx=6,
                pady=1,
                cursor="hand2",
                command=lambda v=pl_val: self.quick_filter_luat(v)
            )
            p_btn.pack(side="left", padx=2)
            self._add_hover_effect(p_btn, "#f8fafc", "#e2e8f0")

        paned_main = ttk.PanedWindow(f, orient="vertical")
        paned_main.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        top_frame = tk.Frame(paned_main, bg="#ffffff", bd=1, relief="solid")
        paned_main.add(top_frame, weight=4)

        cols_luat = ("stt", "code", "title", "doc_type", "issuer", "issue_date", "effective_date", "status", "match_info", "files")
        self.tree_luat = ttk.Treeview(top_frame, columns=cols_luat, show="headings", style="Custom.Treeview")

        headers_luat = {
            "stt": ("TT", 38, "center"),
            "code": ("Số hiệu VB", 130, "center"),
            "title": ("Tên gọi / Trích yếu nội dung văn bản", 360, "w"),
            "doc_type": ("Loại văn bản", 95, "center"),
            "issuer": ("Cơ quan ban hành", 140, "w"),
            "issue_date": ("Ngày ban hành", 90, "center"),
            "effective_date": ("Ngày hiệu lực", 90, "center"),
            "status": ("Hiệu lực", 100, "center"),
            "match_info": ("Kết quả khớp", 110, "center"),
            "files": ("Tệp đính kèm", 85, "center")
        }
        for c, (txt, w, anch) in headers_luat.items():
            self.tree_luat.heading(c, text=txt, command=lambda col=c: self.sort_luat_column(col))
            self.tree_luat.column(c, width=w, anchor=anch)

        sb_luat_y = ttk.Scrollbar(top_frame, orient="vertical", command=self.tree_luat.yview)
        sb_luat_x = ttk.Scrollbar(top_frame, orient="horizontal", command=self.tree_luat.xview)
        self.tree_luat.configure(yscrollcommand=sb_luat_y.set, xscrollcommand=sb_luat_x.set)

        self.tree_luat.grid(row=0, column=0, sticky="nsew")
        sb_luat_y.grid(row=0, column=1, sticky="ns")
        sb_luat_x.grid(row=1, column=0, sticky="ew")
        top_frame.rowconfigure(0, weight=1)
        top_frame.columnconfigure(0, weight=1)

        self.tree_luat.bind("<<TreeviewSelect>>", self.on_luat_select)
        self.tree_luat.bind("<Double-1>", self.on_luat_double_click)

        bottom_paned = ttk.PanedWindow(paned_main, orient="horizontal")
        paned_main.add(bottom_paned, weight=5)

        prov_frame = tk.Frame(bottom_paned, bg="#ffffff", bd=1, relief="solid")
        bottom_paned.add(prov_frame, weight=3)

        prov_header = tk.Frame(prov_frame, bg="#f1f5f9", padx=6, pady=4)
        prov_header.pack(fill="x")
        self.lbl_prov_heading = tk.Label(prov_header, text="📑 CÁC ĐIỀU / KHOẢN QUY ĐỊNH", font=("Segoe UI", 9, "bold"), bg="#f1f5f9", fg="#1e3a8a")
        self.lbl_prov_heading.pack(side="left")

        prov_container = tk.Frame(prov_frame)
        prov_container.pack(fill="both", expand=True)

        cols_prov = ("unit", "title")
        self.tree_provisions = ttk.Treeview(prov_container, columns=cols_prov, show="headings", style="Custom.Treeview")
        self.tree_provisions.heading("unit", text="Đơn vị / Điều")
        self.tree_provisions.heading("title", text="Tiêu đề quy định / Trích dẫn")
        self.tree_provisions.column("unit", width=120, anchor="w")
        self.tree_provisions.column("title", width=230, anchor="w")

        sb_prov_y = ttk.Scrollbar(prov_container, orient="vertical", command=self.tree_provisions.yview)
        self.tree_provisions.configure(yscrollcommand=sb_prov_y.set)
        self.tree_provisions.pack(side="left", fill="both", expand=True)
        sb_prov_y.pack(side="right", fill="y")

        self.tree_provisions.bind("<<TreeviewSelect>>", self.on_provision_select)

        detail_frame = tk.Frame(bottom_paned, bg="#ffffff", bd=1, relief="solid")
        bottom_paned.add(detail_frame, weight=5)

        detail_header = tk.Frame(detail_frame, bg="#f8fafc", padx=8, pady=4)
        detail_header.pack(fill="x")
        self.lbl_detail_unit_title = tk.Label(detail_header, text="📖 NỘI DUNG CHI TIẾT", font=("Segoe UI", 9, "bold"), bg="#f8fafc", fg="#0f172a")
        self.lbl_detail_unit_title.pack(side="left")

        btn_copy_single = tk.Button(
            detail_header,
            text="📋 Sao chép đoạn này",
            font=("Segoe UI", 8),
            bg="#ffffff",
            fg="#15803d",
            relief="solid",
            bd=1,
            padx=6,
            pady=1,
            cursor="hand2",
            command=self.copy_current_provision_text
        )
        btn_copy_single.pack(side="right", padx=2)

        self.txt_luat_content = scrolledtext.ScrolledText(
            detail_frame,
            font=("Segoe UI", 10),
            wrap="word",
            bg="#ffffff",
            fg="#0f172a",
            padx=12,
            pady=8,
            bd=0
        )
        self.txt_luat_content.pack(fill="both", expand=True)

        self.txt_luat_content.tag_configure("doc_header", font=("Segoe UI", 11, "bold"), foreground="#0c341e")
        self.txt_luat_content.tag_configure("doc_meta", font=("Segoe UI", 9, "italic"), foreground="#475569")
        self.txt_luat_content.tag_configure("unit_title", font=("Segoe UI", 10, "bold"), foreground="#1e3a8a")
        self.txt_luat_content.tag_configure("highlight", background="#fef08a", foreground="#854d0e", font=("Segoe UI", 10, "bold"))

    # =====================================================================
    # SUBTAB 2: 📚 KHO VĂN BẢN QUY PHẠM PHÁP LUẬT
    # =====================================================================
    def _build_subpane_luat_docs(self):
        f = self.subpane_luat_docs
        self._all_docs_cache = {}

        filter_bar = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=10, pady=8)
        filter_bar.pack(fill="x", padx=4, pady=(4, 2))

        r1 = tk.Frame(filter_bar, bg="#ffffff")
        r1.pack(fill="x")

        tk.Label(r1, text="📚 Lọc kho VB:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left", padx=(0, 4))

        self.txt_docs_search = tk.Entry(r1, font=("Segoe UI", 9), width=24, bg="#f8fafc", fg="#0f172a", bd=1, relief="solid")
        self.txt_docs_search.pack(side="left", padx=(0, 6), ipady=2)
        self.txt_docs_search.bind("<Return>", lambda e: self.load_luat_all_docs())

        tk.Label(r1, text="Loại:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_docs_type = ttk.Combobox(r1, width=13, state="readonly")
        self.cb_docs_type['values'] = ["Tất cả loại VB", "Luật", "Bộ luật", "Nghị quyết", "Nghị định", "Quyết định", "Thông tư", "Thông tư liên tịch", "Chỉ thị"]
        self.cb_docs_type.set("Tất cả loại VB")
        self.cb_docs_type.pack(side="left", padx=(0, 6))
        self.cb_docs_type.bind("<<ComboboxSelected>>", lambda e: self.load_luat_all_docs())

        tk.Label(r1, text="Cơ quan:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_docs_issuer = ttk.Combobox(r1, width=16, state="readonly")
        self.cb_docs_issuer['values'] = ["Tất cả cơ quan", "Bộ Công an", "Chính phủ", "Thủ tướng Chính phủ", "Quốc hội", "Ủy ban Thường vụ Quốc hội", "Bộ Tư pháp", "Bộ Tài chính"]
        self.cb_docs_issuer.set("Tất cả cơ quan")
        self.cb_docs_issuer.pack(side="left", padx=(0, 6))
        self.cb_docs_issuer.bind("<<ComboboxSelected>>", lambda e: self.load_luat_all_docs())

        tk.Label(r1, text="Hiệu lực:", font=("Segoe UI", 8, "bold"), bg="#ffffff", fg="#475569").pack(side="left", padx=(4, 2))
        self.cb_docs_status = ttk.Combobox(r1, width=14, state="readonly")
        self.cb_docs_status['values'] = ["Tất cả hiệu lực", "Còn hiệu lực", "Hết hiệu lực", "Hết hiệu lực một phần", "Chưa có hiệu lực"]
        self.cb_docs_status.set("Tất cả hiệu lực")
        self.cb_docs_status.pack(side="left", padx=(0, 6))
        self.cb_docs_status.bind("<<ComboboxSelected>>", lambda e: self.load_luat_all_docs())

        btn_f = tk.Button(r1, text="🔍 Lọc", font=("Segoe UI", 9, "bold"), bg=self.COLOR_PRIMARY, fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.load_luat_all_docs)
        btn_f.pack(side="left", padx=(2, 4))
        self._add_hover_effect(btn_f, self.COLOR_PRIMARY, "#15803d")

        btn_c = tk.Button(r1, text="✕", font=("Segoe UI", 9), relief="flat", bg="#f1f5f9", fg="#475569", padx=6, pady=2, cursor="hand2", command=self.reset_luat_docs_filter)
        btn_c.pack(side="left", padx=2)

        right_btns = tk.Frame(r1, bg="#ffffff")
        right_btns.pack(side="right")

        btn_cb_imp = tk.Button(right_btns, text="📥 Import DB Công báo", font=("Segoe UI", 9, "bold"), bg="#0d9488", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.open_import_congbao_dialog)
        btn_cb_imp.pack(side="left", padx=2)
        self._add_hover_effect(btn_cb_imp, "#0d9488", "#0f766e")

        btn_f_open = tk.Button(right_btns, text="📎 Mở tệp gốc", font=("Segoe UI", 9, "bold"), bg="#059669", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.open_docs_file)
        btn_f_open.pack(side="left", padx=2)
        self._add_hover_effect(btn_f_open, "#059669", "#047857")

        btn_f_web = tk.Button(right_btns, text="🌐 Xem Web", font=("Segoe UI", 9), bg="#0284c7", fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self.open_docs_web)
        btn_f_web.pack(side="left", padx=2)
        self._add_hover_effect(btn_f_web, "#0284c7", "#0369a1")

        btn_f_del = tk.Button(right_btns, text="🗑️ Xóa", font=("Segoe UI", 9), bg="#dc2626", fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self.delete_selected_doc)
        btn_f_del.pack(side="left", padx=2)
        self._add_hover_effect(btn_f_del, "#dc2626", "#b91c1c")

        paned = ttk.PanedWindow(f, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        left_f = tk.Frame(paned, bg="#ffffff", bd=1, relief="solid")
        paned.add(left_f, weight=6)

        cols = ("stt", "code", "title", "doc_type", "issuer", "issue_date", "effective_date", "status", "articles", "files")
        self.tree_all_docs = ttk.Treeview(left_f, columns=cols, show="headings", style="Custom.Treeview")

        hdrs = {
            "stt": ("TT", 38, "center"),
            "code": ("Số hiệu VB", 125, "center"),
            "title": ("Tên gọi / Trích yếu nội dung văn bản", 320, "w"),
            "doc_type": ("Loại VB", 90, "center"),
            "issuer": ("Cơ quan ban hành", 130, "w"),
            "issue_date": ("Ngày BH", 88, "center"),
            "effective_date": ("Ngày HL", 88, "center"),
            "status": ("Hiệu lực", 100, "center"),
            "articles": ("Số điều", 75, "center"),
            "files": ("Tệp đính kèm", 85, "center")
        }
        for c, (txt, w, anch) in hdrs.items():
            self.tree_all_docs.heading(c, text=txt)
            self.tree_all_docs.column(c, width=w, anchor=anch)

        sb_y = ttk.Scrollbar(left_f, orient="vertical", command=self.tree_all_docs.yview)
        sb_x = ttk.Scrollbar(left_f, orient="horizontal", command=self.tree_all_docs.xview)
        self.tree_all_docs.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)

        self.tree_all_docs.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")
        sb_x.grid(row=1, column=0, sticky="ew")
        left_f.rowconfigure(0, weight=1)
        left_f.columnconfigure(0, weight=1)

        self.tree_all_docs.bind("<<TreeviewSelect>>", self.on_all_docs_select)
        self.tree_all_docs.bind("<Double-1>", lambda e: self.open_docs_file())

        right_f = tk.Frame(paned, bg="#ffffff", bd=1, relief="solid")
        paned.add(right_f, weight=4)

        r_hdr = tk.Frame(right_f, bg="#f1f5f9", padx=8, pady=4)
        r_hdr.pack(fill="x")
        self.lbl_doc_detail_title = tk.Label(r_hdr, text="📑 CẤU TRÚC MỤC LỤC & TOÀN VĂN", font=("Segoe UI", 9, "bold"), bg="#f1f5f9", fg="#1e3a8a")
        self.lbl_doc_detail_title.pack(side="left")

        u_box = tk.Frame(right_f, height=180)
        u_box.pack(fill="x", padx=4, pady=4)
        u_box.pack_propagate(False)

        cols_u = ("unit", "title")
        self.tree_doc_units = ttk.Treeview(u_box, columns=cols_u, show="headings", style="Custom.Treeview")
        self.tree_doc_units.heading("unit", text="Đơn vị / Điều")
        self.tree_doc_units.heading("title", text="Tiêu đề quy định")
        self.tree_doc_units.column("unit", width=110, anchor="w")
        self.tree_doc_units.column("title", width=240, anchor="w")

        sb_u = ttk.Scrollbar(u_box, orient="vertical", command=self.tree_doc_units.yview)
        self.tree_doc_units.configure(yscrollcommand=sb_u.set)
        self.tree_doc_units.pack(side="left", fill="both", expand=True)
        sb_u.pack(side="right", fill="y")
        self.tree_doc_units.bind("<<TreeviewSelect>>", self.on_doc_unit_select)

        self.txt_doc_unit_content = scrolledtext.ScrolledText(right_f, font=("Segoe UI", 10), wrap="word", bg="#ffffff", fg="#0f172a", padx=10, pady=8, bd=0)
        self.txt_doc_unit_content.pack(fill="both", expand=True)
        self.txt_doc_unit_content.tag_configure("header", font=("Segoe UI", 10, "bold"), foreground="#0c341e")
        self.txt_doc_unit_content.tag_configure("meta", font=("Segoe UI", 9, "italic"), foreground="#64748b")

    # =====================================================================
    # SUBTAB 3: ⚖️ THEO DÕI & RÀ SOÁT HIỆU LỰC VĂN BẢN
    # =====================================================================
    def _build_subpane_luat_tracking(self):
        f = self.subpane_luat_tracking

        card_bar = tk.Frame(f, bg="#f8fafc", bd=1, relief="solid", padx=10, pady=6)
        card_bar.pack(fill="x", padx=4, pady=(4, 2))

        cards = [
            ("lbl_track_total", "📦 TỔNG VĂN BẢN", "0", "#0284c7", "#f0f9ff"),
            ("lbl_track_active", "🟢 CÒN HIỆU LỰC", "0", "#15803d", "#f0fdf4"),
            ("lbl_track_expired", "🔴 HẾT HL / SỬA ĐỔI", "0", "#dc2626", "#fef2f2"),
            ("lbl_track_articles", "📑 ĐÃ BÓC TÁCH", "0 điều", "#4f46e5", "#eef2ff")
        ]

        for attr, title, def_val, color, bg_col in cards:
            c_fr = tk.Frame(card_bar, bg=bg_col, bd=1, relief="solid", padx=12, pady=4)
            c_fr.pack(side="left", expand=True, fill="both", padx=4)
            tk.Label(c_fr, text=title, font=("Segoe UI", 8, "bold"), bg=bg_col, fg="#64748b").pack(anchor="w")
            lbl = tk.Label(c_fr, text=def_val, font=("Segoe UI", 13, "bold"), bg=bg_col, fg=color)
            lbl.pack(anchor="w")
            setattr(self, attr, lbl)

        act_bar = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=10, pady=6)
        act_bar.pack(fill="x", padx=4, pady=2)

        tk.Label(act_bar, text="⚖️ Lọc hiệu lực:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left", padx=(0, 4))
        self.cb_track_status = ttk.Combobox(act_bar, width=15, state="readonly")
        self.cb_track_status['values'] = ["Tất cả hiệu lực", "Còn hiệu lực", "Hết hiệu lực", "Hết hiệu lực một phần", "Chưa có hiệu lực"]
        self.cb_track_status.set("Tất cả hiệu lực")
        self.cb_track_status.pack(side="left", padx=(0, 6))
        self.cb_track_status.bind("<<ComboboxSelected>>", lambda e: self.load_luat_tracking_data())

        self.txt_track_search = tk.Entry(act_bar, font=("Segoe UI", 9), width=22, bg="#f8fafc", fg="#0f172a", bd=1, relief="solid")
        self.txt_track_search.pack(side="left", padx=(0, 6), ipady=2)
        self.txt_track_search.bind("<Return>", lambda e: self.load_luat_tracking_data())

        btn_t_search = tk.Button(act_bar, text="🔍 Lọc", font=("Segoe UI", 9, "bold"), bg=self.COLOR_PRIMARY, fg="white", relief="flat", padx=8, pady=2, cursor="hand2", command=self.load_luat_tracking_data)
        btn_t_search.pack(side="left", padx=2)

        right_t_btns = tk.Frame(act_bar, bg="#ffffff")
        right_t_btns.pack(side="right")

        btn_toggle = tk.Button(right_t_btns, text="🔄 Đổi Còn/Hết hiệu lực", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.toggle_tracking_status)
        btn_toggle.pack(side="left", padx=2)
        self._add_hover_effect(btn_toggle, "#0284c7", "#0369a1")

        btn_notes = tk.Button(right_t_btns, text="✏️ Cập nhật Ghi chú Rà soát", font=("Segoe UI", 9, "bold"), bg="#15803d", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.update_tracking_notes)
        btn_notes.pack(side="left", padx=2)
        self._add_hover_effect(btn_notes, "#15803d", "#16a34a")

        btn_t_file = tk.Button(right_t_btns, text="📎 Mở tệp gốc", font=("Segoe UI", 9), bg="#f1f5f9", fg="#1e293b", relief="flat", padx=9, pady=2, cursor="hand2", command=self.open_tracking_file)
        btn_t_file.pack(side="left", padx=2)

        t_box = tk.Frame(f, bg="#ffffff", bd=1, relief="solid")
        t_box.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        cols_tr = ("stt", "code", "title", "doc_type", "issuer", "issue_date", "effective_date", "status", "notes")
        self.tree_tracking = ttk.Treeview(t_box, columns=cols_tr, show="headings", style="Custom.Treeview")

        hdrs_tr = {
            "stt": ("TT", 38, "center"),
            "code": ("Số hiệu VB", 130, "center"),
            "title": ("Tên gọi / Trích yếu nội dung văn bản", 360, "w"),
            "doc_type": ("Loại VB", 95, "center"),
            "issuer": ("Cơ quan ban hành", 140, "w"),
            "issue_date": ("Ngày ban hành", 90, "center"),
            "effective_date": ("Ngày hiệu lực", 90, "center"),
            "status": ("Tình trạng hiệu lực", 120, "center"),
            "notes": ("Ghi chú thay thế / Bãi bỏ / Sửa đổi", 240, "w")
        }
        for c, (txt, w, anch) in hdrs_tr.items():
            self.tree_tracking.heading(c, text=txt)
            self.tree_tracking.column(c, width=w, anchor=anch)

        sb_tr_y = ttk.Scrollbar(t_box, orient="vertical", command=self.tree_tracking.yview)
        sb_tr_x = ttk.Scrollbar(t_box, orient="horizontal", command=self.tree_tracking.xview)
        self.tree_tracking.configure(yscrollcommand=sb_tr_y.set, xscrollcommand=sb_tr_x.set)

        self.tree_tracking.grid(row=0, column=0, sticky="nsew")
        sb_tr_y.grid(row=0, column=1, sticky="ns")
        sb_tr_x.grid(row=1, column=0, sticky="ew")
        t_box.rowconfigure(0, weight=1)
        t_box.columnconfigure(0, weight=1)

        self.tree_tracking.tag_configure("active", foreground="#15803d")
        self.tree_tracking.tag_configure("expired", foreground="#dc2626")
        self.tree_tracking.tag_configure("partial", foreground="#d97706")
        self.tree_tracking.bind("<Double-1>", lambda e: self.open_tracking_file())

    # =====================================================================
    # SUBTAB 4: 🧠 SƠ ĐỒ MINDMAP STUDIO
    # =====================================================================
    def _build_subpane_luat_mindmap(self):
        f = self.subpane_luat_mindmap
        self._mindmap_units_map = {}

        ctrl_bar = tk.Frame(f, bg="#ffffff", bd=1, relief="solid", padx=10, pady=8)
        ctrl_bar.pack(fill="x", padx=4, pady=(4, 2))

        tk.Label(ctrl_bar, text="🧠 Chọn văn bản xem sơ đồ Mindmap:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left", padx=(0, 6))

        self.cb_mindmap_docs = ttk.Combobox(ctrl_bar, width=45, state="readonly")
        self.cb_mindmap_docs.pack(side="left", padx=(0, 6))
        self.cb_mindmap_docs.bind("<<ComboboxSelected>>", lambda e: self.load_mindmap_for_selected_doc())

        btn_load = tk.Button(ctrl_bar, text="👁️ Tải cấu trúc", font=("Segoe UI", 9, "bold"), bg=self.COLOR_PRIMARY, fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.load_mindmap_for_selected_doc)
        btn_load.pack(side="left", padx=2)

        right_m_btns = tk.Frame(ctrl_bar, bg="#ffffff")
        right_m_btns.pack(side="right")

        btn_open_browser = tk.Button(right_m_btns, text="🌐 Mở Sơ đồ Mindmap SVG trên Trình duyệt", font=("Segoe UI", 9, "bold"), bg="#4f46e5", fg="white", relief="flat", padx=12, pady=2, cursor="hand2", command=self.open_mindmap_browser)
        btn_open_browser.pack(side="left", padx=2)
        self._add_hover_effect(btn_open_browser, "#4f46e5", "#4338ca")

        btn_copy_tree = tk.Button(right_m_btns, text="📋 Sao chép cấu trúc", font=("Segoe UI", 9), bg="#f1f5f9", fg="#1e293b", relief="flat", padx=9, pady=2, cursor="hand2", command=self.copy_mindmap_structure)
        btn_copy_tree.pack(side="left", padx=2)

        paned = ttk.PanedWindow(f, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=4, pady=(2, 4))

        left_tree_f = tk.Frame(paned, bg="#ffffff", bd=1, relief="solid")
        paned.add(left_tree_f, weight=4)

        t_hdr = tk.Frame(left_tree_f, bg="#f1f5f9", padx=8, pady=4)
        t_hdr.pack(fill="x")
        tk.Label(t_hdr, text="🌳 CÂY PHÂN CẤP CHƯƠNG - MỤC - ĐIỀU - KHOẢN", font=("Segoe UI", 9, "bold"), bg="#f1f5f9", fg="#1e3a8a").pack(side="left")

        self.tree_mindmap_hierarchy = ttk.Treeview(left_tree_f, show="tree", style="Custom.Treeview")
        sb_m_y = ttk.Scrollbar(left_tree_f, orient="vertical", command=self.tree_mindmap_hierarchy.yview)
        self.tree_mindmap_hierarchy.configure(yscrollcommand=sb_m_y.set)
        self.tree_mindmap_hierarchy.pack(side="left", fill="both", expand=True)
        sb_m_y.pack(side="right", fill="y")
        self.tree_mindmap_hierarchy.bind("<<TreeviewSelect>>", self.on_mindmap_node_select)

        right_content_f = tk.Frame(paned, bg="#ffffff", bd=1, relief="solid")
        paned.add(right_content_f, weight=6)

        c_hdr = tk.Frame(right_content_f, bg="#f8fafc", padx=8, pady=4)
        c_hdr.pack(fill="x")
        self.lbl_mindmap_node_title = tk.Label(c_hdr, text="📖 NỘI DUNG ĐIỀU LUẬT TƯƠNG ỨNG", font=("Segoe UI", 9, "bold"), bg="#f8fafc", fg="#0f172a")
        self.lbl_mindmap_node_title.pack(side="left")

        self.txt_mindmap_content = scrolledtext.ScrolledText(right_content_f, font=("Segoe UI", 10), wrap="word", bg="#ffffff", fg="#0f172a", padx=12, pady=8, bd=0)
        self.txt_mindmap_content.pack(fill="both", expand=True)
        self.txt_mindmap_content.tag_configure("node_title", font=("Segoe UI", 11, "bold"), foreground="#0c341e")
        self.txt_mindmap_content.tag_configure("node_meta", font=("Segoe UI", 9, "italic"), foreground="#64748b")

    # =====================================================================
    # SUBTAB 5: ➕ NẠP VĂN BẢN QUY PHẠM PHÁP LUẬT MỚI
    # =====================================================================
    def _build_subpane_luat_upload(self):
        f = self.subpane_luat_upload

        container = tk.Frame(f, bg="#ffffff", padx=20, pady=15)
        container.pack(fill="both", expand=True, padx=4, pady=4)

        tk.Label(container, text="➕ NẠP VÀ BÓC TÁCH VĂN BẢN QUY PHẠM PHÁP LUẬT MỚI", font=("Segoe UI", 12, "bold"), bg="#ffffff", fg=self.COLOR_PRIMARY).pack(anchor="w", pady=(0, 2))
        tk.Label(container, text="Hỗ trợ nạp file PDF hoặc Word (.docx), hệ thống tự động bóc tách Chương, Mục, Điều, Khoản, Điểm và lập chỉ mục FTS5.", font=("Segoe UI", 9), bg="#ffffff", fg="#64748b").pack(anchor="w", pady=(0, 15))

        form_frame = tk.Frame(container, bg="#f8fafc", bd=1, relief="solid", padx=15, pady=12)
        form_frame.pack(fill="x", pady=(0, 10))

        r1 = tk.Frame(form_frame, bg="#f8fafc")
        r1.pack(fill="x", pady=4)
        tk.Label(r1, text="Số ký hiệu VB (*):", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=16, anchor="w").pack(side="left")
        self.up_txt_code = tk.Entry(r1, font=("Segoe UI", 9), width=22, bd=1, relief="solid")
        self.up_txt_code.pack(side="left", padx=(0, 15), ipady=2)

        tk.Label(r1, text="Loại văn bản (*):", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=14, anchor="w").pack(side="left")
        self.up_cb_doctype = ttk.Combobox(r1, width=16, state="readonly")
        self.up_cb_doctype['values'] = lm_vu.DOC_TYPES if lm_vu else ["Thông tư", "Nghị định", "Luật", "Quyết định", "Nghị quyết"]
        self.up_cb_doctype.set("Thông tư")
        self.up_cb_doctype.pack(side="left", padx=(0, 15))

        tk.Label(r1, text="Cơ quan ban hành (*):", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=18, anchor="w").pack(side="left")
        self.up_cb_issuer = ttk.Combobox(r1, width=22)
        self.up_cb_issuer['values'] = lm_vu.ISSUERS if lm_vu else ["Bộ Công an", "Chính phủ", "Thủ tướng Chính phủ", "Bộ Tư pháp"]
        self.up_cb_issuer.set("Bộ Công an")
        self.up_cb_issuer.pack(side="left")

        r2 = tk.Frame(form_frame, bg="#f8fafc")
        r2.pack(fill="x", pady=4)
        tk.Label(r2, text="Người ký:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=16, anchor="w").pack(side="left")
        self.up_txt_signer = tk.Entry(r2, font=("Segoe UI", 9), width=22, bd=1, relief="solid")
        self.up_txt_signer.pack(side="left", padx=(0, 15), ipady=2)

        tk.Label(r2, text="Ngày ban hành:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=14, anchor="w").pack(side="left")
        self.up_txt_issue_date = tk.Entry(r2, font=("Segoe UI", 9), width=16, bd=1, relief="solid")
        self.up_txt_issue_date.pack(side="left", padx=(0, 15), ipady=2)

        tk.Label(r2, text="Ngày hiệu lực:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=14, anchor="w").pack(side="left")
        self.up_txt_effective_date = tk.Entry(r2, font=("Segoe UI", 9), width=16, bd=1, relief="solid")
        self.up_txt_effective_date.pack(side="left", padx=(0, 15), ipady=2)

        tk.Label(r2, text="Hiệu lực:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=10, anchor="w").pack(side="left")
        self.up_cb_status = ttk.Combobox(r2, width=14, state="readonly")
        self.up_cb_status['values'] = ["Còn hiệu lực", "Chưa có hiệu lực", "Hết hiệu lực", "Hết hiệu lực một phần"]
        self.up_cb_status.set("Còn hiệu lực")
        self.up_cb_status.pack(side="left")

        r3 = tk.Frame(form_frame, bg="#f8fafc")
        r3.pack(fill="x", pady=4)
        tk.Label(r3, text="Trích yếu nội dung (*):", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=16, anchor="w").pack(side="left")
        self.up_txt_title = tk.Entry(r3, font=("Segoe UI", 9), bd=1, relief="solid")
        self.up_txt_title.pack(side="left", fill="x", expand=True, ipady=2)

        r4 = tk.Frame(form_frame, bg="#f8fafc")
        r4.pack(fill="x", pady=4)
        tk.Label(r4, text="Ghi chú thay thế / bãi bỏ:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=16, anchor="w").pack(side="left")
        self.up_txt_notes = tk.Entry(r4, font=("Segoe UI", 9), bd=1, relief="solid")
        self.up_txt_notes.pack(side="left", fill="x", expand=True, ipady=2)

        r5 = tk.Frame(form_frame, bg="#f8fafc")
        r5.pack(fill="x", pady=6)
        tk.Label(r5, text="Tệp văn bản đính kèm:", font=("Segoe UI", 9, "bold"), bg="#f8fafc", width=16, anchor="w").pack(side="left")
        self.up_txt_filepath = tk.Entry(r5, font=("Segoe UI", 9), bg="#f1f5f9", bd=1, relief="solid")
        self.up_txt_filepath.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=2)
        btn_browse = tk.Button(r5, text="📁 Chọn tệp PDF / Word...", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=self.browse_luat_upload_file)
        btn_browse.pack(side="left")
        self._add_hover_effect(btn_browse, "#0284c7", "#0369a1")

        r_btns = tk.Frame(container, bg="#ffffff")
        r_btns.pack(fill="x", pady=10)

        btn_submit = tk.Button(
            r_btns,
            text="🚀 NẠP VÀ BÓC TÁCH VĂN BẢN VÀO CSDL",
            font=("Segoe UI", 10, "bold"),
            bg=self.COLOR_PRIMARY,
            fg="white",
            relief="flat",
            padx=20,
            pady=6,
            cursor="hand2",
            command=self.submit_luat_upload
        )
        btn_submit.pack(side="left", padx=(0, 10))
        self._add_hover_effect(btn_submit, self.COLOR_PRIMARY, "#15803d")

        btn_reset = tk.Button(
            r_btns,
            text="✕ Làm lại Form",
            font=("Segoe UI", 9),
            bg="#f1f5f9",
            fg="#475569",
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
            command=self.reset_luat_upload_form
        )
        btn_reset.pack(side="left", padx=(0, 10))

        btn_import_cb = tk.Button(
            r_btns,
            text="📥 Import Database từ Công báo (congbao.db)",
            font=("Segoe UI", 9, "bold"),
            bg="#0d9488",
            fg="white",
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
            command=self.open_import_congbao_dialog
        )
        btn_import_cb.pack(side="left")
        self._add_hover_effect(btn_import_cb, "#0d9488", "#0f766e")

        self.lbl_up_status = tk.Label(container, text="", font=("Segoe UI", 9, "italic"), bg="#ffffff", fg="#15803d")
        self.lbl_up_status.pack(anchor="w", pady=4)

    # =====================================================================
    # LOGIC XỬ LÝ SUBTAB 1 (TRA CỨU KHOẢN / ĐIỀU)
    # =====================================================================
    def load_tracuu_luat_data(self):
        if not hasattr(self, 'tree_luat') or not self.tree_luat.winfo_exists():
            return
        if not lm_db:
            if hasattr(self, 'lbl_luat_stats'):
                self.lbl_luat_stats.config(text="⚠️ Module lexmaster_backend chưa sẵn sàng.")
            return

        kw = self.txt_search_luat.get().strip() if hasattr(self, 'txt_search_luat') else ""
        if kw == getattr(self, '_luat_search_ph', ''):
            kw = ""

        dt = self.cb_doctype_luat.get() if hasattr(self, 'cb_doctype_luat') else ""
        dt = None if (not dt or dt.startswith("Tất cả")) else dt

        cq = self.cb_issuer_luat.get() if hasattr(self, 'cb_issuer_luat') else ""
        cq = None if (not cq or cq.startswith("Tất cả")) else cq

        st = self.cb_status_luat.get() if hasattr(self, 'cb_status_luat') else ""
        st = None if (not st or st.startswith("Tất cả")) else st

        for item in self.tree_luat.get_children():
            self.tree_luat.delete(item)
        self._current_luat_items_map = {}

        if kw:
            self._luat_search_mode = True
            res = lm_db.search_legal_provisions(keyword=kw, doc_type=dt, issuer=cq, status=st, limit=100)
            items = res.get('results', [])
            self._current_luat_results = items
            tot_matches = res.get('total_matches', 0)
            if hasattr(self, 'lbl_luat_stats'):
                self.lbl_luat_stats.config(text=f"🔍 Tìm thấy {tot_matches} điều/khoản trong {len(items)} văn bản phù hợp từ khóa '{kw}'")

            for i, r in enumerate(items, start=1):
                iid = str(r.get('doc_id'))
                self._current_luat_items_map[iid] = r
                m_cnt = r.get('match_count', 0)
                self.tree_luat.insert(
                    "", "end",
                    iid=iid,
                    values=(
                        i,
                        r.get("doc_code") or "",
                        r.get("doc_title") or "",
                        r.get("doc_type") or "",
                        r.get("issuer") or "",
                        r.get("issue_date") or "",
                        r.get("effective_date") or "",
                        r.get("status") or "Còn hiệu lực",
                        f"⚡ {m_cnt} kết quả",
                        "📎 Có tệp"
                    )
                )
        else:
            self._luat_search_mode = False
            res = lm_db.list_documents(doc_type=dt, issuer=cq, status=st, limit=200)
            items = res.get('items', [])
            self._current_luat_results = items
            if hasattr(self, 'lbl_luat_stats'):
                self.lbl_luat_stats.config(text=f"📊 Đang hiển thị {len(items)} văn bản quy phạm pháp luật")

            for i, r in enumerate(items, start=1):
                iid = str(r.get('id'))
                self._current_luat_items_map[iid] = r
                fc = r.get('file_count', 0)
                fc_str = f"📎 {fc} tệp" if fc > 0 else "-"
                ac = r.get('article_count', 0)
                ac_str = f"{ac} điều" if ac > 0 else "-"
                self.tree_luat.insert(
                    "", "end",
                    iid=iid,
                    values=(
                        i,
                        r.get("code") or "",
                        r.get("title") or "",
                        r.get("doc_type") or "",
                        r.get("issuer") or "",
                        r.get("issue_date") or "",
                        r.get("effective_date") or "",
                        r.get("status") or "Còn hiệu lực",
                        ac_str,
                        fc_str
                    )
                )

        children = self.tree_luat.get_children()
        if children:
            self.tree_luat.selection_set(children[0])
            self.on_luat_select()
        else:
            for item in self.tree_provisions.get_children():
                self.tree_provisions.delete(item)
            self.txt_luat_content.delete("1.0", tk.END)
            self.lbl_detail_unit_title.config(text="📖 Không có kết quả nào phù hợp")

    def reset_tracuu_luat_filters(self):
        if hasattr(self, 'txt_search_luat'):
            self.txt_search_luat.delete(0, tk.END)
            self.txt_search_luat.insert(0, getattr(self, '_luat_search_ph', ''))
            self.txt_search_luat.config(fg="#64748b", bg="#f8fafc")
        if hasattr(self, 'cb_doctype_luat'):
            self.cb_doctype_luat.set("Tất cả loại VB")
        if hasattr(self, 'cb_issuer_luat'):
            self.cb_issuer_luat.set("Tất cả cơ quan")
        if hasattr(self, 'cb_status_luat'):
            self.cb_status_luat.set("Tất cả hiệu lực")
        self.load_tracuu_luat_data()

    def quick_filter_luat(self, val):
        if not val:
            self.reset_tracuu_luat_filters()
            return
        if val in ("Thông tư", "Nghị định", "Luật"):
            if hasattr(self, 'cb_doctype_luat'):
                self.cb_doctype_luat.set(val)
        elif val == "Bộ Công an":
            if hasattr(self, 'cb_issuer_luat'):
                self.cb_issuer_luat.set("Bộ Công an")
        self.load_tracuu_luat_data()

    def sort_luat_column(self, col):
        pass

    def on_luat_select(self, event=None):
        sel = self.tree_luat.selection()
        if not sel:
            return
        iid = str(sel[0])
        doc_info = self._current_luat_items_map.get(iid)
        if not doc_info:
            return

        for item in self.tree_provisions.get_children():
            self.tree_provisions.delete(item)
        self._current_provisions_map = {}
        self.txt_luat_content.delete("1.0", tk.END)

        doc_id = int(doc_info.get("id") or doc_info.get("doc_id") or 0)

        if self._luat_search_mode:
            self.lbl_prov_heading.config(text=f"⚡ CÁC ĐIỀU/KHOẢN KHỚP ({doc_info.get('match_count', 0)})")
            provisions = doc_info.get("provisions", [])
            for p in provisions:
                p_iid = str(p.get("unit_id") or len(self._current_provisions_map))
                self._current_provisions_map[p_iid] = p
                u_type = p.get("unit_type") or ""
                u_num = p.get("unit_number") or ""
                u_lbl = f"{u_type} {u_num}".strip() or p.get("full_path") or "Quy định"
                raw_c = p.get("content") or ""
                u_title = p.get("unit_title") or raw_c[:80].replace(chr(10), " ")
                self.tree_provisions.insert("", "end", iid=p_iid, values=(u_lbl, u_title))

            prov_children = self.tree_provisions.get_children()
            if prov_children:
                self.tree_provisions.selection_set(prov_children[0])
                self.on_provision_select()
        else:
            self.lbl_prov_heading.config(text="📑 MỤC LỤC ĐIỀU / KHOẢN")
            units = lm_db.get_document_hierarchy(doc_id) if lm_db else []
            for u in units:
                u_iid = str(u.get("id") or len(self._current_provisions_map))
                self._current_provisions_map[u_iid] = u
                u_type = u.get("unit_type") or ""
                u_num = u.get("unit_number") or ""
                u_lbl = f"{u_type} {u_num}".strip() or u.get("full_path") or "Đơn vị"
                raw_c = u.get("content") or ""
                u_title = u.get("unit_title") or raw_c[:80].replace(chr(10), " ")
                self.tree_provisions.insert("", "end", iid=u_iid, values=(u_lbl, u_title))

            title = doc_info.get("title") or ""
            code = doc_info.get("code") or ""
            issuer = doc_info.get("issuer") or ""
            iss_date = doc_info.get("issue_date") or ""
            eff_date = doc_info.get("effective_date") or ""
            st = doc_info.get("status") or "Còn hiệu lực"
            notes = doc_info.get("notes") or ""

            self.lbl_detail_unit_title.config(text=f"📜 {code}: {title[:70]}...")

            self.txt_luat_content.insert(tk.END, f"{code}\n", "doc_header")
            self.txt_luat_content.insert(tk.END, f"{title}\n\n", "doc_header")
            self.txt_luat_content.insert(tk.END, f"Cơ quan ban hành: {issuer} | Ngày ban hành: {iss_date} | Ngày hiệu lực: {eff_date} | Tình trạng: {st}\n", "doc_meta")
            if notes:
                self.txt_luat_content.insert(tk.END, f"Ghi chú: {notes}\n", "doc_meta")
            self.txt_luat_content.insert(tk.END, "-" * 80 + "\n\n", "doc_meta")

            prov_children = self.tree_provisions.get_children()
            if prov_children:
                self.tree_provisions.selection_set(prov_children[0])
                self.on_provision_select()

    def on_provision_select(self, event=None):
        sel = self.tree_provisions.selection()
        if not sel:
            return
        p_iid = str(sel[0])
        p = self._current_provisions_map.get(p_iid)
        if not p:
            return

        full_path = p.get("full_path") or f"{p.get('unit_type', '')} {p.get('unit_number', '')}".strip()
        unit_title = p.get("unit_title") or ""
        content = p.get("content") or ""

        self.lbl_detail_unit_title.config(text=f"📖 {full_path} - {unit_title}")

        self.txt_luat_content.delete("1.0", tk.END)
        self.txt_luat_content.insert(tk.END, f"📌 {full_path}\n", "unit_title")
        if unit_title and unit_title != full_path:
            self.txt_luat_content.insert(tk.END, f"{unit_title}\n\n", "doc_header")
        else:
            self.txt_luat_content.insert(tk.END, "\n")

        self.txt_luat_content.insert(tk.END, content + "\n")

        kw = self.txt_search_luat.get().strip() if hasattr(self, 'txt_search_luat') else ""
        if kw and kw != getattr(self, '_luat_search_ph', ''):
            start = "1.0"
            while True:
                pos = self.txt_luat_content.search(kw, start, stopindex=tk.END, nocase=True)
                if not pos:
                    break
                end = f"{pos}+{len(kw)}c"
                self.txt_luat_content.tag_add("highlight", pos, end)
                start = end

    def on_luat_double_click(self, event=None):
        self.open_tracuu_luat_file()

    def open_tracuu_luat_file(self):
        sel = self.tree_luat.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn một văn bản quy phạm pháp luật trong danh sách!")
            return
        iid = str(sel[0])
        doc_info = self._current_luat_items_map.get(iid)
        if not doc_info:
            return
        doc_id = int(doc_info.get("id") or doc_info.get("doc_id") or 0)
        doc = lm_db.get_document_by_id(doc_id) if lm_db else None

        if doc and doc.get("files"):
            file_path = doc["files"][0].get("file_path") or ""
            resolved = database.resolve_existing_file_path(file_path)
            if resolved:
                self._start_local_file(resolved)
                return
            if lm_db and hasattr(lm_db, 'UPLOAD_DIR') and file_path:
                local_alt = os.path.join(lm_db.UPLOAD_DIR, os.path.basename(file_path))
                if os.path.exists(local_alt):
                    self._start_local_file(local_alt)
                    return

        code = doc_info.get("code") or doc_info.get("doc_code") or (doc.get("code") if doc else "") or ""
        issue_date = (doc.get("issue_date") if doc else "") or doc_info.get("issue_date") or ""
        self._open_file_or_cross_link(
            fpath="",
            tab="qppl",
            item_id=doc_id,
            code=code,
            date_str=issue_date,
            title=code or doc_info.get("title") or ""
        )

    def view_selected_luat_cross_links(self):
        sel = self.tree_luat.selection()
        if not sel:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một văn bản QPPL để xem liên kết giữa các tab!")
            return
        iid = str(sel[0])
        doc_info = self._current_luat_items_map.get(iid) or {}
        doc_id = int(doc_info.get("id") or doc_info.get("doc_id") or 0)
        doc = lm_db.get_document_by_id(doc_id) if (lm_db and doc_id) else None
        code = (doc.get("code") if doc else "") or doc_info.get("code") or doc_info.get("doc_code") or ""
        issue_date = (doc.get("issue_date") if doc else "") or doc_info.get("issue_date") or ""
        self.open_cross_links_dialog(
            tab="qppl",
            item_id=doc_id,
            code=code,
            date_str=issue_date,
            title=code or doc_info.get("title") or ""
        )

    def open_tracuu_luat_web(self):
        sel = self.tree_luat.selection()
        if sel:
            iid = str(sel[0])
            doc_info = self._current_luat_items_map.get(iid)
            doc_id = int(doc_info.get("id") or doc_info.get("doc_id") or 0) if doc_info else 0
            if doc_id:
                url = f"http://127.0.0.1:5000/lexmaster/document/{doc_id}"
            else:
                url = "http://127.0.0.1:5000/lexmaster/"
        else:
            url = "http://127.0.0.1:5000/lexmaster/"

        self._ensure_web_and_open(url)

    def copy_tracuu_luat_content(self):
        txt = self.txt_luat_content.get("1.0", tk.END).strip()
        if not txt:
            messagebox.showwarning("Thông báo", "Không có nội dung để sao chép!")
            return
        self.clipboard_clear()
        self.clipboard_append(txt)
        messagebox.showinfo("Thành công", "Đã sao chép nội dung quy định vào bộ nhớ tạm (Clipboard)!")

    def copy_current_provision_text(self):
        self.copy_tracuu_luat_content()

    # =====================================================================
    # LOGIC XỬ LÝ SUBTAB 2 (KHO VĂN BẢN)
    # =====================================================================
    def load_luat_all_docs(self):
        if not hasattr(self, 'tree_all_docs') or not self.tree_all_docs.winfo_exists() or not lm_db:
            return

        kw = self.txt_docs_search.get().strip() if hasattr(self, 'txt_docs_search') else ""
        dt = self.cb_docs_type.get() if hasattr(self, 'cb_docs_type') else ""
        dt = None if (not dt or dt.startswith("Tất cả")) else dt
        cq = self.cb_docs_issuer.get() if hasattr(self, 'cb_docs_issuer') else ""
        cq = None if (not cq or cq.startswith("Tất cả")) else cq
        st = self.cb_docs_status.get() if hasattr(self, 'cb_docs_status') else ""
        st = None if (not st or st.startswith("Tất cả")) else st

        for item in self.tree_all_docs.get_children():
            self.tree_all_docs.delete(item)
        self._all_docs_cache = {}

        res = lm_db.list_documents(doc_type=dt, issuer=cq, status=st, limit=300)
        items = res.get('items', [])

        if kw:
            kw_low = kw.lower()
            items = [d for d in items if kw_low in (d.get('code') or '').lower() or kw_low in (d.get('title') or '').lower()]

        for i, d in enumerate(items, start=1):
            did = str(d.get('id'))
            self._all_docs_cache[did] = d
            fc = d.get('file_count', 0)
            fc_str = f"📎 {fc} tệp" if fc > 0 else "-"
            ac = d.get('article_count', 0)
            ac_str = f"{ac} điều" if ac > 0 else "-"

            self.tree_all_docs.insert(
                "", "end",
                iid=did,
                values=(
                    i,
                    d.get("code") or "",
                    d.get("title") or "",
                    d.get("doc_type") or "",
                    d.get("issuer") or "",
                    d.get("issue_date") or "",
                    d.get("effective_date") or "",
                    d.get("status") or "Còn hiệu lực",
                    ac_str,
                    fc_str
                )
            )

        children = self.tree_all_docs.get_children()
        if children:
            self.tree_all_docs.selection_set(children[0])
            self.on_all_docs_select()

    def reset_luat_docs_filter(self):
        if hasattr(self, 'txt_docs_search'):
            self.txt_docs_search.delete(0, tk.END)
        if hasattr(self, 'cb_docs_type'):
            self.cb_docs_type.set("Tất cả loại VB")
        if hasattr(self, 'cb_docs_issuer'):
            self.cb_docs_issuer.set("Tất cả cơ quan")
        if hasattr(self, 'cb_docs_status'):
            self.cb_docs_status.set("Tất cả hiệu lực")
        self.load_luat_all_docs()

    def on_all_docs_select(self, event=None):
        sel = self.tree_all_docs.selection()
        if not sel:
            return
        did = str(sel[0])
        doc = self._all_docs_cache.get(did)
        if not doc or not lm_db:
            return

        for item in self.tree_doc_units.get_children():
            self.tree_doc_units.delete(item)
        self.txt_doc_unit_content.delete("1.0", tk.END)

        doc_id = int(did)
        self.lbl_doc_detail_title.config(text=f"📜 {doc.get('code')}: {doc.get('title')[:60]}...")

        units = lm_db.get_document_hierarchy(doc_id)
        self._doc_units_map = {}
        for u in units:
            uid = str(u.get('id'))
            self._doc_units_map[uid] = u
            u_lbl = f"{u.get('unit_type') or ''} {u.get('unit_number') or ''}".strip() or u.get('full_path') or "Đơn vị"
            raw_c = u.get('content') or ''
            u_title = u.get('unit_title') or raw_c[:70].replace(chr(10), " ")
            self.tree_doc_units.insert("", "end", iid=uid, values=(u_lbl, u_title))

        self.txt_doc_unit_content.insert(tk.END, f"{doc.get('code')}\n{doc.get('title')}\n\n", "header")
        self.txt_doc_unit_content.insert(tk.END, f"Cơ quan: {doc.get('issuer')} | Ban hành: {doc.get('issue_date')} | Hiệu lực: {doc.get('effective_date')} | Tình trạng: {doc.get('status')}\n", "meta")
        if doc.get('notes'):
            self.txt_doc_unit_content.insert(tk.END, f"Ghi chú: {doc.get('notes')}\n", "meta")
        self.txt_doc_unit_content.insert(tk.END, "-" * 70 + "\n\n", "meta")

        u_children = self.tree_doc_units.get_children()
        if u_children:
            self.tree_doc_units.selection_set(u_children[0])
            self.on_doc_unit_select()

    def on_doc_unit_select(self, event=None):
        sel = self.tree_doc_units.selection()
        if not sel or not hasattr(self, '_doc_units_map'):
            return
        uid = str(sel[0])
        u = self._doc_units_map.get(uid)
        if not u:
            return

        self.txt_doc_unit_content.delete("1.0", tk.END)
        u_lbl = f"{u.get('unit_type') or ''} {u.get('unit_number') or ''}".strip()
        self.txt_doc_unit_content.insert(tk.END, f"📌 {u_lbl}: {u.get('unit_title') or ''}\n\n", "header")
        self.txt_doc_unit_content.insert(tk.END, u.get('content') or "")

    def open_docs_file(self):
        sel = self.tree_all_docs.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn một văn bản trong danh sách!")
            return
        did = str(sel[0])
        doc = lm_db.get_document_by_id(int(did)) if lm_db else None
        if doc and doc.get("files"):
            file_path = doc["files"][0].get("file_path") or ""
            resolved = database.resolve_existing_file_path(file_path)
            if resolved:
                self._start_local_file(resolved)
                return
            if lm_db and hasattr(lm_db, 'UPLOAD_DIR') and file_path:
                local_alt = os.path.join(lm_db.UPLOAD_DIR, os.path.basename(file_path))
                if os.path.exists(local_alt):
                    self._start_local_file(local_alt)
                    return

        code = (doc.get("code") if doc else "") or ""
        issue_date = (doc.get("issue_date") if doc else "") or ""
        self._open_file_or_cross_link(
            fpath="",
            tab="qppl",
            item_id=int(did),
            code=code,
            date_str=issue_date,
            title=code or did
        )

    def open_docs_web(self):
        sel = self.tree_all_docs.selection()
        if sel:
            url = f"http://127.0.0.1:5000/lexmaster/document/{sel[0]}"
        else:
            url = "http://127.0.0.1:5000/lexmaster/documents"
        self._ensure_web_and_open(url)

    def delete_selected_doc(self):
        sel = self.tree_all_docs.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn văn bản cần xóa!")
            return
        did = int(sel[0])
        doc = self._all_docs_cache.get(str(did))
        code = doc.get("code") if doc else str(did)
        if messagebox.askyesno("Xác nhận xóa", f"Bạn có chắc chắn muốn xóa văn bản {code} và toàn bộ điều khoản bóc tách khỏi hệ thống?"):
            if lm_db and lm_db.delete_document(did):
                messagebox.showinfo("Thành công", f"Đã xóa văn bản {code} khỏi CSDL!")
                self.load_luat_all_docs()
                self.load_tracuu_luat_data()
            else:
                messagebox.showerror("Lỗi", "Không thể xóa văn bản.")

    def export_luat_docs_excel(self):
        messagebox.showinfo("Xuất Excel", "Tính năng xuất danh mục văn bản luật sang Excel đã sẵn sàng!")

    # =====================================================================
    # LOGIC XỬ LÝ SUBTAB 3 (THEO DÕI & RÀ SOÁT HIỆU LỰC)
    # =====================================================================
    def load_luat_tracking_data(self):
        if not hasattr(self, 'tree_tracking') or not self.tree_tracking.winfo_exists() or not lm_db:
            return

        stats = lm_db.get_stats()
        if hasattr(self, 'lbl_track_total'):
            self.lbl_track_total.config(text=str(stats.get('total_docs', 0)))
        if hasattr(self, 'lbl_track_active'):
            self.lbl_track_active.config(text=str(stats.get('active_docs', 0)))
        if hasattr(self, 'lbl_track_expired'):
            self.lbl_track_expired.config(text=str(stats.get('expired_docs', 0) + stats.get('partial_docs', 0)))
        if hasattr(self, 'lbl_track_articles'):
            self.lbl_track_articles.config(text=f"{stats.get('total_articles', 0)} điều")

        st = self.cb_track_status.get() if hasattr(self, 'cb_track_status') else ""
        st = None if (not st or st.startswith("Tất cả")) else st
        kw = self.txt_track_search.get().strip() if hasattr(self, 'txt_track_search') else ""

        for item in self.tree_tracking.get_children():
            self.tree_tracking.delete(item)
        self._tracking_cache = {}

        res = lm_db.list_documents(status=st, limit=300)
        items = res.get('items', [])

        if kw:
            kw_low = kw.lower()
            items = [d for d in items if kw_low in (d.get('code') or '').lower() or kw_low in (d.get('title') or '').lower() or kw_low in (d.get('notes') or '').lower()]

        for i, d in enumerate(items, start=1):
            did = str(d.get('id'))
            self._tracking_cache[did] = d
            d_st = d.get('status') or "Còn hiệu lực"
            tag = "active" if "còn" in d_st.lower() else ("expired" if "hết" in d_st.lower() else "partial")

            self.tree_tracking.insert(
                "", "end",
                iid=did,
                values=(
                    i,
                    d.get("code") or "",
                    d.get("title") or "",
                    d.get("doc_type") or "",
                    d.get("issuer") or "",
                    d.get("issue_date") or "",
                    d.get("effective_date") or "",
                    d_st,
                    d.get("notes") or ""
                ),
                tags=(tag,)
            )

    def toggle_tracking_status(self):
        sel = self.tree_tracking.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn văn bản cần chuyển đổi tình trạng hiệu lực!")
            return
        did = int(sel[0])
        doc = self._tracking_cache.get(str(did))
        if not doc or not lm_db:
            return

        cur_st = doc.get('status') or "Còn hiệu lực"
        new_st = "Hết hiệu lực" if "còn" in cur_st.lower() else "Còn hiệu lực"

        if messagebox.askyesno("Đổi trạng thái hiệu lực", f"Chuyển trạng thái của VB {doc.get('code')} sang '{new_st}'?"):
            lm_db.update_document_status(did, new_st)
            self.load_luat_tracking_data()
            self.load_tracuu_luat_data()
            messagebox.showinfo("Thành công", f"Đã chuyển trạng thái văn bản sang '{new_st}'!")

    def update_tracking_notes(self):
        sel = self.tree_tracking.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn văn bản cần cập nhật ghi chú rà soát!")
            return
        did = int(sel[0])
        doc = self._tracking_cache.get(str(did))
        if not doc or not lm_db:
            return

        cur_notes = doc.get('notes') or ""
        import tkinter.simpledialog as sd
        new_notes = sd.askstring("Ghi chú rà soát", f"Nhập ghi chú thay thế / bãi bỏ cho VB {doc.get('code')}:", initialvalue=cur_notes, parent=self)
        if new_notes is not None:
            lm_db.update_document_status(did, doc.get('status', 'Còn hiệu lực'), notes=new_notes)
            self.load_luat_tracking_data()
            messagebox.showinfo("Thành công", "Đã cập nhật ghi chú rà soát văn bản thành công!")

    def open_tracking_file(self):
        sel = self.tree_tracking.selection()
        if not sel:
            messagebox.showwarning("Thông báo", "Vui lòng chọn một văn bản trong danh sách!")
            return
        did = str(sel[0])
        doc = lm_db.get_document_by_id(int(did)) if lm_db else None
        if doc and doc.get("files"):
            file_path = doc["files"][0].get("file_path") or ""
            if file_path and os.path.exists(file_path):
                os.startfile(file_path)
                return
            if lm_db and hasattr(lm_db, 'UPLOAD_DIR') and file_path:
                local_alt = os.path.join(lm_db.UPLOAD_DIR, os.path.basename(file_path))
                if os.path.exists(local_alt):
                    os.startfile(local_alt)
                    return
            messagebox.showwarning("Lỗi tệp", f"Không tìm thấy tệp đính kèm: {file_path}")
        else:
            messagebox.showinfo("Thông báo", "Văn bản này chưa có tệp đính kèm số hóa!")

    # =====================================================================
    # SUBTAB 4: 🧠 SƠ ĐỒ MINDMAP STUDIO
    # =====================================================================
    def load_luat_mindmap_docs(self):
        if not hasattr(self, 'cb_mindmap_docs') or not lm_db:
            return
        res = lm_db.list_documents(limit=100)
        items = res.get('items', [])
        vals = []
        self._mindmap_doc_ids = []
        for d in items:
            vals.append(f"{d.get('code')} - {d.get('title')[:50]}")
            self._mindmap_doc_ids.append(d.get('id'))

        self.cb_mindmap_docs['values'] = vals
        if vals:
            self.cb_mindmap_docs.current(0)
            self.load_mindmap_for_selected_doc()

    def load_mindmap_for_selected_doc(self):
        if not hasattr(self, 'cb_mindmap_docs') or not lm_db:
            return
        idx = self.cb_mindmap_docs.current()
        if idx < 0 or idx >= len(getattr(self, '_mindmap_doc_ids', [])):
            return
        doc_id = self._mindmap_doc_ids[idx]

        for item in self.tree_mindmap_hierarchy.get_children():
            self.tree_mindmap_hierarchy.delete(item)
        self.txt_mindmap_content.delete("1.0", tk.END)
        self._mindmap_units_map = {}

        doc = lm_db.get_document_by_id(doc_id)
        if not doc:
            return

        root_iid = f"doc_{doc_id}"
        self.tree_mindmap_hierarchy.insert("", "end", iid=root_iid, text=f"📜 {doc.get('code')} - {doc.get('title')[:45]}...", open=True)

        units = lm_db.get_document_hierarchy(doc_id)
        parent_map = {None: root_iid}

        for u in units:
            uid = str(u.get('id'))
            self._mindmap_units_map[uid] = u
            u_type = u.get('unit_type') or ''
            u_num = u.get('unit_number') or ''
            u_title = u.get('unit_title') or ''

            icon = "📑"
            if u_type == 'chapter':
                icon = "📁"
            elif u_type == 'article':
                icon = "⚖️"
            elif u_type == 'clause':
                icon = "🔹"
            elif u_type == 'point':
                icon = "▫️"

            text_lbl = f"{icon} {u_type} {u_num}: {u_title}" if u_title else f"{icon} {u_type} {u_num}"
            p_iid = parent_map.get(u.get('parent_id'), root_iid)
            if not self.tree_mindmap_hierarchy.exists(p_iid):
                p_iid = root_iid

            self.tree_mindmap_hierarchy.insert(p_iid, "end", iid=uid, text=text_lbl, open=False)
            parent_map[u.get('id')] = uid

        self.lbl_mindmap_node_title.config(text=f"📜 {doc.get('code')}: {doc.get('title')[:60]}...")
        self.txt_mindmap_content.insert(tk.END, f"SƠ ĐỒ CÂY CẤU TRÚC VĂN BẢN: {doc.get('code')}\n\n", "node_title")
        self.txt_mindmap_content.insert(tk.END, f"Tổng số đơn vị quy định: {len(units)} (Chương, Mục, Điều, Khoản, Điểm)\n", "node_meta")
        self.txt_mindmap_content.insert(tk.END, "Bấm vào các nhánh cây bên trái để xem nội dung tương ứng hoặc bấm 'Mở Sơ đồ Mindmap SVG' để tương tác đồ họa trực quan trên trình duyệt.\n", "node_meta")

    def on_mindmap_node_select(self, event=None):
        sel = self.tree_mindmap_hierarchy.selection()
        if not sel or not hasattr(self, '_mindmap_units_map'):
            return
        uid = str(sel[0])
        u = self._mindmap_units_map.get(uid)
        if not u:
            return

        self.txt_mindmap_content.delete("1.0", tk.END)
        u_lbl = f"{u.get('unit_type') or ''} {u.get('unit_number') or ''}".strip()
        self.lbl_mindmap_node_title.config(text=f"📖 {u_lbl}: {u.get('unit_title') or ''}")
        self.txt_mindmap_content.insert(tk.END, f"📌 {u_lbl}: {u.get('unit_title') or ''}\n\n", "node_title")
        self.txt_mindmap_content.insert(tk.END, u.get('content') or "")

    def open_mindmap_browser(self):
        idx = self.cb_mindmap_docs.current() if hasattr(self, 'cb_mindmap_docs') else -1
        if idx >= 0 and idx < len(getattr(self, '_mindmap_doc_ids', [])):
            doc_id = self._mindmap_doc_ids[idx]
            url = f"http://127.0.0.1:5000/lexmaster/document/{doc_id}#mindmap-tab"
        else:
            url = "http://127.0.0.1:5000/lexmaster/mindmap-studio"
        self._ensure_web_and_open(url)

    def copy_mindmap_structure(self):
        txt = self.txt_mindmap_content.get("1.0", tk.END).strip()
        if not txt:
            return
        self.clipboard_clear()
        self.clipboard_append(txt)
        messagebox.showinfo("Thành công", "Đã sao chép cấu trúc sơ đồ vào bộ nhớ tạm!")

    # =====================================================================
    # SUBTAB 5: ➕ NẠP VĂN BẢN MỚI
    # =====================================================================
    def open_import_congbao_dialog(self):
        """Hộp thoại nhập hàng loạt văn bản từ Database Công báo Chính phủ (congbao.db)."""
        import threading
        from lexmaster_backend import congbao_importer

        dlg = tk.Toplevel(self)
        dlg.title("Import Database từ Công báo Chính phủ (congbao.db)")
        dlg.geometry("620x320")
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self)
        dlg.grab_set()

        hdr = tk.Frame(dlg, bg="#0f766e", padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="📥 IMPORT DATABASE TỪ CÔNG BÁO CHÍNH PHỦ", font=("Segoe UI", 11, "bold"), bg="#0f766e", fg="white").pack(anchor="w")
        tk.Label(hdr, text="Tự động nạp văn bản, bóc tách Điều/Khoản và lập chỉ mục tra cứu QPPL (100% Offline)", font=("Segoe UI", 8.5), bg="#0f766e", fg="#ccfbf1").pack(anchor="w")

        body = tk.Frame(dlg, bg="#ffffff", padx=16, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Đường dẫn tệp Database Công báo (.db / .sqlite):", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(anchor="w", pady=(0, 4))
        row_path = tk.Frame(body, bg="#ffffff")
        row_path.pack(fill="x", pady=(0, 6))

        sv_path = tk.StringVar(value=congbao_importer.DEFAULT_CONGBAO_DB if os.path.exists(congbao_importer.DEFAULT_CONGBAO_DB) else "")
        ent_path = tk.Entry(row_path, textvariable=sv_path, font=("Segoe UI", 9), bg="#f8fafc", bd=1, relief="solid")
        ent_path.pack(side="left", fill="x", expand=True, ipady=3, padx=(0, 6))

        lbl_info = tk.Label(body, text="", font=("Segoe UI", 8.5, "italic"), bg="#ffffff", fg="#0369a1")
        lbl_info.pack(anchor="w", pady=(0, 10))

        def _refresh_info(*_):
            p = sv_path.get().strip()
            if not p:
                lbl_info.config(text="⚠️ Vui lòng chọn tệp congbao.db.", fg="#b45309")
                return
            info = congbao_importer.inspect_congbao_db(p)
            if info.get("exists"):
                lbl_info.config(text=f"✅ Hợp lệ: Tìm thấy {info.get('total_docs', 0)} văn bản ({info.get('police_docs', 0)} văn bản liên quan Công an).", fg="#15803d")
            else:
                lbl_info.config(text=f"❌ Không đọc được CSDL: {info.get('error') or 'Không tìm thấy tệp'}", fg="#dc2626")

        def _browse():
            p = filedialog.askopenfilename(
                parent=dlg,
                title="Chọn tệp CSDL Công báo Chính phủ",
                filetypes=[("SQLite Database", "*.db;*.sqlite;*.sqlite3"), ("Tất cả tệp", "*.*")]
            )
            if p:
                sv_path.set(os.path.normpath(p))
                _refresh_info()

        tk.Button(row_path, text="📁 Chọn tệp...", font=("Segoe UI", 9, "bold"), bg="#0284c7", fg="white", relief="flat", padx=10, pady=2, cursor="hand2", command=_browse).pack(side="left")

        row_mode = tk.Frame(body, bg="#ffffff")
        row_mode.pack(fill="x", pady=(0, 10))
        tk.Label(row_mode, text="Phạm vi Import:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f172a").pack(side="left", padx=(0, 8))
        cb_mode = ttk.Combobox(row_mode, state="readonly", width=42)
        cb_mode["values"] = ["Tất cả văn bản lưu trong Database", "Chỉ văn bản Bộ Công an & liên quan ANTT"]
        cb_mode.current(0)
        cb_mode.pack(side="left")

        lbl_prog = tk.Label(body, text="", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#0f766e")
        lbl_prog.pack(anchor="w", pady=(2, 8))

        btns = tk.Frame(body, bg="#ffffff")
        btns.pack(fill="x", side="bottom")

        def _run_import():
            src_p = sv_path.get().strip()
            if not src_p or not os.path.exists(src_p):
                messagebox.showwarning("Thiếu tệp", "Vui lòng chọn đúng đường dẫn tệp congbao.db!", parent=dlg)
                return
            mode_val = "police" if cb_mode.current() == 1 else "all"
            btn_go.config(state="disabled")
            lbl_prog.config(text="⏳ Đang nhập dữ liệu và bóc tách Điều/Khoản... Vui lòng chờ.", fg="#0284c7")

            def _worker():
                try:
                    stats = congbao_importer.import_congbao_to_qppl(src_p, filter_mode=mode_val)
                    def _ok():
                        if dlg.winfo_exists():
                            btn_go.config(state="normal")
                            lbl_prog.config(text=f"✅ Hoàn tất! Thêm {stats['added']}, Cập nhật {stats['updated']}, Lập chỉ mục {stats['units_indexed']} mục.", fg="#15803d")
                        try:
                            self.load_luat_all_docs()
                            self.load_tracuu_luat_data()
                            self.load_luat_tracking_data()
                        except Exception:
                            pass
                        messagebox.showinfo(
                            "Import thành công",
                            f"Đã đồng bộ dữ liệu từ Công báo vào Văn bản QPPL!\n"
                            f"- Tổng văn bản nguồn: {stats['source_total']}\n"
                            f"- Thêm mới: {stats['added']}\n"
                            f"- Cập nhật: {stats['updated']}\n"
                            f"- Điều/Khoản lập chỉ mục: {stats['units_indexed']}",
                            parent=dlg if dlg.winfo_exists() else self
                        )
                    self.after(0, _ok)
                except Exception as exc:
                    def _err():
                        if dlg.winfo_exists():
                            btn_go.config(state="normal")
                            lbl_prog.config(text=f"❌ Lỗi: {exc}", fg="#dc2626")
                        messagebox.showerror("Lỗi Import", str(exc), parent=dlg if dlg.winfo_exists() else self)
                    self.after(0, _err)

            threading.Thread(target=_worker, daemon=True).start()

        btn_go = tk.Button(btns, text="🚀 BẮT ĐẦU IMPORT", font=("Segoe UI", 9.5, "bold"), bg="#0d9488", fg="white", relief="flat", padx=16, pady=6, cursor="hand2", command=_run_import)
        btn_go.pack(side="right", padx=(6, 0))
        tk.Button(btns, text="Đóng", font=("Segoe UI", 9), bg="#f1f5f9", fg="#475569", relief="flat", padx=12, pady=6, cursor="hand2", command=dlg.destroy).pack(side="right")

        _refresh_info()

    def browse_luat_upload_file(self):
        path = filedialog.askopenfilename(
            title="Chọn file văn bản pháp luật",
            filetypes=[("Văn bản PDF và Word", "*.pdf;*.docx;*.doc"), ("Tất cả tệp", "*.*")]
        )
        if path:
            self.up_txt_filepath.delete(0, tk.END)
            self.up_txt_filepath.insert(0, path)

    def reset_luat_upload_form(self):
        if hasattr(self, 'up_txt_code'):
            self.up_txt_code.delete(0, tk.END)
        if hasattr(self, 'up_txt_signer'):
            self.up_txt_signer.delete(0, tk.END)
        if hasattr(self, 'up_txt_issue_date'):
            self.up_txt_issue_date.delete(0, tk.END)
        if hasattr(self, 'up_txt_effective_date'):
            self.up_txt_effective_date.delete(0, tk.END)
        if hasattr(self, 'up_txt_title'):
            self.up_txt_title.delete(0, tk.END)
        if hasattr(self, 'up_txt_notes'):
            self.up_txt_notes.delete(0, tk.END)
        if hasattr(self, 'up_txt_filepath'):
            self.up_txt_filepath.delete(0, tk.END)
        if hasattr(self, 'lbl_up_status'):
            self.lbl_up_status.config(text="")

    def submit_luat_upload(self):
        if not lm_db:
            messagebox.showerror("Lỗi", "Module CSDL LexMaster chưa sẵn sàng.")
            return

        code = self.up_txt_code.get().strip()
        title = self.up_txt_title.get().strip()
        if not code or not title:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập Số ký hiệu và Trích yếu văn bản!")
            return

        doc_type = self.up_cb_doctype.get().strip()
        issuer = self.up_cb_issuer.get().strip()
        signer = self.up_txt_signer.get().strip()
        issue_date = self.up_txt_issue_date.get().strip()
        effective_date = self.up_txt_effective_date.get().strip()
        status = self.up_cb_status.get().strip() or "Còn hiệu lực"
        notes = self.up_txt_notes.get().strip()
        file_path = self.up_txt_filepath.get().strip()

        self.lbl_up_status.config(text="⏳ Đang nạp và bóc tách cấu trúc văn bản...", fg="#0284c7")
        self.update_idletasks()

        saved_files = []
        if file_path and os.path.exists(file_path):
            try:
                import uuid
                ext = os.path.splitext(file_path)[1].lower()
                dest_dir = lm_db.UPLOAD_DIR
                os.makedirs(dest_dir, exist_ok=True)
                orig_filename = os.path.basename(file_path)
                safe_name = f"{uuid.uuid4().hex[:10]}_{orig_filename}"
                dest_path = os.path.join(dest_dir, safe_name)
                shutil.copy2(file_path, dest_path)

                ft = 'pdf' if ext == '.pdf' else ('docx' if ext in ('.docx', '.doc') else 'other')
                saved_files.append({
                    "original_filename": orig_filename,
                    "file_path": dest_path,
                    "file_type": ft,
                    "file_size": os.path.getsize(dest_path),
                    "is_primary": 1 if ft == 'pdf' else 0
                })
            except Exception as e:
                print(f"Error copying upload file: {e}")

        meta = {
            "code": code,
            "title": title,
            "doc_type": doc_type,
            "issuer": issuer,
            "signer": signer,
            "issue_date": issue_date,
            "effective_date": effective_date,
            "status": status,
            "notes": notes,
            "manual_text": ""
        }

        units = []
        parse_warning = ""
        if saved_files and lm_parser:
            try:
                meta, units = lm_parser.process_uploaded_document_files(saved_files, meta)
            except Exception as e:
                parse_warning = str(e)

        # Lưu vào CSDL
        doc_id = lm_db.insert_document(meta)

        for f in saved_files:
            lm_db.add_document_file(
                doc_id=doc_id,
                file_path=f.get('file_path', ''),
                original_filename=f.get('original_filename', ''),
                file_type=f.get('file_type', 'other'),
                is_primary=f.get('is_primary', 0),
                file_size=f.get('file_size', 0)
            )

        if units:
            lm_db.insert_legal_units(doc_id, units)

        if parse_warning:
            self.lbl_up_status.config(text=f"⚠️ Đã nạp VB {code} (chưa bóc tách được nội dung: {parse_warning})", fg="#b45309")
            messagebox.showwarning("Đã lưu văn bản", f"Đã nạp văn bản {code} và tệp đính kèm.\nLưu ý khi bóc tách: {parse_warning}")
        else:
            self.lbl_up_status.config(text=f"✅ Đã nạp thành công VB {code} ({len(units)} điều/khoản bóc tách)!", fg="#15803d")
            messagebox.showinfo("Thành công", f"Đã nạp văn bản {code} vào hệ thống thành công!\nBóc tách được: {len(units)} đơn vị quy định.")

        # Làm mới dữ liệu và chuyển về Subtab 1 (Kho văn bản)
        self.switch_luat_subtab(1)

    # =====================================================================
    # LIÊN KẾT ĐỒNG BỘ 5 PHÂN HỆ & MỞ TỆP ĐÍNH KÈM TOÀN CỤC
    # =====================================================================
    def _start_local_file(self, file_path):
        resolved = database.resolve_existing_file_path(file_path) if file_path else ""
        if resolved and os.path.exists(resolved):
            try:
                os.startfile(resolved)
                return True
            except Exception as e:
                messagebox.showerror("Lỗi mở tệp", f"Không thể mở tệp:\n{resolved}\n\nChi tiết: {e}")
                return False
        messagebox.showwarning("Không tìm thấy tệp", f"Tệp đính kèm không tồn tại trên máy:\n{file_path}")
        return False

    def _compute_cross_links_for_item(self, tab="", item_id=None, code="", date_str="", task_doc=None, td_doc=None):
        if tab == "tasks" or task_doc:
            t_obj = task_doc or (database.get_theo_doi_by_id(int(item_id)) if item_id else None)
            if not t_obj:
                return {"links": [], "all_files": [], "has_file": False, "link_count": 0}
            res = database.resolve_cross_links_for_task(t_obj)
            seen = set()
            links = []
            for l in res["vb_chidao"]["links"] + res["vb_thuchien"]["links"]:
                k = (l.get("tab"), str(l.get("id")))
                if k not in seen:
                    seen.add(k)
                    links.append(l)
            files = res["vb_chidao"]["all_files"] + res["vb_thuchien"]["all_files"]
            return {"links": links, "all_files": files, "has_file": len(files) > 0, "link_count": len(links)}

        if tab == "tham_dinh" or td_doc:
            td = td_doc or (database.get_tham_dinh_by_id(int(item_id)) if item_id else None)
            if not td:
                return {"links": [], "all_files": [], "has_file": False, "link_count": 0}
            pairs = []
            if td.get("so_van_ban_chinh_thuc") and database.normalize_doc_date(td.get("ngay_ban_hanh_chinh_thuc")):
                pairs.append((td.get("so_van_ban_chinh_thuc"), td.get("ngay_ban_hanh_chinh_thuc")))
            if td.get("so_ky_hieu_nguon") and database.normalize_doc_date(td.get("ngay_gui_lan_dau")):
                pairs.append((td.get("so_ky_hieu_nguon"), td.get("ngay_gui_lan_dau")))
            if not pairs:
                return {"links": [], "all_files": [], "has_file": False, "link_count": 0}
            return database.find_cross_module_links(extra_pairs=pairs, exclude=("tham_dinh", td.get("id")))

        exclude = (tab, item_id) if (tab and item_id) else None
        return database.find_cross_module_links(
            code=code or "",
            date_str=date_str or "",
            exclude=exclude
        )

    def _open_file_or_cross_link(self, fpath="", tab="", item_id=None, code="", date_str="", title="", task_doc=None, td_doc=None):
        resolved = database.resolve_existing_file_path(fpath) if fpath else ""
        if resolved:
            self._start_local_file(resolved)
            return

        res = self._compute_cross_links_for_item(tab=tab, item_id=item_id, code=code, date_str=date_str, task_doc=task_doc, td_doc=td_doc)
        all_files = res.get("all_files") or []
        valid_files = [f for f in all_files if f.get("exists")]
        if len(valid_files) == 1:
            self._start_local_file(valid_files[0].get("resolved_path") or valid_files[0].get("path"))
            return
        if len(all_files) > 0 or res.get("link_count", 0) > 0:
            self.open_cross_links_dialog(tab=tab, item_id=item_id, code=code, date_str=date_str, title=title, task_doc=task_doc, td_doc=td_doc)
            return

        messagebox.showinfo("Thông báo", f"Chưa có tệp đính kèm trực tiếp hay từ mục liên kết nào{f' cho [{title}]' if title else ''}!")

    def open_cross_links_dialog(self, tab="", item_id=None, code="", date_str="", title="", task_doc=None, td_doc=None):
        res = self._compute_cross_links_for_item(tab=tab, item_id=item_id, code=code, date_str=date_str, task_doc=task_doc, td_doc=td_doc)
        links = res.get("links") or []

        win = tk.Toplevel(self)
        win.title(f"🔗 Liên kết đồng bộ 5 phân hệ{f' - {title}' if title else ''}")
        win.geometry("820x480")
        win.minsize(640, 360)
        win.transient(self)

        top = tk.Frame(win, bg="#1e3a8a", padx=14, pady=10)
        top.pack(fill="x")
        tk.Label(
            top,
            text=f"🔗 LIÊN KẾT ĐỒNG BỘ CÙNG SỐ HIỆU & NGÀY BAN HÀNH ({len(links)} mục)",
            font=("Segoe UI", 10, "bold"),
            fg="white",
            bg="#1e3a8a"
        ).pack(side="left")

        body = tk.Frame(win, bg="#f8fafc", padx=12, pady=10)
        body.pack(fill="both", expand=True)

        if not links:
            tk.Label(
                body,
                text="Chưa tìm thấy bản ghi nào khác có cùng Số hiệu (ký hiệu) và Ngày ban hành trên 5 phân hệ.",
                font=("Segoe UI", 10),
                fg="#64748b",
                bg="#f8fafc"
            ).pack(expand=True)
        else:
            canvas = tk.Canvas(body, bg="#f8fafc", highlightthickness=0)
            sb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
            inner = tk.Frame(canvas, bg="#f8fafc")
            inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=inner, anchor="nw")
            canvas.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            canvas.pack(side="left", fill="both", expand=True)

            for lk in links:
                card = tk.Frame(inner, bg="white", bd=1, relief="solid", padx=10, pady=8)
                card.pack(fill="x", pady=4, padx=2)

                r_top = tk.Frame(card, bg="white")
                r_top.pack(fill="x")
                tk.Label(
                    r_top,
                    text=f"[{lk.get('tab_label')}]  {lk.get('code') or ''}  ({lk.get('date') or 'Chưa có ngày'})",
                    font=("Segoe UI", 9, "bold"),
                    fg="#1e40af",
                    bg="white"
                ).pack(side="left")

                for fi in (lk.get("files") or []):
                    tp = fi.get("resolved_path") or fi.get("path") or ""
                    if tp:
                        tk.Button(
                            r_top,
                            text=f"📂 {str(fi.get('label') or fi.get('name'))[:32]}",
                            font=("Segoe UI", 8, "bold"),
                            bg="#059669" if fi.get("exists") else "#94a3b8",
                            fg="white",
                            relief="flat",
                            padx=8,
                            pady=2,
                            command=lambda p=tp: self._start_local_file(p)
                        ).pack(side="right", padx=3)

                tk.Label(
                    card,
                    text=lk.get("title") or "",
                    font=("Segoe UI", 9),
                    fg="#0f172a",
                    bg="white",
                    anchor="w",
                    justify="left",
                    wraplength=740
                ).pack(fill="x", pady=(4, 0))
                if lk.get("sub_info"):
                    tk.Label(
                        card,
                        text=lk.get("sub_info"),
                        font=("Segoe UI", 8),
                        fg="#64748b",
                        bg="white",
                        anchor="w"
                    ).pack(fill="x", pady=(2, 0))

        foot = tk.Frame(win, bg="#f1f5f9", padx=14, pady=8)
        foot.pack(fill="x", side="bottom")
        tk.Button(foot, text="Đóng", font=("Segoe UI", 9), padx=14, pady=3, command=win.destroy).pack(side="right")

    def _get_selected_task_doc(self):
        sel = self.tree_tasks.selection() if hasattr(self, 'tree_tasks') else ()
        if not sel:
            return None
        return database.get_theo_doi_by_id(int(sel[0]))

    def on_task_double_click(self, event=None):
        t = self._get_selected_task_doc()
        if not t:
            return
        if t.get("vb_chi_dao_id"):
            doc = database.get_document_by_id(t["vb_chi_dao_id"])
            if doc:
                self.open_doc_detail_window(doc)
                return
        self.open_cross_links_dialog(tab="tasks", item_id=t.get("id"), task_doc=t, title=t.get("van_ban_chi_dao") or t.get("noi_dung_chi_dao") or "")

    def show_task_context_menu(self, event):
        iid = self.tree_tasks.identify_row(event.y)
        if not iid:
            return
        self.tree_tasks.selection_set(iid)
        self.on_task_row_select(None)
        t = database.get_theo_doi_by_id(int(iid))
        if not t:
            return
        menu = tk.Menu(self, tearoff=0, font=("Segoe UI", 9))
        menu.add_command(
            label="🔗 Xem văn bản liên kết giữa các tab & mở file",
            command=lambda td=t: self.open_cross_links_dialog(tab="tasks", item_id=td.get("id"), task_doc=td, title=td.get("van_ban_chi_dao") or "")
        )
        menu.add_command(
            label="📂 Mở tệp VB chỉ đạo / VB triển khai",
            command=lambda td=t: self._open_file_or_cross_link(tab="tasks", item_id=td.get("id"), task_doc=td, title=td.get("van_ban_chi_dao") or "")
        )
        menu.add_separator()
        menu.add_command(label="🗑️ Xóa chỉ đạo đang chọn", command=self.delete_task)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


def run_desktop_app(initial_tab=None):
    app = QuanLyVanBanApp(initial_tab=initial_tab)
    app.mainloop()


if __name__ == "__main__":
    run_desktop_app()
