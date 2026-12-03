# -*- coding: utf-8 -*-
"""
Database module for 'Quản lý và theo dõi văn bản - Lê Minh Hoàng'
Supports unified SQLite database with WAL mode, FTS/LIKE search,
document tracking, tasks/deadlines, portal scraper accounts, and folder monitoring.
"""

import sqlite3
import os
import sys
import json
import re
from datetime import datetime

# Resolve application directory
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
    ROOT_DIR = APP_DIR
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(APP_DIR)

DATA_DIR = os.path.join(ROOT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_FILE = os.path.join(DATA_DIR, "database.db")

def parse_do_mat(raw_so_ky_hieu):
    """
    Parses classification level (Độ mật) from document symbol:
    A: A - Tuyệt mật
    B: B - Tối mật
    C: C - Mật
    No prefix: Không mật
    Returns: (do_mat, clean_so_ky_hieu)
    """
    if not raw_so_ky_hieu:
        return "Không mật", ""
    raw = str(raw_so_ky_hieu).strip()
    if '\n' in raw:
        lines = [l.strip() for l in raw.split('\n') if l.strip()]
        if len(lines) >= 2 and lines[0].upper() in ['A', 'B', 'C']:
            raw = f"{lines[0]} {lines[1]}"
        elif lines:
            raw = " ".join(lines)

    m = re.match(r"^([ABCabc])[-.\s]?(\d+.*)$", raw)
    if m:
        code = m.group(1).upper()
        clean = m.group(2)
        mapping = {
            "A": "A - Tuyệt mật",
            "B": "B - Tối mật",
            "C": "C - Mật"
        }
        return mapping.get(code, f"{code} - Mật"), clean
    return "Không mật", raw

DEFAULT_ACCOUNTS = [
    ("vanthu", "12345678", "Văn thư CATP", 1),
    ("vanthu.pv01", "12345678", "Văn thư PV01", 1),
    ("vanthu.doi3.pv01", "12345678", "Văn thư Đội 3 PV01", 1),
    ("tranhoangdo.catp", "12345678", "Trần Hoàng Độ - CATP", 1),
    ("nguyenhoangxinh.pv01", "12345678", "Nguyễn Hoàng Xinh - PV01", 1),
    ("leminhhoang.doi3.pv01", "12345678", "Lê Minh Hoàng - Đội 3 PV01", 1),
]

# =========================================================================
# TÀI KHOẢN NGƯỜI DÙNG PHẦN MỀM (PHÂN QUYỀN SỬ DỤNG: MINHHOANG / ADMIN)
# =========================================================================
APP_USERS = {
    "minhhoang": {
        "username": "minhhoang",
        "password": "Hoang@1992",
        "full_name": "Lê Minh Hoàng",
        "role": "full",
        "description": "Toàn quyền quản trị hệ thống"
    },
    "admin": {
        "username": "admin",
        "password": "12345678",
        "full_name": "Khách (Admin)",
        "role": "guest",
        "description": "Tài khoản khách (Quản lý văn bản & Theo dõi nhắc việc)"
    }
}


def verify_app_user(username, password):
    """Xác thực tài khoản người dùng trong phần mềm."""
    u = (username or "").strip().lower()
    p = (password or "").strip()
    if u in APP_USERS and APP_USERS[u]["password"] == p:
        info = dict(APP_USERS[u])
        info.pop("password", None)
        return info
    return None


DEFAULT_SETTINGS = {
    "app_title": "Quản lý và theo dõi văn bản - Lê Minh Hoàng",
    "url_login": "https://vbdh.cantho.bca",
    "url_document": "https://vbdh.cantho.bca/#/document/van-ban-don-vi/van-ban-den/xu-ly/0/0",
    "xpath_username": "/html/body/app-root/div/app-blank-layout/app-login/div/div/div/div[2]/div/nz-input-group[1]/input",
    "xpath_password": "/html/body/app-root/div/app-blank-layout/app-login/div/div/div/div[2]/div/nz-input-group[2]/input",
    "xpath_tab": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[4]/button/div",
    "headless": "false",
    "retry_count": "5",
    "auto_sync_enabled": "false",
    "auto_sync_time": "07:30,11:30,17:00",
    "stop_on_duplicates": "true",
    "max_pages": "50",
    "lan_port": "5000"
}


def get_connection(db_path=DB_FILE):
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA cache_size=-8000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conn.execute("PRAGMA mmap_size=30000000;")
    except Exception:
        pass
    return conn


def init_db(db_path=DB_FILE):
    """Khởi tạo toàn bộ bảng CSDL và di trú dữ liệu tự động."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    # Bảng van_ban thống nhất
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS van_ban (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        so_den TEXT,
        so_di TEXT,
        so_ky_hieu_vb TEXT,
        do_mat TEXT DEFAULT 'Không mật',
        loai_vb TEXT DEFAULT 'Công văn',
        phan_loai TEXT DEFAULT 'Văn bản Đến',
        cap_van_ban TEXT DEFAULT 'Văn bản đơn vị',
        sub_tab TEXT DEFAULT 'tiep_nhan',
        don_vi_gui TEXT,
        trich_yeu TEXT,
        phuong_an_de_xuat TEXT,
        ngay_ban_hanh TEXT,
        ngay_nhan_vb TEXT,
        ngay_han TEXT,
        han_xu_ly TEXT DEFAULT 'Không hạn',
        nguoi_ky TEXT,
        don_vi_thuc_hien TEXT,
        trang_thai_vb TEXT DEFAULT 'Đang xử lý',
        trang_thai_xu_ly TEXT DEFAULT 'Chưa thực hiện',
        y_kien_chi_dao TEXT,
        ket_qua TEXT,
        lien_ket TEXT,
        file_path TEXT,
        file_du_thao TEXT,
        file_phat_hanh TEXT,
        accounts TEXT,
        raw_content TEXT,
        nguon TEXT DEFAULT '',
        co_thoi_han INTEGER DEFAULT 0,
        created_at TEXT,
        updated_at TEXT
    )
    """)

    # Indices
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_so_den ON van_ban(so_den)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_so_di ON van_ban(so_di)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_ky_hieu ON van_ban(so_ky_hieu_vb)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_phan_loai ON van_ban(phan_loai)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_cap_vb ON van_ban(cap_van_ban)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_sub_tab ON van_ban(sub_tab)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_ngay_nhan ON van_ban(ngay_nhan_vb)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_trang_thai ON van_ban(trang_thai_vb)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_trang_thai_xl ON van_ban(trang_thai_xu_ly)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_do_mat ON van_ban(do_mat)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_accounts ON van_ban(accounts)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_nguon_acc ON van_ban(nguon, accounts)")

    # Migration cột nguon nếu bảng đã tồn tại từ trước
    try:
        cursor.execute("ALTER TABLE van_ban ADD COLUMN nguon TEXT DEFAULT ''")
    except Exception:
        pass
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_nguon ON van_ban(nguon)")

    # Migration cột co_thoi_han nếu bảng đã tồn tại từ trước
    try:
        cursor.execute("ALTER TABLE van_ban ADD COLUMN co_thoi_han INTEGER DEFAULT 0")
    except Exception:
        pass
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_vb_co_thoi_han ON van_ban(co_thoi_han)")

    # Tự động đồng bộ cờ có thời hạn cho các văn bản đã có hạn
    cursor.execute("""
        UPDATE van_ban
        SET co_thoi_han = 1
        WHERE (co_thoi_han IS NULL OR co_thoi_han = 0)
          AND ((han_xu_ly IS NOT NULL AND han_xu_ly != '' AND han_xu_ly != 'Không hạn')
               OR (ngay_han IS NOT NULL AND ngay_han != ''))
    """)

    # Tự động gán nguồn dữ liệu lịch sử: có account -> 'web', không account -> 'file'
    cursor.execute("""
        UPDATE van_ban
        SET nguon = 'web'
        WHERE (nguon IS NULL OR nguon = '')
          AND (accounts IS NOT NULL AND accounts != '')
    """)
    cursor.execute("""
        UPDATE van_ban
        SET nguon = 'file'
        WHERE (nguon IS NULL OR nguon = '')
          AND (accounts IS NULL OR accounts = '')
    """)

    # Bảng Thư mục theo dõi tự động
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS thu_muc_quet (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT UNIQUE
    )
    """)

    # Bảng Tài khoản Portal
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        full_name TEXT,
        enabled INTEGER DEFAULT 1,
        created_at TEXT,
        last_sync_at TEXT,
        last_status TEXT
    )
    """)

    # Bảng Lịch sử Đồng bộ
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sync_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_time TEXT NOT NULL,
        account TEXT,
        status TEXT,
        new_count INTEGER DEFAULT 0,
        updated_count INTEGER DEFAULT 0,
        skipped_count INTEGER DEFAULT 0,
        message TEXT
    )
    """)

    # Bảng Thiết lập Cài đặt
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)

    # Cài đặt mặc định nếu chưa có
    for k, v in DEFAULT_SETTINGS.items():
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    # Tài khoản mặc định nếu chưa có
    for username, pwd, name, en in DEFAULT_ACCOUNTS:
        cursor.execute("""
        INSERT OR IGNORE INTO accounts (username, password, full_name, enabled, created_at)
        VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
        """, (username, pwd, name, en))

    # Bảng Tài khoản Người dùng Ứng dụng (minhhoang / admin)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        full_name TEXT,
        role TEXT NOT NULL,
        created_at TEXT
    )
    """)
    for uname, udata in APP_USERS.items():
        cursor.execute("""
            INSERT INTO app_users (username, password, full_name, role, created_at)
            VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(username) DO UPDATE SET
            password = excluded.password,
            full_name = excluded.full_name,
            role = excluded.role
        """, (uname, udata["password"], udata["full_name"], udata["role"]))

    # Xóa bỏ tài khoản không còn sử dụng theo yêu cầu
    cursor.execute("DELETE FROM accounts WHERE username = 'thaihangni.doi3.pv01'")

    # Bảng Theo dõi và quản lý tiến độ thực hiện chỉ đạo (Khớp 100% Google Sheet)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS theo_doi_chi_dao (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        stt INTEGER DEFAULT 0,
        noi_dung_chi_dao TEXT NOT NULL,
        van_ban_chi_dao TEXT,
        vb_chi_dao_id INTEGER,
        don_vi_duoc_giao TEXT,
        thoi_han TEXT,
        chu_ky TEXT DEFAULT '1 Lần',
        tien_do TEXT DEFAULT 'Chưa thực hiện',
        vb_thuc_hien TEXT,
        vb_thuc_hien_id INTEGER,
        trang_thai TEXT DEFAULT 'Trong hạn',
        ghi_chu TEXT,
        created_at TEXT,
        updated_at TEXT
    )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdcd_vb ON theo_doi_chi_dao(van_ban_chi_dao)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdcd_don_vi ON theo_doi_chi_dao(don_vi_duoc_giao)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdcd_tien_do ON theo_doi_chi_dao(tien_do)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdcd_trang_thai ON theo_doi_chi_dao(trang_thai)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdcd_thoi_han ON theo_doi_chi_dao(thoi_han)")

    cursor.execute("SELECT COUNT(*) FROM theo_doi_chi_dao")
    if cursor.fetchone()[0] == 0:
        _seed_initial_theo_doi_chi_dao(cursor)

    # Bảng Thẩm định văn bản (Phân hệ mới quản lý các văn bản phòng nghiệp vụ gửi thẩm định nhiều vòng)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tham_dinh_van_ban (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ma_ho_so TEXT UNIQUE,
        ten_van_ban TEXT NOT NULL,
        don_vi_gui TEXT,
        nguon_van_ban TEXT DEFAULT 'file',
        vb_nguon_id INTEGER,
        so_ky_hieu_nguon TEXT,
        file_nguon TEXT,
        loai_file_nguon TEXT,
        ngay_gui_lan_dau TEXT,
        so_lan_tham_dinh INTEGER DEFAULT 1,
        trang_thai TEXT DEFAULT 'Đang thẩm định lần 1',
        chuyen_vien_thu_ly TEXT,
        han_tham_dinh TEXT,
        y_kien_tham_dinh TEXT,
        lich_su_tham_dinh TEXT DEFAULT '[]',
        so_van_ban_chinh_thuc TEXT,
        ngay_ban_hanh_chinh_thuc TEXT,
        file_chinh_thuc TEXT,
        ghi_chu TEXT,
        created_at TEXT,
        updated_at TEXT
    )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdvb_ma ON tham_dinh_van_ban(ma_ho_so)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdvb_dv ON tham_dinh_van_ban(don_vi_gui)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdvb_tt ON tham_dinh_van_ban(trang_thai)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdvb_nguon ON tham_dinh_van_ban(vb_nguon_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tdvb_so_cth ON tham_dinh_van_ban(so_van_ban_chinh_thuc)")

    # Dữ liệu mẫu khởi tạo cho thẩm định nếu bảng rỗng
    cursor.execute("SELECT COUNT(*) FROM tham_dinh_van_ban")
    if cursor.fetchone()[0] == 0:
        _seed_initial_tham_dinh(cursor)

    conn.commit()

    # --- TỰ ĐỘNG DI TRÚ DỮ LIỆU TỪ 2 DATABASE CŨ NẾU CHƯA DI TRÚ ---
    cursor.execute("SELECT COUNT(*) FROM van_ban")
    cnt = cursor.fetchone()[0]
    if cnt == 0:
        _auto_migrate_legacy_data(conn)

    conn.close()


def _auto_migrate_legacy_data(conn):
    """Di trú dữ liệu an toàn từ vbdh_data.db và database_vanban.db."""
    cursor = conn.cursor()
    parent_dir = os.path.dirname(ROOT_DIR)
    
    # 1. Di trú từ vbdh_data.db (quanlyvanbandieuhanh)
    vbdh_db = os.path.join(parent_dir, "quanlyvanbandieuhanh", "vbdh_data.db")
    if os.path.exists(vbdh_db):
        try:
            old_conn = sqlite3.connect(vbdh_db)
            old_conn.row_factory = sqlite3.Row
            rows = old_conn.execute("SELECT * FROM van_ban").fetchall()
            print(f"[*] Đang di trú {len(rows)} văn bản từ quanlyvanbandieuhanh...")
            for r in rows:
                item = dict(r)
                so_den = item.get('so_den') or ''
                so_ky_hieu = item.get('so_ky_hieu_vb') or ''
                do_mat = item.get('do_mat') or 'Không mật'
                don_vi_gui = item.get('don_vi_gui') or ''
                trich_yeu = item.get('trich_yeu') or ''
                phuong_an = item.get('phuong_an_de_xuat') or ''
                ngay_nhan = item.get('ngay_nhan_vb') or ''
                trang_thai_vb = item.get('trang_thai_vb') or 'Đang xử lý'
                accounts = item.get('accounts') or ''
                raw_content = item.get('raw_content') or ''
                created_at = item.get('created_at') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                updated_at = item.get('updated_at') or created_at

                cap_vb = "Văn bản Bộ" if any(x in don_vi_gui for x in ["Bộ Công an", "Cục", "Văn phòng Bộ"]) else "Văn bản đơn vị"
                trang_thai_xl = "Đã thực hiện" if trang_thai_vb == "Hoàn thành" else "Đang thực hiện"

                cursor.execute("""
                INSERT INTO van_ban (
                    so_den, so_ky_hieu_vb, do_mat, loai_vb, phan_loai, cap_van_ban, sub_tab,
                    don_vi_gui, trich_yeu, phuong_an_de_xuat, ngay_nhan_vb, trang_thai_vb,
                    trang_thai_xu_ly, accounts, raw_content, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    so_den, so_ky_hieu, do_mat, 'Công văn', 'Văn bản Đến', cap_vb, 'tiep_nhan',
                    don_vi_gui, trich_yeu, phuong_an, ngay_nhan, trang_thai_vb,
                    trang_thai_xl, accounts, raw_content, created_at, updated_at
                ))
            
            # Copy sync history
            hist_rows = old_conn.execute("SELECT * FROM sync_history").fetchall()
            for h in hist_rows:
                hd = dict(h)
                cursor.execute("""
                INSERT INTO sync_history (sync_time, account, status, new_count, updated_count, skipped_count, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (hd.get('sync_time'), hd.get('account'), hd.get('status'), hd.get('new_count', 0), hd.get('updated_count', 0), hd.get('skipped_count', 0), hd.get('message', '')))
            
            old_conn.close()
            conn.commit()
            print("[+] Di trú dữ liệu VBDH hoàn tất.")
        except Exception as e:
            print(f"[-] Lỗi khi di trú VBDH: {e}")

    # 2. Di trú từ database_vanban.db (Quanlythumuc/v4)
    qltm_db = os.path.join(parent_dir, "Quanlythumuc", "v4", "database_vanban.db")
    if os.path.exists(qltm_db):
        try:
            old_conn2 = sqlite3.connect(qltm_db)
            old_conn2.row_factory = sqlite3.Row
            rows2 = old_conn2.execute("SELECT * FROM vanban").fetchall()
            print(f"[*] Đang di trú {len(rows2)} văn bản từ Quanlythumuc/v4...")
            for r in rows2:
                item = dict(r)
                so_hieu = item.get('so_hieu') or ''
                do_mat, clean_so = parse_do_mat(so_hieu)
                phan_loai = item.get('loai') or 'Văn bản Đến'
                sub_tab = 'tiep_nhan' if phan_loai == 'Văn bản Đến' else ('da_ban_hanh' if phan_loai == 'Văn bản Đi' else 'cho_phan_loai')
                so_den = clean_so if phan_loai == 'Văn bản Đến' else ''
                so_di = clean_so if phan_loai == 'Văn bản Đi' else ''

                cursor.execute("""
                INSERT INTO van_ban (
                    so_den, so_di, so_ky_hieu_vb, do_mat, loai_vb, phan_loai, cap_van_ban, sub_tab,
                    don_vi_gui, don_vi_thuc_hien, trich_yeu, ngay_ban_hanh, ngay_han, han_xu_ly,
                    trang_thai_xu_ly, y_kien_chi_dao, ket_qua, lien_ket, file_path, file_du_thao,
                    file_phat_hanh, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
                """, (
                    so_den, so_di, clean_so, do_mat, item.get('loai_van_ban') or 'Công văn',
                    phan_loai, item.get('cap_van_ban') or 'Văn bản đơn vị', sub_tab,
                    item.get('don_vi') or '', item.get('don_vi_thuc_hien') or '',
                    item.get('trich_yeu') or '', item.get('ngay_ban_hanh') or '',
                    item.get('ngay_han') or '', item.get('chu_ky') or 'Không hạn',
                    item.get('trang_thai') or 'Chưa thực hiện', item.get('y_kien_chi_dao') or '',
                    item.get('ket_qua') or '', item.get('lien_quan') or '',
                    item.get('file_path') or '', item.get('file_du_thao') or '',
                    item.get('file_phat_hanh') or ''
                ))

            tm_rows = old_conn2.execute("SELECT path FROM thu_muc_quet").fetchall()
            for tm in tm_rows:
                cursor.execute("INSERT OR IGNORE INTO thu_muc_quet (path) VALUES (?)", (tm['path'],))

            old_conn2.close()
            conn.commit()
            print("[+] Di trú dữ liệu Quanlythumuc hoàn tất.")
        except Exception as e:
            print(f"[-] Lỗi khi di trú Quanlythumuc: {e}")


# =========================================================================
# CÁC HÀM TRUY VẤN VĂN BẢN (DOCUMENTS API)
# =========================================================================
def search_documents(
    query="",
    do_mat="",
    trang_thai_vb="",
    trang_thai_xu_ly="",
    phan_loai="",
    cap_van_ban="",
    sub_tab="",
    loai_vb="",
    don_vi_gui="",
    don_vi_thuc_hien="",
    account="",
    from_date="",
    to_date="",
    source_type="",
    co_thoi_han=None,
    include_undated=False,
    limit=100,
    offset=0,
    db_path=DB_FILE
):
    conn = get_connection(db_path)
    cursor = conn.cursor()

    sql = """
        SELECT id, so_den, so_di, so_ky_hieu_vb, do_mat, loai_vb, phan_loai, cap_van_ban, sub_tab,
               don_vi_gui, trich_yeu, phuong_an_de_xuat, ngay_ban_hanh, ngay_nhan_vb, ngay_han,
               han_xu_ly, nguoi_ky, don_vi_thuc_hien, trang_thai_vb, trang_thai_xu_ly,
               y_kien_chi_dao, ket_qua, lien_ket, file_path, file_du_thao, file_phat_hanh,
               accounts, raw_content, nguon, co_thoi_han, created_at, updated_at
        FROM van_ban
        WHERE 1=1
    """
    params = []

    # Phân định nguồn: Web VBDH vs File nội bộ (tận dụng tối đa index idx_vb_nguon_acc)
    if source_type:
        st = source_type.strip().lower()
        if st in ("web", "vbdh"):
            sql += " AND nguon = 'web'"
        elif st in ("file", "noibo", "noi_bo"):
            sql += " AND nguon = 'file'"

    if query and query.strip():
        q = f"%{query.strip()}%"
        sql += """ AND (
            so_den LIKE ? OR so_di LIKE ? OR so_ky_hieu_vb LIKE ? OR trich_yeu LIKE ?
            OR phuong_an_de_xuat LIKE ? OR don_vi_gui LIKE ? OR don_vi_thuc_hien LIKE ?
            OR nguoi_ky LIKE ? OR y_kien_chi_dao LIKE ? OR ket_qua LIKE ?
        )"""
        params.extend([q, q, q, q, q, q, q, q, q, q])

    if do_mat and "tất cả" not in do_mat.lower():
        sql += " AND do_mat = ?"
        params.append(do_mat)

    if trang_thai_vb and "tất cả" not in trang_thai_vb.lower():
        sql += " AND trang_thai_vb = ?"
        params.append(trang_thai_vb)

    if trang_thai_xu_ly and "tất cả" not in trang_thai_xu_ly.lower():
        sql += " AND trang_thai_xu_ly = ?"
        params.append(trang_thai_xu_ly)

    if phan_loai and "tất cả" not in phan_loai.lower():
        sql += " AND phan_loai = ?"
        params.append(phan_loai)

    if cap_van_ban and "tất cả" not in cap_van_ban.lower():
        sql += " AND cap_van_ban = ?"
        params.append(cap_van_ban)

    if sub_tab and "tất cả" not in sub_tab.lower() and sub_tab != "all":
        sql += " AND sub_tab = ?"
        params.append(sub_tab)

    if loai_vb and "tất cả" not in loai_vb.lower():
        sql += " AND loai_vb = ?"
        params.append(loai_vb)

    if don_vi_gui and "tất cả" not in don_vi_gui.lower():
        sql += " AND don_vi_gui = ?"
        params.append(don_vi_gui)

    if don_vi_thuc_hien and "tất cả" not in don_vi_thuc_hien.lower():
        sql += " AND don_vi_thuc_hien = ?"
        params.append(don_vi_thuc_hien)

    if co_thoi_han is not None and str(co_thoi_han).strip() != "":
        val_cth = 1 if str(co_thoi_han).strip().lower() in ("1", "true", "yes", "có") else 0
        sql += " AND (co_thoi_han = ? OR (? = 1 AND ((han_xu_ly IS NOT NULL AND han_xu_ly != '' AND han_xu_ly != 'Không hạn') OR (ngay_han IS NOT NULL AND ngay_han != ''))))"
        params.extend([val_cth, val_cth])

    if account and "tất cả" not in account.lower():
        acc_target = account.replace("👤", "").split(" (")[0].strip()
        if acc_target:
            sql += " AND (',' || replace(ifnull(accounts, ''), ' ', '') || ',') LIKE ?"
            params.append(f"%,{acc_target},%")

    # Xử lý chuẩn hóa ngày tháng so sánh được cả DD/MM/YYYY và YYYY-MM-DD
    def _sql_d(col):
        return f"""(CASE 
            WHEN {col} LIKE '__/__/____%' THEN substr({col}, 7, 4) || '-' || substr({col}, 4, 2) || '-' || substr({col}, 1, 2)
            WHEN {col} LIKE '____-__-__%' THEN substr({col}, 1, 10)
            ELSE ''
        END)"""

    d_nhan = _sql_d("ngay_nhan_vb")
    d_ban = _sql_d("ngay_ban_hanh")

    if from_date and to_date:
        cond = f"(({d_nhan} >= ? AND {d_nhan} <= ? AND ngay_nhan_vb IS NOT NULL AND ngay_nhan_vb != '') OR ({d_ban} >= ? AND {d_ban} <= ? AND ngay_ban_hanh IS NOT NULL AND ngay_ban_hanh != ''))"
        date_p = [from_date, to_date, from_date, to_date]
        if include_undated:
            sql += f" AND ({cond} OR ((ngay_nhan_vb IS NULL OR ngay_nhan_vb = '') AND (ngay_ban_hanh IS NULL OR ngay_ban_hanh = '')))"
        else:
            sql += f" AND {cond}"
        params.extend(date_p)
    elif from_date:
        cond = f"(({d_nhan} >= ? AND ngay_nhan_vb IS NOT NULL AND ngay_nhan_vb != '') OR ({d_ban} >= ? AND ngay_ban_hanh IS NOT NULL AND ngay_ban_hanh != ''))"
        date_p = [from_date, from_date]
        if include_undated:
            sql += f" AND ({cond} OR ((ngay_nhan_vb IS NULL OR ngay_nhan_vb = '') AND (ngay_ban_hanh IS NULL OR ngay_ban_hanh = '')))"
        else:
            sql += f" AND {cond}"
        params.extend(date_p)
    elif to_date:
        cond = f"(({d_nhan} <= ? AND ngay_nhan_vb IS NOT NULL AND ngay_nhan_vb != '') OR ({d_ban} <= ? AND ngay_ban_hanh IS NOT NULL AND ngay_ban_hanh != ''))"
        date_p = [to_date, to_date]
        if include_undated:
            sql += f" AND ({cond} OR ((ngay_nhan_vb IS NULL OR ngay_nhan_vb = '') AND (ngay_ban_hanh IS NULL OR ngay_ban_hanh = '')))"
        else:
            sql += f" AND {cond}"
        params.extend(date_p)

    sql += " ORDER BY id DESC"

    count_sql = f"SELECT COUNT(*) FROM ({sql})"
    cursor.execute(count_sql, params)
    total_count = cursor.fetchone()[0]

    if limit is not None and limit > 0:
        sql += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    
    results = [dict(r) for r in rows]
    conn.close()
    return results, total_count


# Bí danh tương thích cho tìm kiếm văn bản
get_documents = search_documents


def get_document_by_id(doc_id, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM van_ban WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_document(doc, account_used=None, db_path=DB_FILE):
    """
    Hàm upsert thông minh tương thích cả Scraper và Form CRUD.
    Trả về ('NEW', id), ('UPDATED', id) hoặc ('SKIPPED', id).
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    doc_id = doc.get("id")
    so_den = (doc.get("so_den") or "").strip()
    if '\n' in so_den:
        so_den = so_den.split('\n')[0].strip()

    so_di = (doc.get("so_di") or "").strip()
    raw_ky_hieu = (doc.get("so_ky_hieu_vb") or doc.get("so_hieu") or "").strip()

    if doc.get("do_mat"):
        do_mat = doc["do_mat"].strip()
        so_ky_hieu = raw_ky_hieu
    else:
        do_mat, so_ky_hieu = parse_do_mat(raw_ky_hieu)

    don_vi_gui = (doc.get("don_vi_gui") or doc.get("don_vi") or "").strip()
    trich_yeu = (doc.get("trich_yeu") or "").strip()
    phuong_an = (doc.get("phuong_an_de_xuat") or "").strip()
    ngay_nhan = (doc.get("ngay_nhan_vb") or "").strip()
    ngay_bh = (doc.get("ngay_ban_hanh") or "").strip()
    ngay_han = (doc.get("ngay_han") or "").strip()
    han_xu_ly = (doc.get("han_xu_ly") or doc.get("chu_ky") or "Không hạn").strip()
    nguoi_ky = (doc.get("nguoi_ky") or "").strip()
    don_vi_th = (doc.get("don_vi_thuc_hien") or "").strip()
    trang_thai = (doc.get("trang_thai_vb") or "Đang xử lý").strip()
    trang_thai_xl = (doc.get("trang_thai_xu_ly") or doc.get("trang_thai") or "Chưa thực hiện").strip()
    y_kien = (doc.get("y_kien_chi_dao") or "").strip()
    ket_qua = (doc.get("ket_qua") or "").strip()
    lien_ket = (doc.get("lien_ket") or doc.get("lien_quan") or "").strip()
    f_path = (doc.get("file_path") or "").strip()
    f_du_thao = (doc.get("file_du_thao") or "").strip()
    f_phat_hanh = (doc.get("file_phat_hanh") or "").strip()
    phan_loai = (doc.get("phan_loai") or doc.get("loai") or "Văn bản Đến").strip()
    cap_vb = (doc.get("cap_van_ban") or "Văn bản đơn vị").strip()
    sub_tab = (doc.get("sub_tab") or ("tiep_nhan" if phan_loai == "Văn bản Đến" else "da_ban_hanh")).strip()
    loai_vb = (doc.get("loai_vb") or doc.get("loai_van_ban") or "Công văn").strip()
    raw = doc.get("raw_content", "")
    explicit_nguon = (doc.get("nguon") or "").strip()
    nguon = explicit_nguon if explicit_nguon else ("web" if (account_used or doc.get("accounts")) else "file")

    co_thoi_han_input = doc.get("co_thoi_han")
    if co_thoi_han_input is not None and str(co_thoi_han_input).strip() != "":
        co_thoi_han = 1 if str(co_thoi_han_input).strip().lower() in ("1", "true", "yes", "có") else 0
    else:
        co_thoi_han = 1 if (han_xu_ly != "Không hạn" or bool(ngay_han)) else 0

    if doc_id:
        # Cập nhật theo ID
        cursor.execute("""
            UPDATE van_ban SET
                so_den = ?,
                so_di = ?,
                so_ky_hieu_vb = ?,
                do_mat = ?,
                loai_vb = ?,
                phan_loai = ?,
                cap_van_ban = ?,
                sub_tab = ?,
                don_vi_gui = ?,
                don_vi_thuc_hien = ?,
                trich_yeu = ?,
                phuong_an_de_xuat = ?,
                ngay_ban_hanh = ?,
                ngay_nhan_vb = ?,
                ngay_han = ?,
                han_xu_ly = ?,
                nguoi_ky = ?,
                trang_thai_vb = ?,
                trang_thai_xu_ly = ?,
                y_kien_chi_dao = ?,
                ket_qua = ?,
                lien_ket = ?,
                file_path = ?,
                file_du_thao = ?,
                file_phat_hanh = ?,
                accounts = COALESCE(NULLIF(?, ''), accounts),
                raw_content = COALESCE(NULLIF(?, ''), raw_content),
                nguon = COALESCE(NULLIF(?, ''), nguon),
                co_thoi_han = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            so_den, so_di, so_ky_hieu, do_mat, loai_vb, phan_loai, cap_vb, sub_tab,
            don_vi_gui, don_vi_th, trich_yeu, phuong_an, ngay_bh, ngay_nhan, ngay_han,
            han_xu_ly, nguoi_ky, trang_thai, trang_thai_xl, y_kien, ket_qua, lien_ket,
            f_path, f_du_thao, f_phat_hanh, account_used, raw, nguon, co_thoi_han, now_str, doc_id
        ))
        conn.commit()
        conn.close()
        return ("UPDATED", doc_id)

    # Nếu không truyền doc_id: tìm bản ghi trùng lặp
    row = None
    if so_den:
        if so_ky_hieu:
            cursor.execute("""
                SELECT id, accounts, trang_thai_vb, phuong_an_de_xuat, do_mat 
                FROM van_ban 
                WHERE so_den = ? AND (so_ky_hieu_vb = ? OR so_ky_hieu_vb = ?)
            """, (so_den, so_ky_hieu, raw_ky_hieu))
            row = cursor.fetchone()
        if not row and trich_yeu:
            cursor.execute("""
                SELECT id, accounts, trang_thai_vb, phuong_an_de_xuat, do_mat 
                FROM van_ban 
                WHERE so_den = ? AND trich_yeu = ?
            """, (so_den, trich_yeu))
            row = cursor.fetchone()
    elif so_di and so_ky_hieu:
        cursor.execute("SELECT id, accounts, trang_thai_vb, phuong_an_de_xuat, do_mat FROM van_ban WHERE so_di = ? AND so_ky_hieu_vb = ?", (so_di, so_ky_hieu))
        row = cursor.fetchone()
    elif so_ky_hieu:
        cursor.execute("""
            SELECT id, accounts, trang_thai_vb, phuong_an_de_xuat, do_mat 
            FROM van_ban 
            WHERE (so_den IS NULL OR so_den = '') AND (so_ky_hieu_vb = ? OR so_ky_hieu_vb = ?)
        """, (so_ky_hieu, raw_ky_hieu))
        row = cursor.fetchone()

    if row is None:
        accounts_str = account_used if account_used else (doc.get("accounts") or "")
        cursor.execute("""
            INSERT INTO van_ban (
                so_den, so_di, so_ky_hieu_vb, do_mat, loai_vb, phan_loai, cap_van_ban, sub_tab,
                don_vi_gui, don_vi_thuc_hien, trich_yeu, phuong_an_de_xuat, ngay_ban_hanh,
                ngay_nhan_vb, ngay_han, han_xu_ly, nguoi_ky, trang_thai_vb, trang_thai_xu_ly,
                y_kien_chi_dao, ket_qua, lien_ket, file_path, file_du_thao, file_phat_hanh,
                accounts, raw_content, nguon, co_thoi_han, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            so_den, so_di, so_ky_hieu, do_mat, loai_vb, phan_loai, cap_vb, sub_tab,
            don_vi_gui, don_vi_th, trich_yeu, phuong_an, ngay_bh,
            ngay_nhan, ngay_han, han_xu_ly, nguoi_ky, trang_thai, trang_thai_xl,
            y_kien, ket_qua, lien_ket, f_path, f_du_thao, f_phat_hanh,
            accounts_str, raw, nguon, co_thoi_han, now_str, now_str
        ))
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return ("NEW", new_id)
    else:
        exist_id = row["id"]
        existing_accs = [a.strip() for a in (row["accounts"] or "").split(",") if a.strip()]
        existing_status = row["trang_thai_vb"] or ""
        existing_pa = row["phuong_an_de_xuat"] or ""
        existing_domat = row["do_mat"] or ""

        changed = False
        if account_used and account_used not in existing_accs:
            existing_accs.append(account_used)
            changed = True
        new_accs_str = ", ".join(existing_accs)

        if do_mat and do_mat != existing_domat and existing_domat == "Không mật":
            changed = True
        if trang_thai and trang_thai != existing_status:
            changed = True
        if phuong_an and phuong_an != existing_pa and len(phuong_an) > len(existing_pa):
            changed = True
        if co_thoi_han_input is not None:
            changed = True

        if changed:
            cursor.execute("""
                UPDATE van_ban SET
                    accounts = ?,
                    do_mat = COALESCE(NULLIF(?, ''), do_mat),
                    so_ky_hieu_vb = ?,
                    trang_thai_vb = COALESCE(NULLIF(?, ''), trang_thai_vb),
                    phuong_an_de_xuat = COALESCE(NULLIF(?, ''), phuong_an_de_xuat),
                    co_thoi_han = CASE WHEN ? IS NOT NULL THEN ? ELSE co_thoi_han END,
                    nguon = COALESCE(NULLIF(?, ''), nguon),
                    updated_at = ?
                WHERE id = ?
            """, (new_accs_str, do_mat, so_ky_hieu, trang_thai, phuong_an, co_thoi_han_input, co_thoi_han, nguon, now_str, exist_id))
            conn.commit()
            conn.close()
            return ("UPDATED", exist_id)
        else:
            conn.close()
            return ("SKIPPED", exist_id)


def is_document_in_account(doc_or_so_den, account, db_path=DB_FILE):
    """
    Kiểm tra văn bản đã tồn tại trong CSDL và đã được liên kết với cùng tên tài khoản account hay chưa.
    Hỗ trợ đối chiếu chuẩn xác theo Số đến + Số ký hiệu + Số đi + Trích yếu.
    """
    if not account:
        return False
    acc_clean = account.strip().lower()

    if isinstance(doc_or_so_den, dict):
        so_den = (doc_or_so_den.get("so_den") or "").strip()
        if '\n' in so_den:
            so_den = so_den.split('\n')[0].strip()
        so_di = (doc_or_so_den.get("so_di") or "").strip()
        raw_ky_hieu = (doc_or_so_den.get("so_ky_hieu_vb") or doc_or_so_den.get("so_hieu") or "").strip()
        if doc_or_so_den.get("do_mat"):
            so_ky_hieu = raw_ky_hieu
        else:
            _, so_ky_hieu = parse_do_mat(raw_ky_hieu)
        trich_yeu = (doc_or_so_den.get("trich_yeu") or "").strip()
    else:
        so_den = str(doc_or_so_den).strip()
        so_di = ""
        so_ky_hieu = ""
        raw_ky_hieu = ""
        trich_yeu = ""

    conn = get_connection(db_path)
    cursor = conn.cursor()
    row = None

    if so_den:
        if so_ky_hieu:
            cursor.execute("""
                SELECT accounts FROM van_ban 
                WHERE so_den = ? AND (so_ky_hieu_vb = ? OR so_ky_hieu_vb = ?)
            """, (so_den, so_ky_hieu, raw_ky_hieu))
            row = cursor.fetchone()
        if not row and trich_yeu:
            cursor.execute("SELECT accounts FROM van_ban WHERE so_den = ? AND trich_yeu = ?", (so_den, trich_yeu))
            row = cursor.fetchone()
        if not row:
            cursor.execute("SELECT accounts FROM van_ban WHERE so_den = ?", (so_den,))
            row = cursor.fetchone()
    elif so_di and so_ky_hieu:
        cursor.execute("SELECT accounts FROM van_ban WHERE so_di = ? AND so_ky_hieu_vb = ?", (so_di, so_ky_hieu))
        row = cursor.fetchone()
    elif so_ky_hieu:
        cursor.execute("""
            SELECT accounts FROM van_ban 
            WHERE (so_den IS NULL OR so_den = '') AND (so_ky_hieu_vb = ? OR so_ky_hieu_vb = ?)
        """, (so_ky_hieu, raw_ky_hieu))
        row = cursor.fetchone()

    conn.close()
    if row and row['accounts']:
        accs = [a.strip().lower() for a in row['accounts'].split(',') if a.strip()]
        return acc_clean in accs
    return False


def delete_document(doc_id, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM van_ban WHERE id = ?", (doc_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def delete_documents(doc_ids, db_path=DB_FILE):
    """Xóa hàng loạt nhiều văn bản trong một giao dịch CSDL duy nhất."""
    if not doc_ids:
        return 0
    conn = get_connection(db_path)
    cursor = conn.cursor()
    placeholders = ",".join("?" for _ in doc_ids)
    cursor.execute(f"DELETE FROM van_ban WHERE id IN ({placeholders})", tuple(doc_ids))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted


def count_documents(db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM van_ban")
    total = cursor.fetchone()[0]
    conn.close()
    return total


# =========================================================================
# THỐNG KÊ & BÁO CÁO TIẾN ĐỘ (STATISTICS)
# =========================================================================
def get_statistics(source_type="", account="", db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()

    conditions = []
    st = source_type.strip().lower() if source_type else ""
    if st in ("web", "vbdh"):
        conditions.append("nguon = 'web'")
    elif st in ("file", "noibo", "noi_bo"):
        conditions.append("nguon = 'file'")

    if account and "tất cả" not in account.lower():
        acc_clean = account.replace("👤", "").split(" (")[0].strip()
        if acc_clean:
            conditions.append(f"(',' || replace(ifnull(accounts, ''), ' ', '') || ',') LIKE '%,{acc_clean},%'")

    s_filter = " AND ".join(conditions) if conditions else ""

    def _apply_filter(base_sql):
        if not s_filter:
            return base_sql
        if "WHERE" in base_sql.upper():
            return base_sql.replace("WHERE", f"WHERE {s_filter} AND", 1)
        if "GROUP BY" in base_sql.upper():
            parts = base_sql.split("GROUP BY", 1)
            return f"{parts[0]} WHERE {s_filter} GROUP BY{parts[1]}"
        return f"{base_sql} WHERE {s_filter}"

    cursor.execute(_apply_filter("SELECT COUNT(*) FROM van_ban"))
    total = cursor.fetchone()[0]

    # Độ mật
    cursor.execute(_apply_filter("SELECT do_mat, COUNT(*) FROM van_ban GROUP BY do_mat"))
    do_mat_counts = {r[0]: r[1] for r in cursor.fetchall()}

    # Trạng thái văn bản
    cursor.execute(_apply_filter("SELECT trang_thai_vb, COUNT(*) FROM van_ban GROUP BY trang_thai_vb"))
    status_counts = {r[0]: r[1] for r in cursor.fetchall()}

    # Phân loại (Đến, Đi, Chưa phân loại)
    cursor.execute(_apply_filter("SELECT phan_loai, COUNT(*) FROM van_ban GROUP BY phan_loai"))
    phan_loai_counts = {r[0]: r[1] for r in cursor.fetchall()}

    # Tiến độ nhắc việc
    cursor.execute(_apply_filter("SELECT trang_thai_xu_ly, COUNT(*) FROM van_ban GROUP BY trang_thai_xu_ly"))
    progress_counts = {r[0]: r[1] for r in cursor.fetchall()}

    # Quá hạn / Trong hạn
    today_str = datetime.now().strftime("%Y-%m-%d")
    cursor.execute(_apply_filter(f"""
    SELECT COUNT(*) FROM van_ban
    WHERE ngay_han IS NOT NULL AND ngay_han != '' AND ngay_han < '{today_str}' AND trang_thai_xu_ly != 'Đã thực hiện'
    """))
    qua_han = cursor.fetchone()[0]

    cursor.execute(_apply_filter(f"""
    SELECT COUNT(*) FROM van_ban
    WHERE ngay_han IS NOT NULL AND ngay_han != '' AND ngay_han >= '{today_str}' AND trang_thai_xu_ly != 'Đã thực hiện'
    """))
    trong_han = cursor.fetchone()[0]

    # Có thời hạn
    cursor.execute(_apply_filter("""
    SELECT COUNT(*) FROM van_ban
    WHERE (co_thoi_han = 1
       OR (han_xu_ly IS NOT NULL AND han_xu_ly != '' AND han_xu_ly != 'Không hạn')
       OR (ngay_han IS NOT NULL AND ngay_han != ''))
    """))
    co_thoi_han_count = cursor.fetchone()[0]

    cursor.execute(_apply_filter("""
    SELECT don_vi_gui, COUNT(*) as cnt FROM van_ban
    WHERE don_vi_gui IS NOT NULL AND don_vi_gui != ''
    GROUP BY don_vi_gui
    ORDER BY cnt DESC
    LIMIT 10
    """))
    top_senders = [{"name": r[0], "count": r[1]} for r in cursor.fetchall()]

    # Thống kê chi tiết theo từng tài khoản
    cursor.execute("""
        SELECT a.username, a.full_name, a.enabled, a.last_sync_at, a.last_status,
               (SELECT COUNT(*) FROM van_ban v WHERE (',' || replace(ifnull(v.accounts, ''), ' ', '') || ',') LIKE ('%,' || a.username || ',%')) as doc_count
        FROM accounts a
        ORDER BY a.id ASC
    """)
    accounts_stats = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return {
        "total": total,
        "do_mat": do_mat_counts,
        "status": status_counts,
        "phan_loai": phan_loai_counts,
        "progress": progress_counts,
        "qua_han": qua_han,
        "trong_han": trong_han,
        "co_thoi_han": co_thoi_han_count,
        "top_senders": top_senders,
        "by_account": accounts_stats
    }


def get_distinct_values(column_name, db_path=DB_FILE):
    allowed = ["do_mat", "trang_thai_vb", "trang_thai_xu_ly", "phan_loai", "cap_van_ban", "loai_vb", "don_vi_gui", "don_vi_thuc_hien", "accounts"]
    if column_name not in allowed:
        return []
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(f"SELECT DISTINCT {column_name} FROM van_ban WHERE {column_name} IS NOT NULL AND {column_name} != '' ORDER BY {column_name}")
    vals = [r[0] for r in cursor.fetchall()]
    conn.close()
    return vals


# =========================================================================
# QUẢN LÝ THƯ MỤC QUÉT (FOLDER MONITORING)
# =========================================================================
def get_scan_folders(db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, path FROM thu_muc_quet ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_scan_folder(folder_path, db_path=DB_FILE):
    p = os.path.abspath(folder_path)
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO thu_muc_quet (path) VALUES (?)", (p,))
    conn.commit()
    conn.close()


def remove_scan_folder(folder_id, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM thu_muc_quet WHERE id = ?", (folder_id,))
    conn.commit()
    conn.close()


# =========================================================================
# TÀI KHOẢN PORTAL & CÀI ĐẶT
# =========================================================================
def get_all_accounts(include_doc_count=True, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    if include_doc_count:
        cursor.execute("""
            SELECT a.id, a.username, a.password, a.full_name, a.enabled, a.last_sync_at, a.last_status,
                   (SELECT COUNT(*) FROM van_ban v WHERE (',' || replace(ifnull(v.accounts, ''), ' ', '') || ',') LIKE ('%,' || a.username || ',%')) as doc_count
            FROM accounts a
            ORDER BY a.id ASC
        """)
    else:
        cursor.execute("SELECT id, username, password, full_name, enabled, last_sync_at, last_status FROM accounts ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_account(username, password, full_name="", enabled=1, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO accounts (username, password, full_name, enabled, created_at)
    VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
    ON CONFLICT(username) DO UPDATE SET
        password = excluded.password,
        full_name = excluded.full_name,
        enabled = excluded.enabled
    """, (username, password, full_name, enabled))
    conn.commit()
    conn.close()


def delete_account(account_id, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    conn.commit()
    conn.close()


def update_account_status(username, status, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE accounts SET
        last_sync_at = datetime('now', 'localtime'),
        last_status = ?
    WHERE username = ?
    """, (status, username))
    conn.commit()
    conn.close()


def get_all_settings(db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings")
    settings = {r['key']: r['value'] for r in cursor.fetchall()}
    conn.close()
    merged = dict(DEFAULT_SETTINGS)
    merged.update(settings)
    return merged


def save_setting(key, value, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO settings (key, value) VALUES (?, ?)
    ON CONFLICT(key) DO UPDATE SET value = excluded.value
    """, (key, str(value)))
    conn.commit()
    conn.close()


def log_sync_history(account, status, new_cnt=0, upd_cnt=0, skip_cnt=0, msg="", db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO sync_history (sync_time, account, status, new_count, updated_count, skipped_count, message)
    VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?)
    """, (account, status, new_cnt, upd_cnt, skip_cnt, msg))
    conn.commit()
    conn.close()


def get_sync_history(limit=50, db_path=DB_FILE):
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, sync_time, account, status, new_count, updated_count, skipped_count, message
    FROM sync_history
    ORDER BY id DESC
    LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def fix_misaligned_crawled_data(db_path=DB_FILE):
    """
    Sửa dữ liệu nếu có trường hợp văn bản bị lệch trường khi cào Selenium.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, so_den, so_ky_hieu_vb, trich_yeu FROM van_ban WHERE so_den LIKE '%/%' OR so_den LIKE 'CV%'")
    rows = cursor.fetchall()
    fixed = 0
    for r in rows:
        cursor.execute("UPDATE van_ban SET so_ky_hieu_vb = so_den, so_den = '' WHERE id = ?", (r['id'],))
        fixed += 1
    conn.commit()
    conn.close()
    return fixed


def vacuum_and_optimize(db_path=DB_FILE):
    """
    Tối ưu hóa dung lượng và hiệu năng CSDL:
    - Thu dọn các trang rác, giải phóng bộ nhớ (VACUUM)
    - Tối ưu hóa các bảng và chỉ mục (PRAGMA optimize)
    """
    try:
        conn = sqlite3.connect(db_path, timeout=30.0)
        conn.execute("VACUUM;")
        conn.execute("PRAGMA optimize;")
        conn.close()
        return True
    except Exception:
        return False


# =========================================================================
# QUẢN LÝ TIẾN ĐỘ THỰC HIỆN CHỈ ĐẠO (KHỚP 100% GOOGLE SHEET)
# =========================================================================

INITIAL_SHEET_TASKS = [
    {
        "stt": 0,
        "noi_dung_chi_dao": "xây dựng Kế hoạch khắc phục các hạn chế",
        "van_ban_chi_dao": "91/TB-PV01",
        "don_vi_duoc_giao": "Thuận Hòa",
        "thoi_han": "15/06/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Đã thực hiện",
        "vb_thuc_hien": "Kế hoạch số 60/KH-CAX ngày 15/6/2026 của Công an xã Thuận Hòa khắc phục hạn chế và kiến nghị, đề xuất của Đoàn kiểm tra công tác Công an 5 tháng đầu năm 2026 đối với Công an xã Thuận Hòa",
        "trang_thai": "Hoàn thành",
        "ghi_chu": ""
    },
    {
        "stt": 1,
        "noi_dung_chi_dao": "báo cáo kết quả kiểm tra công tác TGTG, THAHS tại cộng đồng và HTTP, bảo vệ kho vật chứng",
        "van_ban_chi_dao": "85/TB-PV01",
        "don_vi_duoc_giao": "PC10",
        "thoi_han": "18/10/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": ""
    },
    {
        "stt": 2,
        "noi_dung_chi_dao": "Rà soát, cập nhật, bổ sung các văn bản ban hành theo Luật THAHS và THTGTG và CĐKNCT",
        "van_ban_chi_dao": "3935/CATP-PV01",
        "don_vi_duoc_giao": "PC10, Trại Tạm giam số 1, 2, 3",
        "thoi_han": "31/07/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": ""
    },
    {
        "stt": 3,
        "noi_dung_chi_dao": "1. xây dựng kế hoạch thực hiện tiêu chí 10.2 và 10.3 xây dựng nông thôn mới\n2. xây dựng kế hoạch chuyển hóa địa bàn trọng điểm phức tạp về ma túy từ loại II xuống loại III",
        "van_ban_chi_dao": "152/TB-PV01",
        "don_vi_duoc_giao": "Hồ Đắc Kiện",
        "thoi_han": "08/08/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Đang thực hiện",
        "vb_thuc_hien": "1. Công văn số 277/CAX ngày 07/8/2026 vv đôn đốc thực hiện nội dung tiêu chí an ninh, trật tự xây dựng nông thôn mới năm 2026",
        "trang_thai": "Trễ hạn",
        "ghi_chu": "2. chưa nhận được kế hoạch chuyển hóa địa bàn phức tạp về ma túy từ loại II xuống loại III"
    },
    {
        "stt": 4,
        "noi_dung_chi_dao": "Khắc phục 16 hạn chế K02 đã chỉ ra",
        "van_ban_chi_dao": "149/TB-PV01",
        "don_vi_duoc_giao": "PK02",
        "thoi_han": "15/08/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Đang thực hiện",
        "vb_thuc_hien": "Báo cáo số 404/BC-PK02-Đ1 ngày 06/8/2026 đã khắc phục được 07 còn 09 đang khắc phục",
        "trang_thai": "Trễ hạn",
        "ghi_chu": "chưa thấy báo cáo khắc phục các hạn chế còn lại"
    },
    {
        "stt": 5,
        "noi_dung_chi_dao": "Công an xã, phường phân công cán bộ chịu trách nhiệm rà soát, thống kê lập danh sách số đối tượng là người chấp hành án hình sự tại cộng đồng và tái hòa nhập cộng đồng thuộc diện quản lý báo cáo kết quả về Phòng PC10 tổng hợp, báo cáo đồng chí Phó Giám đốc Công an thành phố phụ trách",
        "van_ban_chi_dao": "85/TB-PV01",
        "don_vi_duoc_giao": "PC10",
        "thoi_han": "15/06/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": "Công văn 4323/CATP-PC10 ngày 07/8/2026 lại tham mưu giao PV01 tổng hợp"
    },
    {
        "stt": 7,
        "noi_dung_chi_dao": "Phòng PC10 phối hợp với Công an cấp xã định kỳ hằng tháng thống kê các vụ cưỡng chế thi hành án dân sự, báo cáo đồng chí Phó Giám đốc CATP phụ trách",
        "van_ban_chi_dao": "85/TB-PV01",
        "don_vi_duoc_giao": "PC10",
        "thoi_han": "Hằng tháng",
        "chu_ky": "Hằng tháng",
        "tien_do": "Đã thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Hoàn thành",
        "ghi_chu": "hiện tại PC10 và Công an xã, phường báo riêng từng vụ (mỗi đơn vị báo cáo riêng)"
    },
    {
        "stt": 8,
        "noi_dung_chi_dao": "- bảng phân công và gắn trách nhiệm đối với từng lãnh đạo, chỉ huy trong công tác chuyên môn và quản lý cán bộ, chiến sĩ\n- phân công thực hiện tiến độ và thời gian hoàn thành đối với từng chỉ tiêu;\n- phân công thực hiện các chỉ tiêu của Đề án 11;\n- Thống kê số lượng máy tính, tài khoản, USB Token",
        "van_ban_chi_dao": "149/TB-PV01",
        "don_vi_duoc_giao": "PK02",
        "thoi_han": "08/07/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Đã thực hiện",
        "vb_thuc_hien": "- Báo cáo số 404/BC-PK02-Đ1 ngày 06/8/2026 nội dung có bảng phân công thực hiện chỉ tiêu và đang thực hiện rà soát chỉ tiêu Đề án 11",
        "trang_thai": "Hoàn thành",
        "ghi_chu": ""
    },
    {
        "stt": 6,
        "noi_dung_chi_dao": "Long Bình, Nhơn Mỹ, Cờ Đỏ, Vĩnh Thuận Đông, Đông Thuận đạt dưới 75% tổng chỉ tiêu được giao, gửi bảng phân công cụ thể trong Ban Chỉ huy và các Tổ nghiệp vụ về PV01",
        "van_ban_chi_dao": "158/TB-PV01",
        "don_vi_duoc_giao": "Long Bình, Nhơn Mỹ, Cờ Đỏ, Vĩnh Thuận Đông, Đông Thuận",
        "thoi_han": "15/8/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": ""
    },
    {
        "stt": 7,
        "noi_dung_chi_dao": "Công an xã Trường Khánh đăng ký lịch làm việc với Phòng PC01 để giải quyết dứt điểm các hồ sơ truy nã, báo cáo kết quả về PV01",
        "van_ban_chi_dao": "158/TB-PV01",
        "don_vi_duoc_giao": "Trường Khánh",
        "thoi_han": "20/8/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": ""
    },
    {
        "stt": 8,
        "noi_dung_chi_dao": "Công an xã Vị Thủy, Trường Xuân, Vĩnh Thuận Đông, Đông Thuận xây dựng kế hoạch khắc phục tồn tại, hạn chế theo biên bản kiểm tra, hướng dẫn của Công an thành phố về xây dựng và duy trì xã, phường không ma túy",
        "van_ban_chi_dao": "158/TB-PV01",
        "don_vi_duoc_giao": "Vị Thủy, Trường Xuân, Vĩnh Thuận Đông, Đông Thuận",
        "thoi_han": "15/8/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "trang_thai": "Trễ hạn",
        "ghi_chu": ""
    },
    {
        "stt": 9,
        "noi_dung_chi_dao": "Phân công cụ thể đồng chí Chỉ huy phụ trách và chịu trách nhiệm đối với công tác thi hành án hình sự tại cộng đồng và tái hòa nhập cộng đồng",
        "van_ban_chi_dao": "158/TB-PV01",
        "don_vi_duoc_giao": "Long Bình, Cờ Đỏ, Đông Thuận, Hồ Đắc Kiện, Lịch Hội Thượng, Nhơn Mỹ, Vị Thủy, Thuận Hòa, Vĩnh Tường, Vĩnh Thuận Đông, Phú Tâm, Trường Khánh, Trường Xuân",
        "thoi_han": "15/8/2026",
        "chu_ky": "1 Lần",
        "tien_do": "Đang thực hiện",
        "vb_thuc_hien": "đã báo: Long Bình, Cờ Đỏ, Lịch Hội Thượng, Vị Thủy, Đông Thuận, Trường Xuân",
        "trang_thai": "Trễ hạn",
        "ghi_chu": "chưa báo: Hồ Đắc Kiện, Nhơn Mỹ, Thuận Hòa, Vĩnh Tường, Vĩnh Thuận Đông, Phú Tâm, Trường Khánh"
    }
]


def _find_matching_document_id(cursor, so_hieu):
    """Tìm ID văn bản trong bảng van_ban khớp số hiệu."""
    if not so_hieu:
        return None
    clean = re.sub(r'[\s/_\-]+', '', str(so_hieu)).upper()
    if not clean:
        return None
    cursor.execute("SELECT id, so_ky_hieu_vb FROM van_ban WHERE so_ky_hieu_vb IS NOT NULL AND so_ky_hieu_vb != ''")
    rows = cursor.fetchall()
    for r in rows:
        vb_clean = re.sub(r'[\s/_\-]+', '', r[1] or '').upper()
        if vb_clean and (clean in vb_clean or vb_clean in clean):
            return r[0]
    return None


def _seed_initial_theo_doi_chi_dao(cursor):
    """Nạp dữ liệu ban đầu từ Bảng theo dõi và quản lý tiến độ thực hiện chỉ đạo."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for item in INITIAL_SHEET_TASKS:
        vb_chi_dao_id = _find_matching_document_id(cursor, item["van_ban_chi_dao"])
        vb_thuc_hien_id = _find_matching_document_id(cursor, item["vb_thuc_hien"])
        cursor.execute("""
        INSERT INTO theo_doi_chi_dao (
            stt, noi_dung_chi_dao, van_ban_chi_dao, vb_chi_dao_id, don_vi_duoc_giao,
            thoi_han, chu_ky, tien_do, vb_thuc_hien, vb_thuc_hien_id, trang_thai,
            ghi_chu, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["stt"], item["noi_dung_chi_dao"], item["van_ban_chi_dao"], vb_chi_dao_id,
            item["don_vi_duoc_giao"], item["thoi_han"], item["chu_ky"], item["tien_do"],
            item["vb_thuc_hien"], vb_thuc_hien_id, item["trang_thai"], item["ghi_chu"],
            now_str, now_str
        ))


def parse_task_date(date_str):
    """Phân tích ngày tháng linh hoạt hỗ trợ nhiều định dạng."""
    if not date_str:
        return None
    s = str(date_str).strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$", s)
    if m:
        try:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    return None


def parse_task_target_date(thoi_han, chu_ky=None, ref_date=None):
    """
    Xác định ngày đến hạn (target due date) kế tiếp hoặc ngày hạn chót.
    Hỗ trợ đầy đủ: 01 Lần (Trước ngày dd/mm/yyyy), Hằng tuần, Hằng tháng, Hằng quý, Hằng năm.
    """
    import calendar
    from datetime import date, timedelta

    if ref_date is None:
        today = date.today()
    elif isinstance(ref_date, datetime):
        today = ref_date.date()
    else:
        today = ref_date

    th = (str(thoi_han or "")).strip()
    ck = (str(chu_ky or "")).strip().lower()
    th_lower = th.lower()

    if not th:
        return None

    # Tự động nhận diện chu kỳ nếu chưa có
    if not ck or ck in ["1 lần", "01 lần", "none", ""]:
        if "tuần" in th_lower:
            ck = "hằng tuần"
        elif "tháng" in th_lower and not re.search(r"\d{1,2}/\d{1,2}/\d{4}", th):
            ck = "hằng tháng"
        elif "quý" in th_lower:
            ck = "hằng quý"
        elif "năm" in th_lower and not re.search(r"\d{4}", th):
            ck = "hằng năm"
        else:
            ck = "01 lần"

    due_date = None

    if "tuần" in ck:
        # Hằng tuần: xác định ngày trong tuần (mặc định Thứ Sáu)
        weekday_map = {
            "thứ hai": 0, "thứ 2": 0,
            "thứ ba": 1, "thứ 3": 1,
            "thứ tư": 2, "thứ 4": 2,
            "thứ năm": 3, "thứ 5": 3,
            "thứ sáu": 4, "thứ 6": 4,
            "thứ bảy": 5, "thứ 7": 5,
            "chủ nhật": 6, "cn": 6
        }
        target_w = 4  # Thứ Sáu
        for name, w_idx in weekday_map.items():
            if name in th_lower:
                target_w = w_idx
                break
        cur_w = today.weekday()
        due_date = today + timedelta(days=(target_w - cur_w))

    elif "tháng" in ck:
        # Hằng tháng: tìm ngày trong tháng (1-31, mặc định 15)
        m = re.search(r"(?:ngày|trước\s*ngày)?\s*(\d{1,2})", th_lower)
        d_val = int(m.group(1)) if m else 15
        d_val = max(1, min(31, d_val))
        max_d = calendar.monthrange(today.year, today.month)[1]
        due_date = date(today.year, today.month, min(d_val, max_d))

    elif "quý" in ck:
        # Hằng quý: trước ngày X tháng cuối quý (quý 1: 3, quý 2: 6, quý 3: 9, quý 4: 12)
        m = re.search(r"(?:ngày|trước\s*ngày)?\s*(\d{1,2})", th_lower)
        d_val = int(m.group(1)) if m else 20
        d_val = max(1, min(31, d_val))
        q = (today.month - 1) // 3 + 1
        q_month = q * 3
        max_d = calendar.monthrange(today.year, q_month)[1]
        due_date = date(today.year, q_month, min(d_val, max_d))

    elif "năm" in ck:
        # Hằng năm: ngày/tháng (VD: 15/12 hoặc ngày 15 tháng 12)
        m = re.search(r"(\d{1,2})[/\-](\d{1,2})", th)
        if m:
            d_val = int(m.group(1))
            m_val = int(m.group(2))
        else:
            m_single = re.search(r"ngày\s*(\d{1,2})", th_lower)
            d_val = int(m_single.group(1)) if m_single else 15
            m_val = 12
        m_val = max(1, min(12, m_val))
        max_d = calendar.monthrange(today.year, m_val)[1]
        due_date = date(today.year, m_val, min(d_val, max_d))

    else:
        # 01 Lần: ngày tháng năm cụ thể (dd/mm/yyyy hoặc yyyy-mm-dd)
        m = re.search(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})", th)
        if m:
            try:
                due_date = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            except ValueError:
                pass
        if not due_date:
            m2 = re.search(r"(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})", th)
            if m2:
                try:
                    due_date = date(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
                except ValueError:
                    pass

    return due_date


def compute_task_status(thoi_han, tien_do, chu_ky="01 Lần"):
    """
    Tính trạng thái công việc chuẩn xác theo Google Sheet & thời gian thực:
    - Nếu Tiến độ == 'Đã thực hiện' -> 'Hoàn thành'
    - Nếu Quá ngày hạn -> 'Trễ hạn' [Trễ X ngày]
    - Nếu Hôm nay đến hạn -> 'Sắp hạn' [Hôm nay đến hạn]
    - Nếu Sắp tới ngày hạn (<= 5 ngày) -> 'Sắp hạn' [Còn X ngày]
    - Nếu Còn hạn (> 5 ngày) -> 'Trong hạn' [Còn X ngày]
    """
    from datetime import date
    td = (tien_do or "Chưa thực hiện").strip()
    th = (thoi_han or "").strip()
    ck = (chu_ky or "01 Lần").strip()

    if td == "Đã thực hiện":
        return {
            "trang_thai": "Hoàn thành",
            "tag": "hoanthanh",
            "han_hien_thi": f"{th} (Đã hoàn thành)" if th else "Đã hoàn thành",
            "days_left": None
        }

    if not th:
        return {
            "trang_thai": "Trong hạn",
            "tag": "even",
            "han_hien_thi": "Không hạn",
            "days_left": None
        }

    due_date = parse_task_target_date(th, ck)
    if not due_date:
        return {
            "trang_thai": "Trong hạn",
            "tag": "tronghan",
            "han_hien_thi": th,
            "days_left": None
        }

    today = date.today()
    diff_days = (due_date - today).days

    if diff_days < 0:
        overdue = abs(diff_days)
        return {
            "trang_thai": "Trễ hạn",
            "tag": "quahan",
            "han_hien_thi": f"{th} [Trễ {overdue} ngày]",
            "days_left": diff_days
        }
    elif diff_days == 0:
        return {
            "trang_thai": "Sắp hạn",
            "tag": "saphan",
            "han_hien_thi": f"{th} [Hôm nay đến hạn]",
            "days_left": 0
        }
    elif 1 <= diff_days <= 5:
        return {
            "trang_thai": "Sắp hạn",
            "tag": "saphan",
            "han_hien_thi": f"{th} [Còn {diff_days} ngày]",
            "days_left": diff_days
        }
    else:
        return {
            "trang_thai": "Trong hạn",
            "tag": "tronghan",
            "han_hien_thi": f"{th} [Còn {diff_days} ngày]",
            "days_left": diff_days
        }


def get_theo_doi_chi_dao(status=None, don_vi=None, vb_chi_dao=None, query=None, limit=1000, offset=0, db_path=DB_FILE):
    """Lấy danh sách theo dõi chỉ đạo có tính toán trạng thái và bộ lọc."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    sql = "SELECT * FROM theo_doi_chi_dao WHERE 1=1"
    params = []

    if don_vi and "tất cả" not in don_vi.lower():
        sql += " AND don_vi_duoc_giao LIKE ?"
        params.append(f"%{don_vi.strip()}%")

    if vb_chi_dao and "tất cả" not in vb_chi_dao.lower():
        sql += " AND van_ban_chi_dao LIKE ?"
        params.append(f"%{vb_chi_dao.strip()}%")

    if query and query.strip():
        q = f"%{query.strip()}%"
        sql += """ AND (
            noi_dung_chi_dao LIKE ? OR van_ban_chi_dao LIKE ? OR don_vi_duoc_giao LIKE ?
            OR vb_thuc_hien LIKE ? OR ghi_chu LIKE ?
        )"""
        params.extend([q, q, q, q, q])

    sql += " ORDER BY stt ASC, id ASC"

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()

    results = []
    for r in rows:
        d = dict(r)
        st_info = compute_task_status(d.get("thoi_han"), d.get("tien_do"), d.get("chu_ky"))
        calc_status = st_info["trang_thai"]
        d["trang_thai_tinh_toan"] = calc_status
        d["tag_canh_bao"] = st_info["tag"]
        d["han_hien_thi"] = st_info["han_hien_thi"]
        d["days_left"] = st_info["days_left"]

        # Lọc theo trạng thái tính toán nếu người dùng yêu cầu
        if status and "tất cả" not in status.lower():
            st_req = status.strip().lower()
            if st_req in ("hoàn thành", "hoanthanh") and calc_status != "Hoàn thành":
                continue
            elif st_req in ("trễ hạn", "tre han", "quá hạn", "quahan") and calc_status != "Trễ hạn":
                continue
            elif st_req in ("sắp hạn", "sap han", "saphan") and calc_status != "Sắp hạn":
                continue
            elif st_req in ("trong hạn", "trong han", "tronghan") and calc_status != "Trong hạn":
                continue

        results.append(d)

    total_count = len(results)
    if limit is not None and limit > 0:
        results = results[offset:offset+limit]

    return results, total_count


def get_theo_doi_by_id(task_id, db_path=DB_FILE):
    """Lấy chi tiết một nhiệm vụ chỉ đạo theo ID."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM theo_doi_chi_dao WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    st_info = compute_task_status(d.get("thoi_han"), d.get("tien_do"), d.get("chu_ky"))
    d["trang_thai_tinh_toan"] = st_info["trang_thai"]
    d["tag_canh_bao"] = st_info["tag"]
    d["han_hien_thi"] = st_info["han_hien_thi"]
    d["days_left"] = st_info["days_left"]
    return d


def upsert_theo_doi_chi_dao(task, db_path=DB_FILE):
    """Thêm mới hoặc cập nhật một nhiệm vụ chỉ đạo."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    t_id = task.get("id")
    stt = task.get("stt")
    noi_dung = (task.get("noi_dung_chi_dao") or "").strip()
    vb_cd = (task.get("van_ban_chi_dao") or "").strip()
    don_vi = (task.get("don_vi_duoc_giao") or "").strip()
    thoi_han = (task.get("thoi_han") or "").strip()
    chu_ky = (task.get("chu_ky") or "1 Lần").strip()
    tien_do = (task.get("tien_do") or "Chưa thực hiện").strip()
    vb_th = (task.get("vb_thuc_hien") or "").strip()
    ghi_chu = (task.get("ghi_chu") or "").strip()

    st_info = compute_task_status(thoi_han, tien_do, chu_ky)
    trang_thai = st_info["trang_thai"]

    vb_cd_id = task.get("vb_chi_dao_id") or _find_matching_document_id(cursor, vb_cd)
    vb_th_id = task.get("vb_thuc_hien_id") or _find_matching_document_id(cursor, vb_th)

    if t_id:
        cursor.execute("""
        UPDATE theo_doi_chi_dao SET
            stt = COALESCE(?, stt),
            noi_dung_chi_dao = ?,
            van_ban_chi_dao = ?,
            vb_chi_dao_id = ?,
            don_vi_duoc_giao = ?,
            thoi_han = ?,
            chu_ky = ?,
            tien_do = ?,
            vb_thuc_hien = ?,
            vb_thuc_hien_id = ?,
            trang_thai = ?,
            ghi_chu = ?,
            updated_at = ?
        WHERE id = ?
        """, (
            stt, noi_dung, vb_cd, vb_cd_id, don_vi, thoi_han, chu_ky, tien_do,
            vb_th, vb_th_id, trang_thai, ghi_chu, now_str, t_id
        ))
        result_id = t_id
    else:
        if stt is None:
            cursor.execute("SELECT COALESCE(MAX(stt), 0) + 1 FROM theo_doi_chi_dao")
            stt = cursor.fetchone()[0]

        cursor.execute("""
        INSERT INTO theo_doi_chi_dao (
            stt, noi_dung_chi_dao, van_ban_chi_dao, vb_chi_dao_id, don_vi_duoc_giao,
            thoi_han, chu_ky, tien_do, vb_thuc_hien, vb_thuc_hien_id, trang_thai,
            ghi_chu, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            stt, noi_dung, vb_cd, vb_cd_id, don_vi, thoi_han, chu_ky, tien_do,
            vb_th, vb_th_id, trang_thai, ghi_chu, now_str, now_str
        ))
        result_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return result_id


def delete_theo_doi_chi_dao(task_id, db_path=DB_FILE):
    """Xóa một nhiệm vụ chỉ đạo theo ID."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM theo_doi_chi_dao WHERE id = ?", (task_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def get_theo_doi_stats(db_path=DB_FILE):
    """Thống kê số lượng theo dõi chỉ đạo theo 4 trạng thái."""
    tasks, _ = get_theo_doi_chi_dao(limit=None, db_path=db_path)
    done, in_term, near_due, overdue = 0, 0, 0, 0
    for t in tasks:
        st = t.get("trang_thai_tinh_toan")
        if st == "Hoàn thành":
            done += 1
        elif st == "Trễ hạn":
            overdue += 1
        elif st == "Sắp hạn":
            near_due += 1
        else:
            in_term += 1
    return {
        "done": done,
        "in_term": in_term,
        "near_due": near_due,
        "overdue": overdue,
        "total": len(tasks)
    }


def get_distinct_chi_dao_don_vi(db_path=DB_FILE):
    """Lấy danh sách các đơn vị được giao phân biệt để lọc."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT don_vi_duoc_giao FROM theo_doi_chi_dao WHERE don_vi_duoc_giao IS NOT NULL AND don_vi_duoc_giao != ''")
    rows = cursor.fetchall()
    conn.close()
    units = set()
    for r in rows:
        for u in r[0].split(','):
            u_clean = u.strip()
            if u_clean:
                units.add(u_clean)
    return sorted(list(units))


def get_distinct_vb_chi_dao(db_path=DB_FILE):
    """
    Lấy danh sách các số hiệu văn bản chỉ đạo phân biệt từ:
    1. Các văn bản trong van_ban được đánh dấu có thời hạn (hoặc có hạn xử lý)
    2. Các văn bản trong tham_dinh_van_ban (đã ban hành chính thức hoặc có mã hồ sơ)
    3. Các văn bản đã có trong theo_doi_chi_dao
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    # 1. Văn bản có thời hạn trong van_ban (cả Web VBDH và File nội bộ)
    cursor.execute("""
        SELECT DISTINCT so_ky_hieu_vb, so_den, so_di
        FROM van_ban
        WHERE (co_thoi_han = 1
           OR (han_xu_ly IS NOT NULL AND han_xu_ly != '' AND han_xu_ly != 'Không hạn')
           OR (ngay_han IS NOT NULL AND ngay_han != ''))
        ORDER BY id DESC
    """)
    from_docs = []
    for r in cursor.fetchall():
        skh = (r[0] or "").strip()
        sd = (r[1] or "").strip()
        sdi = (r[2] or "").strip()
        if skh and skh not in from_docs:
            from_docs.append(skh)
        if sd and sd not in from_docs:
            from_docs.append(sd)
        if sdi and sdi not in from_docs:
            from_docs.append(sdi)

    # 2. Văn bản chính thức và số đề nghị từ Thẩm định văn bản
    cursor.execute("""
        SELECT DISTINCT so_van_ban_chinh_thuc, ma_ho_so
        FROM tham_dinh_van_ban
        ORDER BY id DESC
    """)
    from_td = []
    for r in cursor.fetchall():
        sh = (r[0] or "").strip()
        ma = (r[1] or "").strip()
        if sh and sh not in from_td:
            from_td.append(sh)
        if ma and ma not in from_td:
            from_td.append(ma)

    # 3. Văn bản trong bảng theo_doi_chi_dao
    cursor.execute("SELECT DISTINCT van_ban_chi_dao FROM theo_doi_chi_dao WHERE van_ban_chi_dao IS NOT NULL AND TRIM(van_ban_chi_dao) != '' ORDER BY id DESC")
    from_tasks = [r[0].strip() for r in cursor.fetchall() if r[0] and r[0].strip()]
    conn.close()

    # Hợp nhất giữ thứ tự, loại trùng
    seen = set()
    unified = []
    for item in from_td + from_docs + from_tasks:
        if item and item not in seen:
            seen.add(item)
            unified.append(item)
    return unified


def update_doc_co_thoi_han(doc_id, co_thoi_han, db_path=DB_FILE):
    """Cập nhật cờ có thời hạn cho văn bản."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    val = 1 if (co_thoi_han is True or str(co_thoi_han).strip().lower() in ("1", "true", "yes", "có")) else 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        UPDATE van_ban
        SET co_thoi_han = ?, updated_at = ?
        WHERE id = ?
    """, (val, now_str, doc_id))
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_documents_co_thoi_han(db_path=DB_FILE):
    """
    Lấy danh sách các văn bản được đánh dấu Có thời hạn
    hoặc có hạn xử lý / ngày hạn để liên kết vào Bảng theo dõi tiến độ.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, so_ky_hieu_vb, so_den, so_di, trich_yeu, don_vi_gui, don_vi_thuc_hien,
               ngay_han, han_xu_ly, ngay_ban_hanh, co_thoi_han
        FROM van_ban
        WHERE co_thoi_han = 1
           OR (han_xu_ly IS NOT NULL AND han_xu_ly != '' AND han_xu_ly != 'Không hạn')
           OR (ngay_han IS NOT NULL AND ngay_han != '')
        ORDER BY id DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_document_info_for_task(target, db_path=DB_FILE):
    """
    Tìm thông tin văn bản nguồn theo ID hoặc Số ký hiệu
    để tự động liên kết các trường thông tin sang Theo dõi tiến độ.
    """
    if not target:
        return None
    conn = get_connection(db_path)
    cursor = conn.cursor()
    row = None

    if isinstance(target, int) or (isinstance(target, str) and str(target).strip().isdigit()):
        cursor.execute("SELECT * FROM van_ban WHERE id = ?", (int(target),))
        row = cursor.fetchone()

    if not row and isinstance(target, str):
        t_clean = target.strip()
        cursor.execute("SELECT * FROM van_ban WHERE so_ky_hieu_vb = ?", (t_clean,))
        row = cursor.fetchone()
        if not row:
            cursor.execute("SELECT * FROM van_ban WHERE so_ky_hieu_vb LIKE ? ORDER BY id DESC LIMIT 1", (f"%{t_clean}%",))
            row = cursor.fetchone()
        if not row and '/' in t_clean:
            prefix = t_clean.split('/')[0].strip()
            cursor.execute("SELECT * FROM van_ban WHERE so_ky_hieu_vb LIKE ? ORDER BY id DESC LIMIT 1", (f"{prefix}/%",))
            row = cursor.fetchone()

    conn.close()
    return dict(row) if row else None


def get_all_standard_units(db_path=DB_FILE):
    """
    Lấy danh sách các đơn vị thực hiện và cơ quan ban hành phong phú, chuẩn hóa:
    Bao gồm các phòng ban nghiệp vụ CATP, Công an 9 quận/huyện, các đội nghiệp vụ,
    cơ quan cấp Bộ, sở ban ngành thành phố và các đơn vị đã xuất hiện trong CSDL.
    """
    try:
        from doc_parser import DON_VI_TRONG_NGANH, DON_VI_NGOAI_NGANH
        base_units = list(DON_VI_TRONG_NGANH) + list(DON_VI_NGOAI_NGANH)
    except Exception:
        base_units = []

    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT don_vi_gui FROM van_ban WHERE don_vi_gui IS NOT NULL AND TRIM(don_vi_gui) != ''")
    db_gui = [r[0].strip() for r in cursor.fetchall() if r[0] and r[0].strip()]
    cursor.execute("SELECT DISTINCT don_vi_thuc_hien FROM van_ban WHERE don_vi_thuc_hien IS NOT NULL AND TRIM(don_vi_thuc_hien) != ''")
    db_th = [r[0].strip() for r in cursor.fetchall() if r[0] and r[0].strip()]
    cursor.execute("SELECT DISTINCT don_vi_duoc_giao FROM theo_doi_chi_dao WHERE don_vi_duoc_giao IS NOT NULL AND TRIM(don_vi_duoc_giao) != ''")
    db_giao = []
    for r in cursor.fetchall():
        if r[0]:
            for p in r[0].split(','):
                p_c = p.strip()
                if p_c:
                    db_giao.append(p_c)
    conn.close()

    seen = set()
    result = []
    for u in base_units + db_gui + db_th + db_giao:
        if u and u not in seen:
            seen.add(u)
            result.append(u)
    return result


# =========================================================================
# PHÂN HỆ THẨM ĐỊNH VĂN BẢN (DOCUMENT APPRAISAL & VETTING)
# =========================================================================

INITIAL_SAMPLE_THAM_DINH = [
    {
        "ma_ho_so": "TD-2026-001",
        "ten_van_ban": "Kế hoạch phối hợp tuần tra kiểm soát bảo đảm ANTT địa bàn giáp ranh năm 2026",
        "don_vi_gui": "Phòng Cảnh sát hình sự(PC02)",
        "nguon_van_ban": "file",
        "so_ky_hieu_nguon": "128/TTr-PC02",
        "file_nguon": "KeHoach_TuanTra_PC02_DuThao.docx",
        "loai_file_nguon": "word",
        "ngay_gui_lan_dau": "02/10/2026",
        "so_lan_tham_dinh": 2,
        "trang_thai": "Đã ban hành chính thức",
        "chuyen_vien_thu_ly": "Lê Minh Hoàng",
        "han_tham_dinh": "10/10/2026",
        "y_kien_tham_dinh": "Đồng ý thông qua sau khi tiếp thu chỉnh sửa Điều 4 và Phụ lục phân công lực lượng",
        "lich_su_tham_dinh": json.dumps([
            {
                "lan": 1,
                "ngay_gui": "02/10/2026",
                "ngay_tra": "05/10/2026",
                "ket_qua": "Yêu cầu chỉnh sửa",
                "y_kien": "Chỉnh sửa thẩm quyền điều động lực lượng tại Điều 4 và bổ sung dự toán kinh phí",
                "file_tra": "PC02_GopY_Lan1.pdf"
            },
            {
                "lan": 2,
                "ngay_gui": "08/10/2026",
                "ngay_tra": "10/10/2026",
                "ket_qua": "Thông qua",
                "y_kien": "Đã hoàn chỉnh theo ý kiến thẩm định, đủ điều kiện trình Ban Giám đốc ký ban hành",
                "file_tra": "BaoCao_ThamDinh_ThongQua_PC02.pdf"
            }
        ], ensure_ascii=False),
        "so_van_ban_chinh_thuc": "88/KH-CATP",
        "ngay_ban_hanh_chinh_thuc": "15/10/2026",
        "file_chinh_thuc": "88_KH_CATP_BanHanhChinhThuc.pdf",
        "ghi_chu": "Đã chuyển PV01 phát hành và lưu hồ sơ theo dõi"
    },
    {
        "ma_ho_so": "TD-2026-002",
        "ten_van_ban": "Quy chế quản lý, vận hành và khai thác sử dụng hệ thống camera giám sát an ninh trật tự",
        "don_vi_gui": "Phòng Tham mưu(PV01)",
        "nguon_van_ban": "file",
        "so_ky_hieu_nguon": "45/TTr-PV01",
        "file_nguon": "QuyChe_Camera_PV01_DuThao.docx",
        "loai_file_nguon": "word",
        "ngay_gui_lan_dau": "12/11/2026",
        "so_lan_tham_dinh": 1,
        "trang_thai": "Đang thẩm định lần 1",
        "chuyen_vien_thu_ly": "Lê Minh Hoàng",
        "han_tham_dinh": "25/11/2026",
        "y_kien_tham_dinh": "Đang tổng hợp ý kiến góp ý của Công an các quận, huyện",
        "lich_su_tham_dinh": json.dumps([
            {
                "lan": 1,
                "ngay_gui": "12/11/2026",
                "ngay_tra": "",
                "ket_qua": "Đang thẩm định",
                "y_kien": "Chuyên viên đang thẩm định tính tương thích kỹ thuật và quy trình xử lý dữ liệu hình ảnh",
                "file_tra": ""
            }
        ], ensure_ascii=False),
        "so_van_ban_chinh_thuc": "",
        "ngay_ban_hanh_chinh_thuc": "",
        "file_chinh_thuc": "",
        "ghi_chu": "Hồ sơ gửi kèm văn bản xin ý kiến Sở Thông tin & Truyền thông"
    },
    {
        "ma_ho_so": "TD-2026-003",
        "ten_van_ban": "Phương án xử lý tình huống tập trung đông người gây rối an ninh trật tự trên địa bàn thành phố",
        "don_vi_gui": "Phòng An ninh nội địa(PA02)",
        "nguon_van_ban": "web",
        "so_ky_hieu_nguon": "312/PA-PA02",
        "file_nguon": "PhuongAn_TapTrungDongNguoi_PA02.pdf",
        "loai_file_nguon": "pdf",
        "ngay_gui_lan_dau": "28/10/2026",
        "so_lan_tham_dinh": 2,
        "trang_thai": "Đang thẩm định lần 2",
        "chuyen_vien_thu_ly": "Trần Hoàng Độ",
        "han_tham_dinh": "22/11/2026",
        "y_kien_tham_dinh": "PA02 đã nộp lại hồ sơ sửa đổi lần 2, đang rà soát phân nhiệm các mũi tác chiến",
        "lich_su_tham_dinh": json.dumps([
            {
                "lan": 1,
                "ngay_gui": "28/10/2026",
                "ngay_tra": "02/11/2026",
                "ket_qua": "Yêu cầu chỉnh sửa",
                "y_kien": "Bổ sung phối hợp tác chiến với Bộ Chỉ huy Quân sự và quy trình phong tỏa tuyến đường",
                "file_tra": "PA02_TraGopY_Lan1.pdf"
            },
            {
                "lan": 2,
                "ngay_gui": "10/11/2026",
                "ngay_tra": "",
                "ket_qua": "Đang thẩm định",
                "y_kien": "Đang đối chiếu quy định pháp luật mới về quản lý phương tiện flycam/drone",
                "file_tra": ""
            }
        ], ensure_ascii=False),
        "so_van_ban_chinh_thuc": "",
        "ngay_ban_hanh_chinh_thuc": "",
        "file_chinh_thuc": "",
        "ghi_chu": "Văn bản độ mật C, theo dõi chặt chẽ"
    }
]


def _seed_initial_tham_dinh(cursor):
    """Nạp dữ liệu mẫu ban đầu cho phân hệ thẩm định văn bản."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for item in INITIAL_SAMPLE_THAM_DINH:
        cursor.execute("""
        INSERT INTO tham_dinh_van_ban (
            ma_ho_so, ten_van_ban, don_vi_gui, nguon_van_ban, so_ky_hieu_nguon,
            file_nguon, loai_file_nguon, ngay_gui_lan_dau, so_lan_tham_dinh,
            trang_thai, chuyen_vien_thu_ly, han_tham_dinh, y_kien_tham_dinh,
            lich_su_tham_dinh, so_van_ban_chinh_thuc, ngay_ban_hanh_chinh_thuc,
            file_chinh_thuc, ghi_chu, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["ma_ho_so"], item["ten_van_ban"], item["don_vi_gui"], item["nguon_van_ban"],
            item["so_ky_hieu_nguon"], item["file_nguon"], item["loai_file_nguon"],
            item["ngay_gui_lan_dau"], item["so_lan_tham_dinh"], item["trang_thai"],
            item["chuyen_vien_thu_ly"], item["han_tham_dinh"], item["y_kien_tham_dinh"],
            item["lich_su_tham_dinh"], item["so_van_ban_chinh_thuc"], item["ngay_ban_hanh_chinh_thuc"],
            item["file_chinh_thuc"], item["ghi_chu"], now_str, now_str
        ))


def get_tham_dinh_list(status=None, don_vi=None, so_lan=None, query=None, limit=1000, offset=0, db_path=DB_FILE):
    """Lấy danh sách hồ sơ thẩm định văn bản với bộ lọc đa tiêu chí."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    sql = "SELECT * FROM tham_dinh_van_ban WHERE 1=1"
    params = []

    if status and "tất cả" not in status.lower():
        st_clean = status.strip().lower()
        if st_clean in ("đang thẩm định", "dang tham dinh"):
            sql += " AND trang_thai LIKE 'Đang thẩm định%'"
        elif st_clean in ("đã trả", "da tra", "yêu cầu chỉnh sửa", "yeu cau sua"):
            sql += " AND (trang_thai LIKE 'Đã trả%' OR trang_thai LIKE '%chỉnh sửa%')"
        elif st_clean in ("đã thông qua", "da thong qua", "thông qua"):
            sql += " AND (trang_thai LIKE '%thông qua%' OR trang_thai = 'Đã thông qua')"
        elif st_clean in ("đã ban hành", "da ban hanh", "ban hành chính thức"):
            sql += " AND trang_thai = 'Đã ban hành chính thức'"
        else:
            sql += " AND trang_thai = ?"
            params.append(status.strip())

    if don_vi and "tất cả" not in don_vi.lower():
        sql += " AND don_vi_gui LIKE ?"
        params.append(f"%{don_vi.strip()}%")

    if so_lan and "tất cả" not in str(so_lan).lower():
        sl_str = str(so_lan).strip()
        if sl_str.endswith("+"):
            try:
                v = int(sl_str.replace("+", ""))
                sql += " AND so_lan_tham_dinh >= ?"
                params.append(v)
            except ValueError:
                pass
        else:
            try:
                sql += " AND so_lan_tham_dinh = ?"
                params.append(int(sl_str))
            except ValueError:
                pass

    if query and query.strip():
        q = f"%{query.strip()}%"
        sql += """ AND (
            ma_ho_so LIKE ? OR ten_van_ban LIKE ? OR don_vi_gui LIKE ?
            OR so_ky_hieu_nguon LIKE ? OR so_van_ban_chinh_thuc LIKE ?
            OR chuyen_vien_thu_ly LIKE ? OR y_kien_tham_dinh LIKE ? OR ghi_chu LIKE ?
        )"""
        params.extend([q, q, q, q, q, q, q, q])

    sql += " ORDER BY id DESC"

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()

    results = []
    for r in rows:
        d = dict(r)
        # Parse lịch sử từ JSON an toàn
        try:
            d["lich_su_list"] = json.loads(d.get("lich_su_tham_dinh") or "[]")
        except Exception:
            d["lich_su_list"] = []
        results.append(d)

    total_count = len(results)
    if limit is not None and limit > 0:
        results = results[offset:offset+limit]

    return results, total_count


def get_tham_dinh_by_id(td_id, db_path=DB_FILE):
    """Lấy chi tiết một hồ sơ thẩm định văn bản."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tham_dinh_van_ban WHERE id = ?", (td_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    try:
        d["lich_su_list"] = json.loads(d.get("lich_su_tham_dinh") or "[]")
    except Exception:
        d["lich_su_list"] = []
    return d


def _sync_tham_dinh_to_van_ban(cursor, ten_vb, don_vi_gui, so_cth, ngay_cth, f_path, han_td, now_str):
    """Tự động lưu trữ/đồng bộ văn bản đã ban hành chính thức vào kho van_ban."""
    if not so_cth or not so_cth.strip():
        return
    so_cth = so_cth.strip()
    cursor.execute("SELECT id FROM van_ban WHERE so_ky_hieu_vb = ?", (so_cth,))
    row = cursor.fetchone()

    loai_vb = "Văn bản"
    so_upper = so_cth.upper()
    if "/QĐ" in so_upper or "/QD" in so_upper: loai_vb = "Quyết định"
    elif "/KH" in so_upper: loai_vb = "Kế hoạch"
    elif "/TB" in so_upper: loai_vb = "Thông báo"
    elif "/BC" in so_upper: loai_vb = "Báo cáo"
    elif "/HD" in so_upper or "/HD-" in so_upper or "/HĐ" in so_upper: loai_vb = "Hướng dẫn"
    elif "/QC" in so_upper: loai_vb = "Quy chế"
    elif "/CV" in so_upper: loai_vb = "Công văn"
    elif "/CT" in so_upper: loai_vb = "Chỉ thị"

    f_real = (f_path or "").strip()
    ngay_real = (ngay_cth or datetime.now().strftime("%d/%m/%Y")).strip()

    if row:
        cursor.execute("""
            UPDATE van_ban SET
                loai_vb = ?,
                ngay_ban_hanh = COALESCE(NULLIF(?, ''), ngay_ban_hanh),
                file_path = COALESCE(NULLIF(?, ''), file_path),
                trich_yeu = COALESCE(NULLIF(?, ''), trich_yeu),
                trang_thai_vb = 'Đã ban hành',
                trang_thai_xu_ly = 'Đã thực hiện',
                updated_at = ?
            WHERE id = ?
        """, (loai_vb, ngay_real, f_real, ten_vb, now_str, row[0]))
    else:
        cursor.execute("""
            INSERT INTO van_ban (
                phan_loai, loai_vb, so_ky_hieu_vb, ngay_ban_hanh,
                don_vi_gui, don_vi_thuc_hien,
                trich_yeu, file_path, file_phat_hanh, nguon, trang_thai_vb,
                trang_thai_xu_ly, co_thoi_han, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "Văn bản Đi", loai_vb, so_cth, ngay_real,
            "Công an tỉnh", don_vi_gui,
            ten_vb, f_real, f_real, "file", "Đã ban hành",
            "Đã thực hiện", 1 if han_td else 0, now_str, now_str
        ))


def upsert_tham_dinh(item, db_path=DB_FILE):
    """Thêm mới hoặc cập nhật một hồ sơ thẩm định văn bản."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    td_id = item.get("id")
    ten_vb = (item.get("ten_van_ban") or "").strip()
    don_vi = (item.get("don_vi_gui") or "").strip()
    nguon_vb = (item.get("nguon_van_ban") or "file").strip()
    vb_nguon_id = item.get("vb_nguon_id")
    so_nguon = (item.get("so_ky_hieu_nguon") or "").strip()
    f_nguon = (item.get("file_nguon") or "").strip()
    loai_file = (item.get("loai_file_nguon") or "").strip().lower()
    if not loai_file and f_nguon:
        ext = os.path.splitext(f_nguon)[1].lower()
        loai_file = "word" if ext in (".doc", ".docx") else ("pdf" if ext == ".pdf" else "khac")

    ngay_gui = (item.get("ngay_gui_lan_dau") or datetime.now().strftime("%d/%m/%Y")).strip()
    so_lan = int(item.get("so_lan_tham_dinh") or 1)
    trang_thai = (item.get("trang_thai") or f"Đang thẩm định lần {so_lan}").strip()
    chuyen_vien = (item.get("chuyen_vien_thu_ly") or "").strip()
    han_td = (item.get("han_tham_dinh") or "").strip()
    y_kien = (item.get("y_kien_tham_dinh") or "").strip()

    lich_su = item.get("lich_su_tham_dinh")
    if isinstance(lich_su, list):
        lich_su_str = json.dumps(lich_su, ensure_ascii=False)
    elif isinstance(lich_su, str) and lich_su.strip():
        lich_su_str = lich_su.strip()
    else:
        # Tự động tạo vòng 1 nếu chưa có lịch sử
        lich_su_str = json.dumps([{
            "lan": 1,
            "ngay_gui": ngay_gui,
            "ngay_tra": "",
            "ket_qua": "Đang thẩm định",
            "y_kien": y_kien,
            "file_tra": ""
        }], ensure_ascii=False)

    so_cth = (item.get("so_van_ban_chinh_thuc") or "").strip()
    ngay_cth = (item.get("ngay_ban_hanh_chinh_thuc") or "").strip()
    f_cth = (item.get("file_chinh_thuc") or "").strip()
    ghi_chu = (item.get("ghi_chu") or "").strip()

    ma_hs = (item.get("ma_ho_so") or "").strip()
    if not ma_hs:
        # Sinh mã hồ sơ tự động TD-YYYY-XXX
        cur_year = datetime.now().strftime("%Y")
        cursor.execute("SELECT COUNT(*) FROM tham_dinh_van_ban WHERE ma_ho_so LIKE ?", (f"TD-{cur_year}-%",))
        cnt = cursor.fetchone()[0] + 1
        ma_hs = f"TD-{cur_year}-{cnt:03d}"

    if not td_id:
        cursor.execute("SELECT id FROM tham_dinh_van_ban WHERE ma_ho_so = ?", (ma_hs,))
        ex_row = cursor.fetchone()
        if ex_row:
            td_id = ex_row[0]

    if td_id:
        cursor.execute("""
        UPDATE tham_dinh_van_ban SET
            ma_ho_so = COALESCE(NULLIF(?, ''), ma_ho_so),
            ten_van_ban = ?,
            don_vi_gui = ?,
            nguon_van_ban = ?,
            vb_nguon_id = ?,
            so_ky_hieu_nguon = ?,
            file_nguon = ?,
            loai_file_nguon = ?,
            ngay_gui_lan_dau = ?,
            so_lan_tham_dinh = ?,
            trang_thai = ?,
            chuyen_vien_thu_ly = ?,
            han_tham_dinh = ?,
            y_kien_tham_dinh = ?,
            lich_su_tham_dinh = ?,
            so_van_ban_chinh_thuc = ?,
            ngay_ban_hanh_chinh_thuc = ?,
            file_chinh_thuc = ?,
            ghi_chu = ?,
            updated_at = ?
        WHERE id = ?
        """, (
            ma_hs, ten_vb, don_vi, nguon_vb, vb_nguon_id, so_nguon, f_nguon, loai_file,
            ngay_gui, so_lan, trang_thai, chuyen_vien, han_td, y_kien, lich_su_str,
            so_cth, ngay_cth, f_cth, ghi_chu, now_str, td_id
        ))
        res_id = td_id
    else:
        cursor.execute("""
        INSERT INTO tham_dinh_van_ban (
            ma_ho_so, ten_van_ban, don_vi_gui, nguon_van_ban, vb_nguon_id,
            so_ky_hieu_nguon, file_nguon, loai_file_nguon, ngay_gui_lan_dau,
            so_lan_tham_dinh, trang_thai, chuyen_vien_thu_ly, han_tham_dinh,
            y_kien_tham_dinh, lich_su_tham_dinh, so_van_ban_chinh_thuc,
            ngay_ban_hanh_chinh_thuc, file_chinh_thuc, ghi_chu, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ma_hs, ten_vb, don_vi, nguon_vb, vb_nguon_id,
            so_nguon, f_nguon, loai_file, ngay_gui,
            so_lan, trang_thai, chuyen_vien, han_td,
            y_kien, lich_su_str, so_cth,
            ngay_cth, f_cth, ghi_chu, now_str, now_str
        ))
        res_id = cursor.lastrowid

    if so_cth:
        try:
            _sync_tham_dinh_to_van_ban(cursor, ten_vb, don_vi, so_cth, ngay_cth, f_cth or f_nguon, han_td, now_str)
        except Exception as e:
            print(f"Lỗi khi đồng bộ văn bản thẩm định vào kho van_ban: {e}")

    conn.commit()
    conn.close()
    return res_id


def delete_tham_dinh(td_id, db_path=DB_FILE):
    """Xóa một hồ sơ thẩm định văn bản."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tham_dinh_van_ban WHERE id = ?", (td_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def get_tham_dinh_stats(db_path=DB_FILE):
    """Thống kê số lượng hồ sơ thẩm định theo trạng thái."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT trang_thai FROM tham_dinh_van_ban")
    rows = cursor.fetchall()
    conn.close()

    dang_td, da_tra, thong_qua, ban_hanh = 0, 0, 0, 0
    for r in rows:
        st = (r[0] or "").lower()
        if "ban hành" in st:
            ban_hanh += 1
        elif "thông qua" in st:
            thong_qua += 1
        elif "đã trả" in st or "chỉnh sửa" in st:
            da_tra += 1
        else:
            dang_td += 1

    return {
        "dang_td": dang_td,
        "da_tra": da_tra,
        "thong_qua": thong_qua,
        "ban_hanh": ban_hanh,
        "total": len(rows)
    }


def add_tham_dinh_round(td_id, lan_or_data, ngay_gui=None, ngay_tra="", ket_qua="Đang thẩm định", y_kien="", file_tra="", db_path=DB_FILE):
    """
    Ghi nhận thêm hoặc cập nhật một vòng gửi/trả thẩm định (Lần 1, 2, 3, 4...).
    Hỗ trợ truyền dictionary (chứa so_lan, thao_tac, ngay, y_kien, so_van_ban_chinh_thuc...) hoặc các tham số rời rạc.
    """
    doc = get_tham_dinh_by_id(td_id, db_path=db_path)
    if not doc:
        return False

    rounds = doc.get("lich_su_list") or []

    if isinstance(lan_or_data, dict):
        lan = int(lan_or_data.get("so_lan") or lan_or_data.get("lan") or 1)
        thao_tac = lan_or_data.get("thao_tac") or lan_or_data.get("ket_qua") or "Đang thẩm định"
        ngay = lan_or_data.get("ngay") or lan_or_data.get("ngay_gui") or datetime.now().strftime("%Y-%m-%d")
        nguoi_xu_ly = lan_or_data.get("nguoi_xu_ly") or doc.get("chuyen_vien_thu_ly") or ""
        y_kien_val = lan_or_data.get("y_kien") or ""
        file_val = lan_or_data.get("file_tra") or lan_or_data.get("file_chinh_thuc") or ""
        so_ct = lan_or_data.get("so_van_ban_chinh_thuc") or ""
        ngay_ct = lan_or_data.get("ngay_ban_hanh_chinh_thuc") or ""
        file_ct = lan_or_data.get("file_chinh_thuc") or ""
    else:
        lan = int(lan_or_data or 1)
        thao_tac = ket_qua
        ngay = ngay_gui or datetime.now().strftime("%Y-%m-%d")
        nguoi_xu_ly = doc.get("chuyen_vien_thu_ly") or ""
        y_kien_val = y_kien
        file_val = file_tra
        so_ct = ""
        ngay_ct = ""
        file_ct = ""

    # Thêm entry vòng vào danh sách lịch sử
    rounds.append({
        "so_lan": lan,
        "lan": lan,
        "thao_tac": thao_tac,
        "ket_qua": thao_tac,
        "ngay": ngay,
        "ngay_gui": ngay,
        "nguoi_xu_ly": nguoi_xu_ly,
        "y_kien": y_kien_val,
        "file_tra": file_val
    })

    # Xác định trạng thái mới dựa trên thao tác
    tt_lower = thao_tac.lower()
    if "ban hành" in tt_lower:
        new_status = "Đã ban hành chính thức"
        if so_ct: doc["so_van_ban_chinh_thuc"] = so_ct
        if ngay_ct: doc["ngay_ban_hanh_chinh_thuc"] = ngay_ct
        if file_ct: doc["file_chinh_thuc"] = file_ct
    elif "thông qua" in tt_lower:
        new_status = "Đã thông qua"
    elif "trả" in tt_lower:
        new_status = f"Đã trả lần {lan} (Yêu cầu chỉnh sửa)"
    else:
        new_status = f"Đang thẩm định lần {lan}"

    doc["so_lan_tham_dinh"] = lan
    doc["trang_thai"] = new_status
    doc["lich_su_tham_dinh"] = rounds
    if y_kien_val:
        doc["y_kien_tham_dinh"] = y_kien_val
    if nguoi_xu_ly:
        doc["chuyen_vien_thu_ly"] = nguoi_xu_ly

    upsert_tham_dinh(doc, db_path=db_path)
    return doc


def create_tham_dinh_from_doc(doc_id, chuyen_vien=None, db_path=DB_FILE):
    """Tạo hồ sơ thẩm định trực tiếp từ một văn bản trong bảng van_ban (Web hoặc File)."""
    src_doc = get_document_by_id(doc_id, db_path=db_path)
    if not src_doc:
        return None

    so_hieu = src_doc.get("so_ky_hieu_vb") or src_doc.get("so_den") or src_doc.get("so_di") or ""
    trich_yeu = src_doc.get("trich_yeu") or f"Văn bản {so_hieu}"
    don_vi = src_doc.get("don_vi_thuc_hien") or src_doc.get("don_vi_gui") or ""
    nguon = src_doc.get("nguon") or ("web" if src_doc.get("accounts") else "file")
    fpath = src_doc.get("file_path") or src_doc.get("file_du_thao") or src_doc.get("file_phat_hanh") or ""
    ext = os.path.splitext(fpath)[1].lower() if fpath else ""
    loai_file = "word" if ext in (".doc", ".docx") else ("pdf" if ext == ".pdf" else ("pdf" if nguon == "web" else "word"))

    today_str = datetime.now().strftime("%d/%m/%Y")
    item = {
        "ten_van_ban": trich_yeu,
        "don_vi_gui": don_vi,
        "nguon_van_ban": nguon,
        "vb_nguon_id": src_doc.get("id"),
        "so_ky_hieu_nguon": so_hieu,
        "file_nguon": fpath,
        "loai_file_nguon": loai_file,
        "ngay_gui_lan_dau": today_str,
        "so_lan_tham_dinh": 1,
        "trang_thai": "Đang thẩm định lần 1",
        "chuyen_vien_thu_ly": chuyen_vien or "Lê Minh Hoàng",
        "han_tham_dinh": src_doc.get("ngay_han") or "",
        "y_kien_tham_dinh": src_doc.get("phuong_an_de_xuat") or src_doc.get("y_kien_chi_dao") or "",
        "lich_su_tham_dinh": [
            {
                "lan": 1,
                "ngay_gui": today_str,
                "ngay_tra": "",
                "ket_qua": "Đang thẩm định",
                "y_kien": "Tiếp nhận hồ sơ thẩm định",
                "file_tra": ""
            }
        ]
    }
    return upsert_tham_dinh(item, db_path=db_path)


def get_distinct_tham_dinh_don_vi(db_path=DB_FILE):
    """Lấy danh sách các đơn vị gửi thẩm định phân biệt."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT don_vi_gui FROM tham_dinh_van_ban WHERE don_vi_gui IS NOT NULL AND TRIM(don_vi_gui) != ''")
    rows = cursor.fetchall()
    conn.close()
    return sorted([r[0].strip() for r in rows if r[0] and r[0].strip()])


# =========================================================================
# LIÊN KẾT ĐỒNG BỘ 5 PHÂN HỆ THEO SỐ HIỆU (KÝ HIỆU) & NGÀY BAN HÀNH
# =========================================================================
LEXMASTER_DB_FILE = os.path.join(DATA_DIR, "lexmaster_data", "legal_docs.db")
LEXMASTER_UPLOADS_DIR = os.path.join(DATA_DIR, "lexmaster_data", "uploads")


def normalize_doc_code(code_str):
    """Chuẩn hóa số hiệu / ký hiệu văn bản để đối soát đồng bộ giữa các tab."""
    if not code_str:
        return ""
    s = str(code_str).strip()
    if not s or s in ("-", "—", "N/A"):
        return ""
    s = re.sub(r"^(?:số\s*hiệu|ký\s*hiệu|số)\s*[:.]?\s+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"\s+", "", s).lower()
    if s in ("", "-", "chuaco", "chưacó", "chuabanhanh", "chưabanhành"):
        return ""
    return s


def normalize_doc_date(date_str):
    """Chuẩn hóa ngày ban hành về dạng YYYY-MM-DD để đối soát đồng bộ."""
    if not date_str:
        return ""
    s = str(date_str).strip()
    if not s:
        return ""
    # YYYY-MM-DD hoặc YYYY/MM/DD (có thể kèm HH:MM)
    m1 = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
    if m1:
        y, mo, d = int(m1.group(1)), int(m1.group(2)), int(m1.group(3))
        if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    # DD/MM/YYYY hoặc DD-MM-YYYY
    m2 = re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", s)
    if m2:
        d, mo, y = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    return ""


def extract_code_and_date_from_text(text):
    """
    Trích xuất danh sách các cặp (số hiệu, ngày) từ chuỗi văn bản tự do
    (ví dụ: 'Kế hoạch số 60/KH-CAX ngày 15/6/2026 ...').
    """
    if not text:
        return []
    raw = str(text).strip()
    if not raw:
        return []

    # Tìm tất cả ngày trong chuỗi
    date_matches = []
    for dm in re.finditer(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})\b", raw):
        nd = normalize_doc_date(dm.group(1))
        if nd:
            date_matches.append((dm.start(), nd))

    # Tìm tất cả số hiệu có dấu '/'
    code_matches = []
    for cm in re.finditer(r"([0-9A-Za-zÀ-ỹĐđ]+(?:[-][0-9A-Za-zÀ-ỹĐđ]+)*/[-0-9A-Za-zÀ-ỹĐđ/]+)", raw):
        token = cm.group(1).strip(".,;:()[]{}")
        # Loại bỏ token thuần ngày tháng (vd 15/6/2026)
        if re.match(r"^\d{1,4}[/-]\d{1,2}(?:[/-]\d{2,4})?$", token):
            continue
        nc = normalize_doc_code(token)
        if nc:
            code_matches.append((cm.start(), token, nc))

    pairs = []
    if code_matches:
        for pos, raw_code, norm_c in code_matches:
            # Ưu tiên ngày đứng gần sau số hiệu nhất
            best_date = ""
            best_dist = 10**9
            for d_pos, nd in date_matches:
                dist = abs(d_pos - pos)
                if d_pos >= pos and dist < 80:
                    if dist < best_dist:
                        best_dist = dist
                        best_date = nd
            if not best_date and len(date_matches) == 1:
                best_date = date_matches[0][1]
            pairs.append((raw_code, best_date))
    else:
        # Nếu là chuỗi chỉ chứa 1 số hiệu (không có dấu / hoặc dạng đặc biệt)
        first_date = date_matches[0][1] if len(date_matches) == 1 else ""
        cleaned = re.sub(r"\bngày\s+\d{1,2}[/-]\d{1,2}[/-]\d{4}\b", "", raw, flags=re.IGNORECASE).strip()
        if cleaned and len(cleaned) <= 45 and " " not in cleaned:
            pairs.append((cleaned, first_date))
    return pairs


def resolve_existing_file_path(fpath):
    """Tìm đường dẫn tệp hợp lệ trên máy hiện tại (hỗ trợ cả đường dẫn tương đối & khác user OneDrive)."""
    if not fpath:
        return ""
    fp = str(fpath).strip()
    if not fp:
        return ""

    if os.path.isfile(fp):
        return fp

    # Thử tương đối theo ROOT_DIR hoặc APP_DIR
    for base in (ROOT_DIR, DATA_DIR, APP_DIR):
        rel_try = os.path.join(base, fp)
        if os.path.isfile(rel_try):
            return rel_try

    # Thử thư mục lexmaster_data/uploads theo basename
    bname = os.path.basename(fp.replace("\\", os.sep).replace("/", os.sep))
    if bname:
        up_try = os.path.join(LEXMASTER_UPLOADS_DIR, bname)
        if os.path.isfile(up_try):
            return up_try
        for base in (ROOT_DIR, DATA_DIR, APP_DIR):
            root_try = os.path.join(base, bname)
            if os.path.isfile(root_try):
                return root_try

    # Nếu chuyển máy khác tên user trong OneDrive / thư mục app
    fp_norm = fp.replace("\\", "/")
    marker = "quanlytheodoivanban/"
    idx = fp_norm.lower().find(marker)
    if idx != -1:
        suffix = fp_norm[idx + len(marker):]
        for base in (ROOT_DIR, DATA_DIR, APP_DIR):
            cand = os.path.join(base, *suffix.split("/"))
            if os.path.isfile(cand):
                return cand
        # Nếu trước đó nằm ở lexmaster_data/... và nay nằm ở data/lexmaster_data/...
        if suffix.lower().startswith("lexmaster_data/"):
            cand_data = os.path.join(DATA_DIR, *suffix.split("/"))
            if os.path.isfile(cand_data):
                return cand_data

    return ""


def _build_file_item(fpath, label="", web_url=""):
    fp = (fpath or "").strip()
    if not fp:
        return None
    resolved = resolve_existing_file_path(fp)
    bname = os.path.basename(fp.replace("\\", os.sep).replace("/", os.sep)) or fp
    if not web_url and resolved and os.path.abspath(resolved).startswith(os.path.abspath(LEXMASTER_UPLOADS_DIR)):
        web_url = f"/lexmaster/files/{os.path.basename(resolved)}"
    return {
        "path": fp,
        "resolved_path": resolved,
        "exists": bool(resolved),
        "name": bname,
        "label": label or bname,
        "web_url": web_url
    }


def build_cross_module_index(db_path=DB_FILE):
    """
    Xây dựng chỉ mục đối soát nhanh trên cả 5 phân hệ:
    Tra cứu VB (web), Quản lý VB (file), Thẩm định VB, Theo dõi nhắc việc, Văn bản QPPL.
    """
    by_pair = {}   # (code_norm, date_norm) -> [entry, ...]
    by_code = {}   # code_norm -> [entry, ...]

    def _add_entry(code_raw, date_raw, entry):
        cn = normalize_doc_code(code_raw)
        if not cn:
            return
        dn = normalize_doc_date(date_raw)
        e_copy = dict(entry)
        e_copy["code_norm"] = cn
        e_copy["date_norm"] = dn
        if dn:
            by_pair.setdefault((cn, dn), []).append(e_copy)
        by_code.setdefault(cn, []).append(e_copy)

    conn = get_connection(db_path)
    cursor = conn.cursor()

    # Cache van_ban map by id để giải quyết vb_chi_dao_id / vb_thuc_hien_id / vb_nguon_id
    van_ban_map = {}

    # 1 & 2. Tra cứu văn bản (web) & Quản lý văn bản (file)
    cursor.execute("""
        SELECT id, nguon, so_den, so_di, so_ky_hieu_vb, ngay_ban_hanh, ngay_nhan_vb,
               trich_yeu, don_vi_gui, don_vi_thuc_hien, file_path, file_du_thao, file_phat_hanh
        FROM van_ban
    """)
    for r in cursor.fetchall():
        d = dict(r)
        van_ban_map[d["id"]] = d
        nguon = (d.get("nguon") or "file").strip().lower()
        tab = "web" if nguon == "web" else "file"
        tab_label = "🌐 Tra cứu văn bản" if tab == "web" else "📝 Quản lý văn bản"

        code_val = d.get("so_ky_hieu_vb") or ""
        date_val = d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or ""

        files = []
        seen_fp = set()
        for f_col, f_lbl in [("file_path", "Tệp chính"), ("file_phat_hanh", "Tệp phát hành"), ("file_du_thao", "Tệp dự thảo")]:
            fp = (d.get(f_col) or "").strip()
            if fp and fp not in seen_fp:
                seen_fp.add(fp)
                fi = _build_file_item(fp, label=f"{f_lbl}: {os.path.basename(fp)}")
                if fi:
                    files.append(fi)

        entry = {
            "tab": tab,
            "tab_label": tab_label,
            "id": d["id"],
            "code": code_val or d.get("so_den") or d.get("so_di") or "",
            "date": normalize_doc_date(date_val) or date_val,
            "title": d.get("trich_yeu") or "",
            "sub_info": d.get("don_vi_gui") or d.get("don_vi_thuc_hien") or "",
            "files": files
        }
        _add_entry(code_val, date_val, entry)
        # Nếu có cả ngay_ban_hanh và ngay_nhan_vb khác nhau, index thêm để đối chiếu đầy đủ
        if d.get("ngay_ban_hanh") and d.get("ngay_nhan_vb"):
            dn_bh = normalize_doc_date(d.get("ngay_ban_hanh"))
            dn_nv = normalize_doc_date(d.get("ngay_nhan_vb"))
            if dn_nv and dn_nv != dn_bh:
                _add_entry(code_val, dn_nv, entry)

    # 3. Thẩm định văn bản
    cursor.execute("""
        SELECT id, ma_ho_so, ten_van_ban, don_vi_gui, vb_nguon_id, so_ky_hieu_nguon, file_nguon,
               ngay_gui_lan_dau, so_van_ban_chinh_thuc, ngay_ban_hanh_chinh_thuc, file_chinh_thuc, trang_thai
        FROM tham_dinh_van_ban
    """)
    for r in cursor.fetchall():
        d = dict(r)
        files = []
        seen_fp = set()
        for f_col, f_lbl in [("file_chinh_thuc", "VB đã ký chính thức"), ("file_nguon", "Tệp dự thảo")]:
            fp = (d.get(f_col) or "").strip()
            if fp and fp not in seen_fp:
                seen_fp.add(fp)
                fi = _build_file_item(fp, label=f"{f_lbl}: {os.path.basename(fp)}")
                if fi:
                    files.append(fi)

        if d.get("so_van_ban_chinh_thuc"):
            entry_ct = {
                "tab": "tham_dinh",
                "tab_label": "⚖️ Thẩm định văn bản",
                "id": d["id"],
                "code": d.get("so_van_ban_chinh_thuc") or "",
                "date": normalize_doc_date(d.get("ngay_ban_hanh_chinh_thuc")) or d.get("ngay_ban_hanh_chinh_thuc") or "",
                "title": d.get("ten_van_ban") or "",
                "sub_info": f"{d.get('ma_ho_so') or ''} • {d.get('trang_thai') or ''}".strip(" •"),
                "files": files
            }
            _add_entry(d.get("so_van_ban_chinh_thuc"), d.get("ngay_ban_hanh_chinh_thuc"), entry_ct)

        if d.get("so_ky_hieu_nguon"):
            src_date = d.get("ngay_gui_lan_dau") or ""
            vb_src = van_ban_map.get(d.get("vb_nguon_id"))
            if vb_src:
                src_date = vb_src.get("ngay_ban_hanh") or vb_src.get("ngay_nhan_vb") or src_date
            entry_ng = {
                "tab": "tham_dinh",
                "tab_label": "⚖️ Thẩm định văn bản",
                "id": d["id"],
                "code": d.get("so_ky_hieu_nguon") or "",
                "date": normalize_doc_date(src_date) or src_date,
                "title": d.get("ten_van_ban") or "",
                "sub_info": f"{d.get('ma_ho_so') or ''} (VB nguồn) • {d.get('trang_thai') or ''}".strip(" •"),
                "files": files
            }
            _add_entry(d.get("so_ky_hieu_nguon"), src_date, entry_ng)

    # 4. Theo dõi nhắc việc
    cursor.execute("""
        SELECT id, stt, noi_dung_chi_dao, van_ban_chi_dao, vb_chi_dao_id,
               don_vi_duoc_giao, thoi_han, tien_do, vb_thuc_hien, vb_thuc_hien_id, trang_thai
        FROM theo_doi_chi_dao
    """)
    for r in cursor.fetchall():
        d = dict(r)
        # Văn bản chỉ đạo
        vb_cd_doc = van_ban_map.get(d.get("vb_chi_dao_id"))
        if vb_cd_doc:
            c_cd = vb_cd_doc.get("so_ky_hieu_vb") or d.get("van_ban_chi_dao") or ""
            dt_cd = vb_cd_doc.get("ngay_ban_hanh") or vb_cd_doc.get("ngay_nhan_vb") or ""
            _add_entry(c_cd, dt_cd, {
                "tab": "tasks",
                "tab_label": "📌 Theo dõi nhắc việc",
                "id": d["id"],
                "code": c_cd,
                "date": normalize_doc_date(dt_cd) or dt_cd,
                "title": d.get("noi_dung_chi_dao") or "",
                "sub_info": f"VB chỉ đạo • {d.get('don_vi_duoc_giao') or ''} • {d.get('trang_thai') or ''}".strip(" •"),
                "files": []
            })
        elif d.get("van_ban_chi_dao"):
            pairs = extract_code_and_date_from_text(d["van_ban_chi_dao"])
            if not pairs:
                pairs = [(d["van_ban_chi_dao"], "")]
            for c_cd, dt_cd in pairs:
                _add_entry(c_cd, dt_cd, {
                    "tab": "tasks",
                    "tab_label": "📌 Theo dõi nhắc việc",
                    "id": d["id"],
                    "code": c_cd,
                    "date": dt_cd,
                    "title": d.get("noi_dung_chi_dao") or "",
                    "sub_info": f"VB chỉ đạo • {d.get('don_vi_duoc_giao') or ''} • {d.get('trang_thai') or ''}".strip(" •"),
                    "files": []
                })

        # Văn bản triển khai / thực hiện
        vb_th_doc = van_ban_map.get(d.get("vb_thuc_hien_id"))
        if vb_th_doc:
            c_th = vb_th_doc.get("so_ky_hieu_vb") or ""
            dt_th = vb_th_doc.get("ngay_ban_hanh") or vb_th_doc.get("ngay_nhan_vb") or ""
            _add_entry(c_th, dt_th, {
                "tab": "tasks",
                "tab_label": "📌 Theo dõi nhắc việc",
                "id": d["id"],
                "code": c_th,
                "date": normalize_doc_date(dt_th) or dt_th,
                "title": d.get("vb_thuc_hien") or d.get("noi_dung_chi_dao") or "",
                "sub_info": f"VB triển khai • {d.get('don_vi_duoc_giao') or ''}".strip(" •"),
                "files": []
            })
        elif d.get("vb_thuc_hien"):
            for c_th, dt_th in extract_code_and_date_from_text(d["vb_thuc_hien"]):
                _add_entry(c_th, dt_th, {
                    "tab": "tasks",
                    "tab_label": "📌 Theo dõi nhắc việc",
                    "id": d["id"],
                    "code": c_th,
                    "date": dt_th,
                    "title": d.get("vb_thuc_hien") or "",
                    "sub_info": f"VB triển khai • {d.get('don_vi_duoc_giao') or ''}".strip(" •"),
                    "files": []
                })

    conn.close()

    # 5. Văn bản QPPL (LexMaster Pro)
    if os.path.exists(LEXMASTER_DB_FILE):
        try:
            lconn = sqlite3.connect(LEXMASTER_DB_FILE, timeout=5)
            lconn.row_factory = sqlite3.Row
            lc = lconn.cursor()

            files_map = {}
            lc.execute("SELECT doc_id, file_path, original_filename, file_type, is_primary FROM document_files ORDER BY is_primary DESC, id ASC")
            for fr in lc.fetchall():
                fdict = dict(fr)
                fp = (fdict.get("file_path") or "").strip()
                if fp:
                    bname = os.path.basename(fp.replace("\\", os.sep).replace("/", os.sep))
                    w_url = f"/lexmaster/files/{bname}" if bname else ""
                    fi = _build_file_item(fp, label=f"QPPL ({fdict.get('file_type', '').upper()}): {fdict.get('original_filename') or bname}", web_url=w_url)
                    if fi:
                        files_map.setdefault(fdict["doc_id"], []).append(fi)

            lc.execute("SELECT id, code, title, doc_type, issuer, issue_date, status FROM documents")
            for dr in lc.fetchall():
                d = dict(dr)
                _add_entry(d.get("code"), d.get("issue_date"), {
                    "tab": "qppl",
                    "tab_label": "⚖️ Văn bản QPPL",
                    "id": d["id"],
                    "code": d.get("code") or "",
                    "date": normalize_doc_date(d.get("issue_date")) or d.get("issue_date") or "",
                    "title": d.get("title") or "",
                    "sub_info": f"{d.get('doc_type') or ''} • {d.get('issuer') or ''}".strip(" •"),
                    "detail_url": f"/lexmaster/document/{d['id']}",
                    "files": files_map.get(d["id"], [])
                })
            lconn.close()
        except Exception:
            pass

    return {"by_pair": by_pair, "by_code": by_code}


def find_cross_module_links(code="", date_str="", extra_pairs=None, allow_code_fallback_for_empty_date=False, exclude=None, db_path=DB_FILE, index=None):
    """
    Tìm tất cả bản ghi liên kết cùng (Số hiệu, Ngày ban hành) trên 5 phân hệ
    và tổng hợp tất cả tệp đính kèm có thể mở trực tiếp.
    exclude: tuple (tab, id) để bỏ qua chính bản ghi đang xem.
    """
    if index is None:
        index = build_cross_module_index(db_path=db_path)

    pairs = []
    if code:
        pairs.append((code, date_str))
    if extra_pairs:
        pairs.extend(extra_pairs)

    matched_entries = []
    seen_keys = set()

    for raw_c, raw_d in pairs:
        cn = normalize_doc_code(raw_c)
        if not cn:
            continue
        dn = normalize_doc_date(raw_d)

        cands = []
        if dn:
            # Khớp chính xác Số hiệu + Ngày ban hành
            cands.extend(index["by_pair"].get((cn, dn), []))
            # Các dòng Theo dõi nhắc việc không có trường ngày riêng vẫn liên kết theo đúng Số hiệu
            for e in index["by_code"].get(cn, []):
                if e.get("tab") == "tasks" and not e.get("date_norm"):
                    cands.append(e)
        elif allow_code_fallback_for_empty_date:
            # Áp dụng cho Theo dõi nhắc việc khi chỉ lưu Số hiệu mà không có cột ngày riêng
            cands.extend(index["by_code"].get(cn, []))

        for e in cands:
            if exclude and e.get("tab") == exclude[0] and str(e.get("id")) == str(exclude[1]):
                continue
            uniq = (e.get("tab"), str(e.get("id")))
            if uniq in seen_keys:
                continue
            seen_keys.add(uniq)
            matched_entries.append(e)

    all_files = []
    seen_file_paths = set()
    for e in matched_entries:
        for fi in e.get("files") or []:
            key = fi.get("resolved_path") or fi.get("path")
            if key and key not in seen_file_paths:
                seen_file_paths.add(key)
                fi_copy = dict(fi)
                fi_copy["from_tab"] = e.get("tab_label")
                fi_copy["from_code"] = e.get("code")
                all_files.append(fi_copy)

    return {
        "links": matched_entries,
        "all_files": all_files,
        "has_file": len(all_files) > 0,
        "link_count": len(matched_entries)
    }


def resolve_cross_links_for_task(task, db_path=DB_FILE, index=None):
    """Giải quyết liên kết và tệp đính kèm cho 1 dòng Theo dõi nhắc việc (VB chỉ đạo & VB triển khai)."""
    if index is None:
        index = build_cross_module_index(db_path=db_path)

    # Lấy thông tin văn bản nếu đã có ID liên kết trực tiếp
    van_ban_lookup = {}
    ids_to_fetch = [x for x in (task.get("vb_chi_dao_id"), task.get("vb_thuc_hien_id")) if x]
    if ids_to_fetch:
        conn = get_connection(db_path)
        cursor = conn.cursor()
        placeholders = ",".join(["?"] * len(ids_to_fetch))
        cursor.execute(f"SELECT id, so_ky_hieu_vb, ngay_ban_hanh, ngay_nhan_vb FROM van_ban WHERE id IN ({placeholders})", ids_to_fetch)
        for r in cursor.fetchall():
            van_ban_lookup[r[0]] = dict(r)
        conn.close()

    pairs_cd = []
    vb_cd_doc = van_ban_lookup.get(task.get("vb_chi_dao_id"))
    if vb_cd_doc and vb_cd_doc.get("so_ky_hieu_vb"):
        pairs_cd.append((vb_cd_doc.get("so_ky_hieu_vb"), vb_cd_doc.get("ngay_ban_hanh") or vb_cd_doc.get("ngay_nhan_vb") or ""))
    if task.get("van_ban_chi_dao"):
        extracted = extract_code_and_date_from_text(task["van_ban_chi_dao"])
        pairs_cd.extend(extracted if extracted else [(task["van_ban_chi_dao"], "")])

    pairs_th = []
    vb_th_doc = van_ban_lookup.get(task.get("vb_thuc_hien_id"))
    if vb_th_doc and vb_th_doc.get("so_ky_hieu_vb"):
        pairs_th.append((vb_th_doc.get("so_ky_hieu_vb"), vb_th_doc.get("ngay_ban_hanh") or vb_th_doc.get("ngay_nhan_vb") or ""))
    if task.get("vb_thuc_hien"):
        pairs_th.extend(extract_code_and_date_from_text(task["vb_thuc_hien"]))

    res_cd = find_cross_module_links(
        extra_pairs=pairs_cd,
        allow_code_fallback_for_empty_date=True,
        exclude=("tasks", task.get("id")),
        index=index
    ) if pairs_cd else {"links": [], "all_files": [], "has_file": False, "link_count": 0}

    res_th = find_cross_module_links(
        extra_pairs=pairs_th,
        allow_code_fallback_for_empty_date=True,
        exclude=("tasks", task.get("id")),
        index=index
    ) if pairs_th else {"links": [], "all_files": [], "has_file": False, "link_count": 0}

    return {"vb_chidao": res_cd, "vb_thuchien": res_th}



