# -*- coding: utf-8 -*-
"""
HỆ THỐNG QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG
Phiên bản Web Dashboard (Flask) - 100% Offline, Hoạt động trên mạng nội bộ LAN
"""

import os
import sys
import re
import mimetypes
import socket
import tempfile
import threading
import time
import webbrowser

# Đảm bảo MIME type chuẩn cho JS/CSS/SVG trên mọi máy Windows nội bộ (tránh lỗi registry text/plain)
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
from datetime import datetime
from collections import deque
from flask import Flask, render_template, request, jsonify, send_file, send_from_directory, session

# Đảm bảo stdout / stderr luôn hợp lệ ngay cả khi chạy pythonw không có console
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Cấu hình an toàn console UTF-8 trên Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database
import scraper
import scheduler
import excel_exporter
import file_scanner

# =========================================================================
# TÍCH HỢP LEXMASTER PRO - TRA CỨU VĂN BẢN PHÁP LUẬT
# =========================================================================
try:
    from lexmaster_backend.database import (
        init_db as lm_init_db,
        insert_document as lm_insert_document,
        update_document as lm_update_document,
        delete_document as lm_delete_document,
        add_document_file as lm_add_document_file,
        insert_legal_units as lm_insert_legal_units,
        search_legal_provisions as lm_search_legal_provisions,
        get_document_by_id as lm_get_document_by_id,
        get_document_hierarchy as lm_get_document_hierarchy,
        list_documents as lm_list_documents,
        get_stats as lm_get_stats,
        get_db_connection as lm_get_db_connection,
        update_document_status as lm_update_document_status,
        UPLOAD_DIR as LM_UPLOAD_DIR
    )
    from lexmaster_backend.legal_parser import (
        process_uploaded_document_files as lm_process_uploaded_document_files,
        parse_legal_text as lm_parse_legal_text,
        extract_text_from_docx as lm_extract_text_from_docx,
        extract_text_from_pdf as lm_extract_text_from_pdf,
        detect_metadata as lm_detect_metadata,
        build_official_legal_view as lm_build_official_legal_view,
        detect_effectiveness_and_relations as lm_detect_effectiveness_and_relations
    )
    from lexmaster_backend.mindmap_generator import generate_svg_mindmap as lm_generate_svg_mindmap, build_tree_structure as lm_build_tree_structure
    from lexmaster_backend.vietnamese_utils import DOC_TYPES as LM_DOC_TYPES, ISSUERS as LM_ISSUERS
    lm_init_db()
    LEXMASTER_AVAILABLE = True
except Exception as _lm_err:
    LEXMASTER_AVAILABLE = False
    print(f"[WARNING] LexMaster Pro không khả dụng: {_lm_err}")

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static")
)
app.config["SECRET_KEY"] = "quanlyvanban_leminhhoang_bca_2026"
app.config["JSON_AS_ASCII"] = False

# Khởi tạo CSDL SQLite khi nạp module
database.init_db()

# Trạng thái đồng bộ Scraper (Thread-safe)
sync_lock = threading.Lock()
sync_logs = deque(maxlen=2500)
sync_running = False
current_scraper = None
abort_event = threading.Event()


def web_log_callback(message, level="INFO"):
    clean = re.sub(r'^(\[\d{2}:\d{2}:\d{2}\]\s*)+(\[(INFO|WARNING|ERROR|SUCCESS)\]\s*)+', '', str(message)).strip()
    ts = datetime.now().strftime("%H:%M:%S")
    formatted = f"[{ts}] [{level}] {clean}"
    with sync_lock:
        sync_logs.append(formatted)
    print(formatted)


def get_local_ip():
    """Lấy địa chỉ IP nội bộ của máy chủ trong mạng LAN."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        # Kết nối tạm vào IP gateway nội bộ
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


# =========================================================================
# GIAO DIỆN CHÍNH & KIỂM TRA PHIÊN LÀM VIỆC
# =========================================================================
@app.before_request
def require_login():
    """Bắt buộc người dùng phải đăng nhập hệ thống trước khi truy cập các API dữ liệu."""
    public_endpoints = {"index", "favicon", "static", "api_login", "api_logout", "api_current_user", "lan_info", "api_health"}
    if request.endpoint in public_endpoints:
        return
    if request.path and request.path.startswith("/static/"):
        return
    # LexMaster routes
    if request.path and request.path.startswith("/lexmaster"):
        return
    if not session.get("user"):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "message": "Vui lòng đăng nhập hệ thống để tiếp tục!"}), 401
        return render_template("index.html")


@app.after_request
def add_no_cache_headers(response):
    """Đảm bảo trang web và tài nguyên JS/CSS không bị lưu cache cũ."""
    if request.path == "/" or request.path.startswith("/api/") or request.path.startswith("/static/js/") or request.path.startswith("/static/css/"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.route("/")
def index():
    # Khi mở ứng dụng web mới, luôn xóa phiên làm việc để bắt buộc người dùng xác thực tài khoản và mật khẩu
    session.clear()
    session.modified = True
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(
        os.path.join(app.root_path, "static", "img"),
        "icon1.png",
        mimetype="image/png"
    )


# =========================================================================
# API XÁC THỰC NGƯỜI DÙNG (CÁ NHÂN / KHÁCH)
# =========================================================================
@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.json or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    user = database.verify_app_user(username, password)
    if user:
        session["user"] = user
        return jsonify({"success": True, "user": user})
    return jsonify({"success": False, "message": "Tên đăng nhập hoặc mật khẩu không chính xác!"}), 401


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    session.modified = True
    return jsonify({"success": True})


@app.route("/api/current-user", methods=["GET"])
def api_current_user():
    user = session.get("user")
    if user:
        return jsonify({"success": True, "user": user})
    return jsonify({"success": False, "user": None})


def is_minhhoang_session():
    """Kiểm tra người dùng hiện tại có phải là tài khoản chính minhhoang hay không."""
    u = session.get("user")
    return bool(u and isinstance(u, dict) and (u.get("username") or "").strip().lower() == "minhhoang")


@app.route("/api/health")
def api_health():
    return jsonify({"app": "quanlytheodoivanban", "status": "ok"})


@app.route("/api/lan-info")
def lan_info():
    settings = database.get_all_settings()
    port = settings.get("lan_port", "5000")
    return jsonify({
        "ip": get_local_ip(),
        "port": port
    })


# =========================================================================
# API QUẢN LÝ VĂN BẢN (DOCUMENTS)
# =========================================================================
@app.route("/api/filter-options", methods=["GET"])
def get_filter_options():
    accounts = database.get_all_accounts()
    acc_list = [{"username": a["username"], "full_name": a.get("full_name") or a["username"]} for a in accounts]
    all_units = database.get_all_standard_units()
    vb_chi_dao_list = database.get_distinct_vb_chi_dao()
    return jsonify({
        "success": True,
        "accounts": acc_list,
        "don_vi_gui": all_units,
        "don_vi_thuc_hien": all_units,
        "vb_chi_dao_list": vb_chi_dao_list
    })


@app.route("/api/documents/co-thoi-han", methods=["GET"])
def get_documents_co_thoi_han_api():
    docs = database.get_documents_co_thoi_han()
    return jsonify({
        "success": True,
        "data": docs
    })


@app.route("/api/task-document-info", methods=["GET"])
def get_task_doc_info():
    target = request.args.get("vb") or request.args.get("id") or ""
    info = database.get_document_info_for_task(target)
    if not info:
        return jsonify({"success": False, "message": "Không tìm thấy thông tin văn bản!"}), 404
    return jsonify({
        "success": True,
        "data": {
            "id": info.get("id"),
            "so_ky_hieu_vb": info.get("so_ky_hieu_vb") or "",
            "trich_yeu": info.get("trich_yeu") or "",
            "don_vi_gui": info.get("don_vi_gui") or "",
            "don_vi_thuc_hien": info.get("don_vi_thuc_hien") or "",
            "ngay_han": info.get("ngay_han") or "",
            "han_xu_ly": info.get("han_xu_ly") or ""
        }
    })


@app.route("/api/documents/<int:doc_id>/toggle-co-thoi-han", methods=["POST"])
def toggle_doc_co_thoi_han(doc_id):
    data = request.get_json(silent=True) or {}
    val = data.get("co_thoi_han")
    if val is None:
        doc = database.get_document_by_id(doc_id)
        if not doc:
            return jsonify({"success": False, "message": "Không tìm thấy văn bản!"}), 404
        val = 0 if doc.get("co_thoi_han") == 1 else 1
    ok = database.update_doc_co_thoi_han(doc_id, val)
    return jsonify({
        "success": ok,
        "co_thoi_han": 1 if val else 0,
        "message": "Đã cập nhật trạng thái có thời hạn!"
    })


@app.route("/api/documents", methods=["GET"])
def get_documents():
    query = request.args.get("query", "").strip()
    do_mat = request.args.get("do_mat", "")
    trang_thai_vb = request.args.get("trang_thai_vb", "")
    trang_thai_xu_ly = request.args.get("trang_thai_xu_ly", "")
    phan_loai = request.args.get("phan_loai", "")
    cap_van_ban = request.args.get("cap_van_ban", "")
    sub_tab = request.args.get("sub_tab", "")
    loai_vb = request.args.get("loai_vb", "")
    don_vi_gui = request.args.get("don_vi_gui", "")
    don_vi_thuc_hien = request.args.get("don_vi_thuc_hien", "")
    account = request.args.get("account", "")
    co_thoi_han = request.args.get("co_thoi_han", None)
    source_type = request.args.get("source_type", "").strip()
    from_date = request.args.get("from_date", "")
    to_date = request.args.get("to_date", "")
    limit = int(request.args.get("limit", 50))
    offset = int(request.args.get("offset", 0))

    docs, total = database.search_documents(
        query=query,
        do_mat=do_mat,
        trang_thai_vb=trang_thai_vb,
        trang_thai_xu_ly=trang_thai_xu_ly,
        phan_loai=phan_loai,
        cap_van_ban=cap_van_ban,
        sub_tab=sub_tab,
        loai_vb=loai_vb,
        don_vi_gui=don_vi_gui,
        don_vi_thuc_hien=don_vi_thuc_hien,
        account=account,
        co_thoi_han=co_thoi_han,
        from_date=from_date,
        to_date=to_date,
        source_type=source_type,
        include_undated=True,
        limit=limit,
        offset=offset
    )

    try:
        idx = database.build_cross_module_index()
        for d in docs:
            nguon_tab = "web" if (d.get("nguon") or "").lower() == "web" else "file"
            code_v = d.get("so_ky_hieu_vb") or ""
            date_v = d.get("ngay_ban_hanh") or d.get("ngay_nhan_vb") or ""
            cl = database.find_cross_module_links(
                code=code_v,
                date_str=date_v,
                exclude=(nguon_tab, d.get("id")),
                index=idx
            ) if code_v and database.normalize_doc_date(date_v) else {"links": [], "all_files": [], "has_file": False, "link_count": 0}
            d["cross_links_count"] = cl["link_count"]
            d["cross_has_file"] = cl["has_file"]
            d["cross_files"] = cl["all_files"]
            d["cross_linked_tabs"] = [e.get("tab_label") for e in cl["links"]]
    except Exception:
        pass

    return jsonify({
        "success": True,
        "data": docs,
        "documents": docs,
        "total": total,
        "limit": limit,
        "offset": offset
    })


@app.route("/api/van-ban/search", methods=["GET"])
def search_van_ban_api():
    query = request.args.get("query", "").strip()
    source_type = request.args.get("source_type", "").strip()
    limit = int(request.args.get("limit", 100))
    offset = int(request.args.get("offset", 0))

    docs, total = database.search_documents(
        query=query,
        source_type=source_type,
        limit=limit,
        offset=offset
    )
    return jsonify({
        "success": True,
        "data": docs,
        "documents": docs,
        "total": total
    })


@app.route("/api/documents/<int:doc_id>", methods=["GET"])
def get_document(doc_id):
    doc = database.get_document_by_id(doc_id)
    if not doc:
        return jsonify({"success": False, "message": "Không tìm thấy văn bản!"}), 404
    try:
        nguon_tab = "web" if (doc.get("nguon") or "").lower() == "web" else "file"
        code_v = doc.get("so_ky_hieu_vb") or ""
        date_v = doc.get("ngay_ban_hanh") or doc.get("ngay_nhan_vb") or ""
        if code_v and database.normalize_doc_date(date_v):
            doc["cross_links"] = database.find_cross_module_links(
                code=code_v,
                date_str=date_v,
                exclude=(nguon_tab, doc.get("id"))
            )
        else:
            doc["cross_links"] = {"links": [], "all_files": [], "has_file": False, "link_count": 0}
    except Exception:
        doc["cross_links"] = {"links": [], "all_files": [], "has_file": False, "link_count": 0}
    return jsonify({"success": True, "data": doc})


@app.route("/api/documents", methods=["POST"])
def save_document():
    data = request.json or request.form
    res_type, doc_id = database.upsert_document(dict(data))
    return jsonify({
        "success": True,
        "message": "Đã lưu văn bản thành công!",
        "id": doc_id,
        "type": res_type
    })


@app.route("/api/documents/<int:doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    ok = database.delete_document(doc_id)
    if ok:
        return jsonify({"success": True, "message": "Đã xóa văn bản!"})
    return jsonify({"success": False, "message": "Không tìm thấy hoặc xóa thất bại!"}), 400


@app.route("/api/documents/batch-delete", methods=["POST"])
def batch_delete_documents():
    data = request.get_json() or {}
    ids = data.get("ids", [])
    if not ids:
        return jsonify({"success": False, "message": "Không có văn bản nào được chọn để xóa!"}), 400
    deleted = database.delete_documents(ids)
    return jsonify({"success": True, "message": f"Đã xóa thành công {deleted} văn bản!", "deleted_count": deleted})


# =========================================================================
# API THEO DÕI TIẾN ĐỘ & NHẮC VIỆC
# =========================================================================
@app.route("/api/nhac-viec", methods=["GET"])
def get_nhac_viec():
    status = request.args.get("status", "Tất cả Trạng thái")
    don_vi = request.args.get("don_vi", "")
    vb_chi_dao = request.args.get("vb_chi_dao", "")
    query = request.args.get("query", "").strip()

    tasks, total_count = database.get_theo_doi_chi_dao(
        status=status,
        don_vi=don_vi,
        vb_chi_dao=vb_chi_dao,
        query=query
    )
    try:
        idx = database.build_cross_module_index()
        for t in tasks:
            cl_res = database.resolve_cross_links_for_task(t, index=idx)
            t["cross_vb_chidao"] = cl_res["vb_chidao"]
            t["cross_vb_thuchien"] = cl_res["vb_thuchien"]
    except Exception:
        pass
    stats = database.get_theo_doi_stats()

    return jsonify({
        "success": True,
        "data": tasks,
        "total": total_count,
        "stats": {
            "done": stats.get("done", 0),
            "in_term": stats.get("in_term", 0),
            "near_due": stats.get("near_due", 0),
            "overdue": stats.get("overdue", 0),
            "total": stats.get("total", 0)
        }
    })


@app.route("/api/nhac-viec/<int:task_id>", methods=["GET"])
def get_nhac_viec_detail(task_id):
    task = database.get_theo_doi_by_id(task_id)
    if not task:
        return jsonify({"success": False, "message": "Không tìm thấy nhiệm vụ chỉ đạo!"}), 404
    return jsonify({"success": True, "data": task})


@app.route("/api/nhac-viec/save", methods=["POST"])
@app.route("/api/nhac-viec/update", methods=["POST"])
def save_nhac_viec():
    data = request.json or {}
    noi_dung = data.get("noi_dung_chi_dao") or data.get("y_kien_chi_dao") or ""
    if not noi_dung.strip():
        t_id = data.get("id")
        if t_id:
            old_task = database.get_theo_doi_by_id(t_id)
            if old_task:
                noi_dung = old_task.get("noi_dung_chi_dao", "")

    if not noi_dung.strip():
        return jsonify({"success": False, "message": "Vui lòng nhập nội dung chỉ đạo / nhiệm vụ!"}), 400

    th_val = (data.get("thoi_han") or data.get("ngay_han") or "").strip()
    ck_val = (data.get("chu_ky") or data.get("han_xu_ly") or "01 Lần").strip()
    if ck_val in ("1 Lần", "Một lần"):
        ck_val = "01 Lần"

    # Chuẩn hóa chuỗi thời hạn
    if th_val:
        if ck_val == "Hằng tháng" and th_val.isdigit():
            th_val = f"Trước ngày {th_val} hằng tháng"
        elif ck_val == "Hằng quý" and th_val.isdigit():
            th_val = f"Trước ngày {th_val} hằng quý"
        elif ck_val == "Hằng năm" and re.match(r"^\d{1,2}[/\-]\d{1,2}$", th_val):
            th_val = f"Trước ngày {th_val} hằng năm"
        elif ck_val == "Hằng tuần" and "tuần" not in th_val.lower():
            th_val = f"{th_val} hằng tuần"

    task_payload = {
        "id": data.get("id"),
        "stt": data.get("stt"),
        "noi_dung_chi_dao": noi_dung.strip(),
        "van_ban_chi_dao": (data.get("van_ban_chi_dao") or data.get("so_ky_hieu_vb") or "").strip(),
        "don_vi_duoc_giao": (data.get("don_vi_duoc_giao") or data.get("don_vi") or "").strip(),
        "thoi_han": th_val,
        "chu_ky": ck_val,
        "tien_do": (data.get("tien_do") or data.get("trang_thai_xu_ly") or "Chưa thực hiện").strip(),
        "vb_thuc_hien": (data.get("vb_thuc_hien") or data.get("ket_qua") or data.get("lien_ket") or "").strip(),
        "ghi_chu": (data.get("ghi_chu") or "").strip(),
        "vb_chi_dao_id": data.get("vb_chi_dao_id"),
        "vb_thuc_hien_id": data.get("vb_thuc_hien_id")
    }

    res_id = database.upsert_theo_doi_chi_dao(task_payload)
    return jsonify({
        "success": True,
        "id": res_id,
        "message": "Đã lưu tiến độ thực hiện chỉ đạo thành công!"
    })


@app.route("/api/nhac-viec/delete", methods=["POST"])
def delete_nhac_viec():
    data = request.json or {}
    task_id = data.get("id")
    if not task_id:
        return jsonify({"success": False, "message": "Thiếu mã nhiệm vụ cần xóa!"}), 400

    success = database.delete_theo_doi_chi_dao(task_id)
    if success:
        return jsonify({"success": True, "message": "Đã xóa nhiệm vụ chỉ đạo thành công!"})
    else:
        return jsonify({"success": False, "message": "Không tìm thấy nhiệm vụ chỉ đạo để xóa!"}), 404


@app.route("/api/nhac-viec/options", methods=["GET"])
def get_nhac_viec_options():
    don_vi_list = database.get_distinct_chi_dao_don_vi()
    vb_list = database.get_distinct_vb_chi_dao()
    return jsonify({
        "success": True,
        "don_vi_list": don_vi_list,
        "vb_chi_dao_list": vb_list
    })


@app.route("/api/nhac-viec/export-excel", methods=["GET"])
def export_nhac_viec_excel():
    status = request.args.get("status", "")
    don_vi = request.args.get("don_vi", "")
    vb_chi_dao = request.args.get("vb_chi_dao", "")
    query = request.args.get("query", "").strip()

    tasks, _ = database.get_theo_doi_chi_dao(
        status=status,
        don_vi=don_vi,
        vb_chi_dao=vb_chi_dao,
        query=query,
        limit=10000
    )

    temp_dir = tempfile.gettempdir()
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Bang_Theo_Doi_Tien_Do_Chi_Dao_{now_str}.xlsx"
    filepath = os.path.join(temp_dir, filename)

    excel_exporter.export_theo_doi_chi_dao_to_excel(tasks, filepath)
    return send_file(filepath, as_attachment=True, download_name=filename)


@app.route("/api/nhac-viec/from-document", methods=["POST"])
def create_nhac_viec_from_doc():
    data = request.json or {}
    doc_id = data.get("doc_id")
    if not doc_id:
        return jsonify({"success": False, "message": "Thiếu mã văn bản!"}), 400

    doc = database.get_document_by_id(doc_id)
    if not doc:
        return jsonify({"success": False, "message": "Không tìm thấy văn bản!"}), 404

    sh = doc.get("so_ky_hieu_vb") or doc.get("so_den") or ""
    ty = doc.get("trich_yeu") or ""
    dv = doc.get("don_vi_thuc_hien") or ""
    th = doc.get("ngay_han") or ""

    task_payload = {
        "noi_dung_chi_dao": ty if ty else f"Triển khai thực hiện văn bản số {sh}",
        "van_ban_chi_dao": sh,
        "vb_chi_dao_id": doc_id,
        "don_vi_duoc_giao": dv,
        "thoi_han": th,
        "tien_do": "Chưa thực hiện",
        "vb_thuc_hien": "",
        "ghi_chu": ""
    }
    new_id = database.upsert_theo_doi_chi_dao(task_payload)
    return jsonify({
        "success": True,
        "id": new_id,
        "message": f"Đã tạo nhiệm vụ theo dõi chỉ đạo từ văn bản {sh}!"
    })


# =========================================================================
# API THẨM ĐỊNH VĂN BẢN (DOCUMENT APPRAISAL & VETTING)
# =========================================================================
@app.route("/api/tham-dinh", methods=["GET"])
def get_tham_dinh_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền truy cập Thẩm định văn bản!"}), 403
    status = request.args.get("status", "")
    don_vi = request.args.get("don_vi", "")
    query = request.args.get("query", "").strip()
    limit = int(request.args.get("limit", 100))
    offset = int(request.args.get("offset", 0))

    data, total = database.get_tham_dinh_list(
        status=status,
        don_vi=don_vi,
        query=query,
        limit=limit,
        offset=offset
    )
    try:
        idx = database.build_cross_module_index()
        for d in data:
            pairs = []
            if d.get("so_van_ban_chinh_thuc") and database.normalize_doc_date(d.get("ngay_ban_hanh_chinh_thuc")):
                pairs.append((d.get("so_van_ban_chinh_thuc"), d.get("ngay_ban_hanh_chinh_thuc")))
            if d.get("so_ky_hieu_nguon") and database.normalize_doc_date(d.get("ngay_gui_lan_dau")):
                pairs.append((d.get("so_ky_hieu_nguon"), d.get("ngay_gui_lan_dau")))
            cl = database.find_cross_module_links(
                extra_pairs=pairs,
                exclude=("tham_dinh", d.get("id")),
                index=idx
            ) if pairs else {"links": [], "all_files": [], "has_file": False, "link_count": 0}
            d["cross_links_count"] = cl["link_count"]
            d["cross_has_file"] = cl["has_file"]
            d["cross_files"] = cl["all_files"]
    except Exception:
        pass
    stats = database.get_tham_dinh_stats()
    return jsonify({
        "success": True,
        "documents": data,
        "data": data,
        "total": total,
        "stats": stats
    })


@app.route("/api/tham-dinh/<int:td_id>", methods=["GET"])
def get_tham_dinh_detail_api(td_id):
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền truy cập Thẩm định văn bản!"}), 403
    item = database.get_tham_dinh_by_id(td_id)
    if not item:
        return jsonify({"success": False, "message": "Không tìm thấy hồ sơ thẩm định!"}), 404
    return jsonify({"success": True, "data": item})


@app.route("/api/tham-dinh/save", methods=["POST"])
def save_tham_dinh_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền thực hiện thẩm định văn bản!"}), 403
    data = request.json or request.form or {}
    res_id = database.upsert_tham_dinh(dict(data))
    return jsonify({
        "success": True,
        "id": res_id,
        "message": "Đã lưu hồ sơ thẩm định văn bản thành công!"
    })


@app.route("/api/tham-dinh/<int:td_id>", methods=["DELETE"])
def delete_tham_dinh_api(td_id):
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xóa hồ sơ thẩm định!"}), 403
    ok = database.delete_tham_dinh(td_id)
    if ok:
        return jsonify({"success": True, "message": "Đã xóa hồ sơ thẩm định!"})
    return jsonify({"success": False, "message": "Không tìm thấy hồ sơ để xóa!"}), 404


@app.route("/api/tham-dinh/stats", methods=["GET"])
def get_tham_dinh_stats_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xem thống kê thẩm định!"}), 403
    stats = database.get_tham_dinh_stats()
    return jsonify({"success": True, "stats": stats, "data": stats})


@app.route("/api/tham-dinh/create-from-doc", methods=["POST"])
def create_tham_dinh_from_doc_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền tạo hồ sơ thẩm định!"}), 403
    data = request.json or {}
    doc_id = data.get("doc_id")
    chuyen_vien = data.get("chuyen_vien") or "Lê Minh Hoàng"
    if not doc_id:
        return jsonify({"success": False, "message": "Thiếu mã văn bản nguồn!"}), 400
    res_id = database.create_tham_dinh_from_doc(doc_id, chuyen_vien=chuyen_vien)
    if res_id:
        return jsonify({
            "success": True,
            "id": res_id,
            "message": "Đã tạo hồ sơ thẩm định từ văn bản nguồn thành công!"
        })
    return jsonify({"success": False, "message": "Không thể tạo hồ sơ từ văn bản này!"}), 400


@app.route("/api/tham-dinh/<int:td_id>/add-round", methods=["POST"])
def add_tham_dinh_round_api(td_id):
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền cập nhật vòng thẩm định!"}), 403
    data = request.json or {}
    updated = database.add_tham_dinh_round(td_id, data)
    if updated:
        return jsonify({"success": True, "message": "Đã cập nhật vòng thẩm định thành công!", "document": updated})
    return jsonify({"success": False, "message": "Không thể cập nhật vòng thẩm định!"}), 400


@app.route("/api/tham-dinh/options", methods=["GET"])
def get_tham_dinh_options_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xem tùy chọn thẩm định!"}), 403
    don_vi_list = database.get_distinct_tham_dinh_don_vi()
    all_units = database.get_all_standard_units()
    return jsonify({
        "success": True,
        "don_vi_list": don_vi_list if don_vi_list else all_units,
        "all_units": all_units
    })


@app.route("/api/tham-dinh/export-excel", methods=["GET"])
def export_tham_dinh_excel_api():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xuất Excel thẩm định!"}), 403
    status = request.args.get("status", "")
    don_vi = request.args.get("don_vi", "")
    so_lan = request.args.get("so_lan", "")
    query = request.args.get("query", "").strip()

    res = database.get_tham_dinh_list(
        status=status,
        don_vi=don_vi,
        so_lan=so_lan,
        query=query,
        limit=10000
    )
    dossiers = res[0] if isinstance(res, tuple) else res

    temp_dir = tempfile.gettempdir()
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Quan_Ly_Tham_Dinh_Van_Ban_{now_str}.xlsx"
    filepath = os.path.join(temp_dir, filename)

    excel_exporter.export_tham_dinh_to_excel(dossiers, filepath)
    return send_file(filepath, as_attachment=True, download_name=filename)


@app.route("/api/stats/summary", methods=["GET"])
def get_stats_summary_api():
    """Tổng hợp số lượng của cả 4 Tab phục vụ hiển thị chính xác trên Header Status."""
    _, web_total = database.search_documents(source_type="web", limit=1)
    _, file_total = database.search_documents(source_type="file", limit=1)
    td_stats = database.get_tham_dinh_stats()
    td_tasks_stats = database.get_theo_doi_stats()

    return jsonify({
        "success": True,
        "tab_web": web_total,
        "tab_file": file_total,
        "tab_tham_dinh": td_stats.get("total", 0),
        "tab_tasks": td_tasks_stats.get("total", 0),
        "tab_web_count": web_total,
        "tab_file_count": file_total,
        "tab_tham_dinh_count": td_stats.get("total", 0),
        "tab_tasks_count": td_tasks_stats.get("total", 0)
    })


@app.route("/api/related-documents", methods=["GET"])
def get_related_documents():
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, so_ky_hieu_vb, so_den, so_di, loai_vb, trich_yeu, don_vi_gui, ngay_ban_hanh 
        FROM van_ban 
        WHERE (so_ky_hieu_vb IS NOT NULL AND so_ky_hieu_vb != '') 
           OR (so_den IS NOT NULL AND so_den != '') 
           OR (so_di IS NOT NULL AND so_di != '')
        ORDER BY id DESC
    """)
    rows = cursor.fetchall()
    docs = [dict(r) for r in rows]
    conn.close()
    return jsonify({"success": True, "data": docs})


@app.route("/api/loai-vb-options", methods=["GET"])
def get_loai_vb_options():
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT loai_vb FROM van_ban WHERE loai_vb IS NOT NULL AND loai_vb != ''")
    default_types = ["Công văn", "Quyết định", "Báo cáo", "Kế hoạch", "Tờ trình", "Thông báo", "Hướng dẫn", "Chỉ thị", "Nghị quyết", "Quy chế", "Kết luận", "Biên bản", "Chương trình", "Đề án", "Phương án"]
    db_types = [r[0] for r in cursor.fetchall()]
    all_types = sorted(list(set(default_types + db_types)))
    conn.close()
    return jsonify({"success": True, "data": all_types})


@app.route("/api/settings", methods=["GET"])
def get_settings():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền truy cập Cài đặt!"}), 403
    return jsonify({"success": True, "settings": database.get_all_settings()})


@app.route("/api/settings", methods=["POST"])
def update_settings():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền thay đổi Cài đặt!"}), 403
    data = request.json or {}
    for k, v in data.items():
        database.set_setting(k, str(v))
    return jsonify({"success": True, "message": "Đã lưu cấu hình hệ thống thành công!"})


# =========================================================================
# API BÁO CÁO THỐNG KÊ
# =========================================================================
@app.route("/api/stats")
def stats_endpoint():
    source_type = request.args.get("source_type", "").strip()
    account = request.args.get("account", "").strip()
    return jsonify({
        "success": True,
        "stats": database.get_statistics(source_type=source_type, account=account)
    })


# =========================================================================
# API QUẢN LÝ THƯ MỤC QUÉT (FOLDER MONITORING)
# =========================================================================
@app.route("/api/folders", methods=["GET"])
def list_folders():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền truy cập!"}), 403
    folders = database.get_scan_folders()
    return jsonify({"success": True, "data": folders})


@app.route("/api/folders", methods=["POST"])
def add_folder():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền thêm thư mục!"}), 403
    data = request.json or {}
    p = data.get("path")
    if not p:
        return jsonify({"success": False, "message": "Chưa nhập đường dẫn thư mục!"}), 400
    database.add_scan_folder(p)
    return jsonify({"success": True, "message": "Đã thêm thư mục theo dõi!"})


@app.route("/api/folders/<int:folder_id>", methods=["DELETE"])
def delete_folder(folder_id):
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xóa thư mục!"}), 403
    database.remove_scan_folder(folder_id)
    return jsonify({"success": True, "message": "Đã ngừng theo dõi thư mục!"})


@app.route("/api/folders/scan", methods=["POST"])
def scan_folders_now():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền quét thư mục!"}), 403
    logs = []
    res = file_scanner.scan_all_monitored_folders(log_callback=lambda m: logs.append(m))
    res["logs"] = logs
    res["success"] = True
    return jsonify(res)


# =========================================================================
# API ĐỒNG BỘ PORTAL VBDH (SELENIUM EDGE SCRAPER & CLIPBOARD)
# =========================================================================
@app.route("/api/accounts", methods=["GET"])
def list_accounts():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xem tài khoản!"}), 403
    return jsonify({"success": True, "data": database.get_all_accounts(include_doc_count=True)})


@app.route("/api/accounts/save", methods=["POST"])
def save_account_endpoint():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền cấu hình tài khoản!"}), 403
    data = request.json or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    full_name = data.get("full_name", "").strip()
    enabled = int(data.get("enabled", 1))
    if not username:
        return jsonify({"success": False, "message": "Tên tài khoản không được để trống!"}), 400
    if not password:
        return jsonify({"success": False, "message": "Mật khẩu không được để trống!"}), 400
    database.save_account(username, password, full_name, enabled)
    return jsonify({"success": True, "message": f"Đã lưu thông tin tài khoản '{username}'!"})


@app.route("/api/accounts/delete", methods=["POST"])
def delete_account_endpoint():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xóa tài khoản!"}), 403
    data = request.json or {}
    acc_id = data.get("id")
    username = data.get("username", "").strip()
    if not acc_id and not username:
        return jsonify({"success": False, "message": "Thiếu thông tin tài khoản cần xóa!"}), 400

    if not acc_id and username:
        conn = database.get_connection()
        c = conn.cursor()
        c.execute("SELECT id FROM accounts WHERE username = ?", (username,))
        row = c.fetchone()
        conn.close()
        if row:
            acc_id = row[0]

    if acc_id:
        database.delete_account(acc_id)
        return jsonify({"success": True, "message": f"Đã xóa tài khoản '{username or acc_id}'!"})
    return jsonify({"success": False, "message": "Không tìm thấy tài khoản cần xóa!"}), 404


@app.route("/api/sync/start", methods=["POST"])
def start_sync():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền chạy quét đồng bộ!"}), 403
    global sync_running, current_scraper, abort_event
    with sync_lock:
        if sync_running:
            return jsonify({"success": False, "message": "Tiến trình quét đang hoạt động!"}), 400
        sync_running = True

    data = request.json or {}
    target_accounts = data.get("accounts", [])
    headless = bool(data.get("headless", False))
    stop_dups = bool(data.get("stop_on_duplicates", True))

    abort_event.clear()

    def run_worker():
        global sync_running, current_scraper
        try:
            web_log_callback("[*] Khởi động động cơ cào Selenium VBDH...", "INFO")
            current_scraper = scraper.VBDHScraper(
                log_callback=web_log_callback,
                headless=headless,
                abort_event=abort_event
            )
            # Khởi tạo trình duyệt
            current_scraper.start_browser()

            all_accounts = database.get_all_accounts()
            if target_accounts:
                acc_to_run = [a for a in all_accounts if a['username'] in target_accounts]
            else:
                acc_to_run = [a for a in all_accounts if a.get('enabled', 1)]

            for idx, acc in enumerate(acc_to_run, start=1):
                if abort_event.is_set():
                    web_log_callback("[!] Đã nhận tín hiệu dừng từ người dùng.", "WARNING")
                    break

                u = acc['username']
                p = acc['password']
                web_log_callback(f"[*] [{idx}/{len(acc_to_run)}] Đăng nhập tài khoản: {u}...", "INFO")

                ok = current_scraper.login(u, p)
                if not ok:
                    web_log_callback(f"[-] Đăng nhập thất bại: {u}", "ERROR")
                    database.update_account_status(u, "Đăng nhập thất bại")
                    database.log_sync_history(u, "FAIL", 0, 0, 0, "Đăng nhập thất bại")
                    continue

                database.update_account_status(u, "Đang quét...")
                st = current_scraper.scrape_all(
                    username=u,
                    stop_on_duplicates=stop_dups
                )

                web_log_callback(f"[+] Hoàn tất tài khoản {u}: Mới={st['new_count']}, Cập nhật={st['updated_count']}", "SUCCESS")
                database.update_account_status(u, f"Thành công (+{st['new_count']} mới)")
                database.log_sync_history(u, "SUCCESS", st['new_count'], st['updated_count'], st['skipped_count'], "Đồng bộ thành công")

                # Đăng xuất dọn phiên trước khi sang tài khoản tiếp theo
                current_scraper.logout()
                if hasattr(current_scraper, "human_delay"):
                    current_scraper.human_delay(2.0, 3.5)
                else:
                    time.sleep(2)

            web_log_callback("[✓] Toàn bộ chu trình quét đã hoàn tất!", "SUCCESS")
        except Exception as e:
            web_log_callback(f"[!] Lỗi tiến trình cào: {e}", "ERROR")
        finally:
            if current_scraper:
                try:
                    current_scraper.quit()
                except Exception:
                    pass
                current_scraper = None
            with sync_lock:
                sync_running = False

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()
    return jsonify({"success": True, "message": "Đã bắt đầu tiến trình quét ngầm!"})


@app.route("/api/sync/stop", methods=["POST"])
def stop_sync():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền dừng quét!"}), 403
    global abort_event
    abort_event.set()
    web_log_callback("[!] Đã yêu cầu dừng tiến trình quét...", "WARNING")
    return jsonify({"success": True, "message": "Đã gửi lệnh dừng tiến trình!"})


@app.route("/api/sync/status")
def sync_status():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xem trạng thái quét!"}), 403
    with sync_lock:
        logs_list = list(sync_logs)
        running = sync_running
    return jsonify({
        "running": running,
        "logs": logs_list
    })


@app.route("/api/sync/paste", methods=["POST"])
def paste_clipboard():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền dán dữ liệu VBDH!"}), 403
    data = request.json or {}
    text = data.get("raw_text", "")
    account = data.get("account", "leminhhoang.doi3.pv01")

    if not text:
        return jsonify({"success": False, "message": "Nội dung dán trống!"}), 400

    docs = scraper.parse_raw_text(text)
    if not docs:
        return jsonify({"success": False, "message": "Không tìm thấy cấu trúc bảng văn bản trong văn bản đã dán!"}), 400

    new_cnt, upd_cnt, skp_cnt = 0, 0, 0
    for d in docs:
        res_type, _ = database.upsert_document(d, account_used=account)
        if res_type == "NEW":
            new_cnt += 1
        elif res_type == "UPDATED":
            upd_cnt += 1
        else:
            skp_cnt += 1

    return jsonify({
        "success": True,
        "message": f"Đã nhập dữ liệu thành công! Mới: {new_cnt}, Cập nhật: {upd_cnt}, Bỏ qua: {skp_cnt}",
        "new_count": new_cnt,
        "updated_count": upd_cnt,
        "skipped_count": skp_cnt
    })


@app.route("/api/sync/history")
def sync_history():
    if not is_minhhoang_session():
        return jsonify({"success": False, "message": "Chỉ tài khoản minhhoang mới có quyền xem lịch sử quét!"}), 403
    return jsonify({"success": True, "data": database.get_sync_history()})


# =========================================================================
# API MỞ FILE TRÊN MÁY TÍNH & XUẤT BÁO CÁO
# =========================================================================
@app.route("/api/open-file", methods=["POST"])
def open_local_file():
    data = request.json or {}
    fpath = data.get("file_path")
    resolved = database.resolve_existing_file_path(fpath)
    if not resolved or not os.path.exists(resolved):
        return jsonify({"success": False, "message": "Tệp không tồn tại trên máy tính!"}), 404

    try:
        if sys.platform == "win32":
            os.startfile(resolved)
            return jsonify({"success": True, "message": "Đã mở tệp trên máy tính!"})
        else:
            return jsonify({"success": False, "message": "Chức năng chỉ hỗ trợ hệ điều hành Windows!"}), 400
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@app.route("/api/cross-links", methods=["GET", "POST"])
def api_cross_links():
    """API tra cứu liên kết đồng bộ giữa 5 tab theo (Số hiệu, Ngày ban hành)."""
    if request.method == "POST":
        params = request.json or {}
    else:
        params = request.args

    code = (params.get("code") or "").strip()
    date_str = (params.get("date") or "").strip()
    tab = (params.get("tab") or "").strip()
    item_id = params.get("id")
    allow_fallback = str(params.get("allow_fallback", "")).lower() in ("1", "true", "yes")

    if tab == "tasks" and item_id:
        task = database.get_theo_doi_by_id(int(item_id))
        if not task:
            return jsonify({"success": False, "message": "Không tìm thấy công việc!"}), 404
        res = database.resolve_cross_links_for_task(task)
        combined_links = res["vb_chidao"]["links"] + res["vb_thuchien"]["links"]
        seen = set()
        dedup_links = []
        for l in combined_links:
            k = (l.get("tab"), str(l.get("id")))
            if k not in seen:
                seen.add(k)
                dedup_links.append(l)
        combined_files = res["vb_chidao"]["all_files"] + res["vb_thuchien"]["all_files"]
        return jsonify({
            "success": True,
            "links": dedup_links,
            "all_files": combined_files,
            "has_file": len(combined_files) > 0,
            "link_count": len(dedup_links),
            "vb_chidao": res["vb_chidao"],
            "vb_thuchien": res["vb_thuchien"]
        })

    if tab == "tham_dinh" and item_id:
        td = database.get_tham_dinh_by_id(int(item_id))
        if not td:
            return jsonify({"success": False, "message": "Không tìm thấy hồ sơ thẩm định!"}), 404
        pairs = []
        if td.get("so_van_ban_chinh_thuc") and database.normalize_doc_date(td.get("ngay_ban_hanh_chinh_thuc")):
            pairs.append((td.get("so_van_ban_chinh_thuc"), td.get("ngay_ban_hanh_chinh_thuc")))
        if td.get("so_ky_hieu_nguon") and database.normalize_doc_date(td.get("ngay_gui_lan_dau")):
            pairs.append((td.get("so_ky_hieu_nguon"), td.get("ngay_gui_lan_dau")))
        res = database.find_cross_module_links(extra_pairs=pairs, exclude=("tham_dinh", td.get("id")))
        return jsonify({"success": True, **res})

    exclude = (tab, item_id) if (tab and item_id) else None
    res = database.find_cross_module_links(
        code=code,
        date_str=date_str,
        allow_code_fallback_for_empty_date=allow_fallback,
        exclude=exclude
    )
    return jsonify({"success": True, **res})


@app.route("/api/export/excel")
def export_excel():
    query = request.args.get("query", "").strip()
    do_mat = request.args.get("do_mat", "")
    trang_thai_vb = request.args.get("trang_thai_vb", "")
    phan_loai = request.args.get("phan_loai", "")
    cap_van_ban = request.args.get("cap_van_ban", "")
    don_vi_gui = request.args.get("don_vi_gui", "")
    account = request.args.get("account", "").strip()
    source_type = request.args.get("source_type", "").strip()
    from_date = request.args.get("from_date", "")
    to_date = request.args.get("to_date", "")
    loai_vb = request.args.get("loai_vb", "")

    if not account or "tất cả" in account.lower():
        account_filter = ""
        account_label = "Tất cả tài khoản"
        filename_prefix = "Danh_Muc_Van_Ban_TatCaTaiKhoan"
    else:
        account_filter = account
        account_label = account
        filename_prefix = f"Danh_Muc_Van_Ban_{account.replace('.', '_')}"

    docs, _ = database.search_documents(
        query=query,
        do_mat=do_mat,
        trang_thai_vb=trang_thai_vb,
        phan_loai=phan_loai,
        cap_van_ban=cap_van_ban,
        don_vi_gui=don_vi_gui,
        account=account_filter,
        source_type=source_type,
        from_date=from_date,
        to_date=to_date,
        loai_vb=loai_vb,
        limit=10000
    )

    temp_dir = tempfile.gettempdir()
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{now_str}.xlsx"
    filepath = os.path.join(temp_dir, filename)

    excel_exporter.export_documents_to_excel(docs, filepath, account_label=account_label)
    return send_file(filepath, as_attachment=True, download_name=filename)


@app.route("/api/export/csv")
def export_csv():
    query = request.args.get("query", "").strip()
    do_mat = request.args.get("do_mat", "")
    trang_thai_vb = request.args.get("trang_thai_vb", "")
    phan_loai = request.args.get("phan_loai", "")
    don_vi_gui = request.args.get("don_vi_gui", "")
    account = request.args.get("account", "").strip()
    source_type = request.args.get("source_type", "").strip()
    from_date = request.args.get("from_date", "")
    to_date = request.args.get("to_date", "")
    loai_vb = request.args.get("loai_vb", "")

    if not account or "tất cả" in account.lower():
        account_filter = ""
        filename_prefix = "Danh_Muc_Van_Ban_TatCaTaiKhoan"
    else:
        account_filter = account
        filename_prefix = f"Danh_Muc_Van_Ban_{account.replace('.', '_')}"

    docs, _ = database.search_documents(
        query=query,
        do_mat=do_mat,
        trang_thai_vb=trang_thai_vb,
        phan_loai=phan_loai,
        don_vi_gui=don_vi_gui,
        account=account_filter,
        source_type=source_type,
        from_date=from_date,
        to_date=to_date,
        loai_vb=loai_vb,
        limit=10000
    )

    temp_dir = tempfile.gettempdir()
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{now_str}.csv"
    filepath = os.path.join(temp_dir, filename)

    excel_exporter.export_documents_to_csv(docs, filepath)
    return send_file(filepath, as_attachment=True, download_name=filename)


    excel_exporter.export_documents_to_csv(docs, filepath)
    return send_file(filepath, as_attachment=True, download_name=filename)


# =========================================================================
# LEXMASTER PRO - TRA CỨU VĂN BẢN PHÁP LUẬT (Tích hợp module)
# =========================================================================
if LEXMASTER_AVAILABLE:
    import uuid
    from werkzeug.utils import secure_filename
    from flask import Response as FlaskResponse

    @app.route('/lexmaster/')
    @app.route('/lexmaster')
    def lm_dashboard():
        """LexMaster: Trang chủ Dashboard tổng quan và thống kê."""
        stats = lm_get_stats()
        recent = lm_list_documents(limit=6)
        return render_template(
            'lexmaster_dashboard.html',
            stats=stats,
            recent_docs=recent['items'],
            doc_types=LM_DOC_TYPES,
            issuers=LM_ISSUERS
        )

    @app.route('/lexmaster/search')
    def lm_search_page():
        """LexMaster: Trang tra cứu chuyên sâu."""
        query = request.args.get('q', '').strip()
        doc_type = request.args.get('doc_type', '')
        issuer = request.args.get('issuer', '')
        status = request.args.get('status', '')
        year = request.args.get('year', '')
        unit_filter = request.args.get('unit_filter', '')
        page = int(request.args.get('page', 1))
        limit = 20
        offset = (page - 1) * limit

        search_data = {"total": 0, "results": [], "keyword": query}
        if query:
            search_data = lm_search_legal_provisions(
                keyword=query, doc_type=doc_type or None, issuer=issuer or None,
                status=status or None, year=year or None, unit_filter=unit_filter or None,
                limit=limit, offset=offset
            )
        total_pages = (search_data['total'] + limit - 1) // limit if search_data['total'] > 0 else 1
        return render_template(
            'lexmaster_search.html', query=query, doc_type=doc_type, issuer=issuer,
            status=status, year=year, unit_filter=unit_filter,
            results=search_data['results'], total=search_data['total'],
            total_matches=search_data.get('total_matches', 0), current_page=page,
            total_pages=total_pages, doc_types=LM_DOC_TYPES, issuers=LM_ISSUERS
        )

    @app.route('/lexmaster/tracking')
    def lm_tracking_page():
        """LexMaster: Trang theo dõi và rà soát hiệu lực văn bản."""
        status = request.args.get('status', '')
        doc_type = request.args.get('doc_type', '')
        issuer = request.args.get('issuer', '')
        search_q = request.args.get('q', '')
        page = int(request.args.get('page', 1))
        limit = 20
        offset = (page - 1) * limit
        data = lm_list_documents(doc_type=doc_type or None, issuer=issuer or None,
                                  status=status or None, search_q=search_q or None,
                                  limit=limit, offset=offset)
        stats = lm_get_stats()
        total_pages = (data['total'] + limit - 1) // limit if data['total'] > 0 else 1
        return render_template(
            'lexmaster_tracking.html', documents=data['items'], total=data['total'],
            stats=stats, current_page=page, total_pages=total_pages, status=status,
            doc_type=doc_type, issuer=issuer, search_q=search_q,
            doc_types=LM_DOC_TYPES, issuers=LM_ISSUERS
        )

    @app.route('/lexmaster/documents')
    def lm_documents_page():
        """LexMaster: Trang danh mục kho văn bản."""
        doc_type = request.args.get('doc_type', '')
        issuer = request.args.get('issuer', '')
        status = request.args.get('status', '')
        search_q = request.args.get('q', '')
        page = int(request.args.get('page', 1))
        limit = 15
        offset = (page - 1) * limit
        data = lm_list_documents(doc_type=doc_type or None, issuer=issuer or None,
                                  status=status or None, search_q=search_q or None,
                                  limit=limit, offset=offset)
        try:
            idx = database.build_cross_module_index()
            for item in data['items']:
                cl = database.find_cross_module_links(
                    code=item.get('code') or '',
                    date_str=item.get('issue_date') or '',
                    exclude=('qppl', item.get('id')),
                    index=idx
                )
                item['cross_links'] = cl
        except Exception:
            pass
        total_pages = (data['total'] + limit - 1) // limit if data['total'] > 0 else 1
        return render_template(
            'lexmaster_documents.html', documents=data['items'], total=data['total'],
            current_page=page, total_pages=total_pages, doc_type=doc_type, issuer=issuer,
            status=status, search_q=search_q, doc_types=LM_DOC_TYPES, issuers=LM_ISSUERS
        )

    @app.route('/lexmaster/document/<int:doc_id>')
    def lm_document_detail(doc_id: int):
        """LexMaster: Trang chi tiết văn bản."""
        doc = lm_get_document_by_id(doc_id)
        if not doc:
            return "Không tìm thấy văn bản", 404
        hierarchy = lm_get_document_hierarchy(doc_id)
        svg_mindmap = lm_generate_svg_mindmap(hierarchy, doc)
        legal_view = lm_build_official_legal_view(doc, hierarchy)
        eff_info = lm_detect_effectiveness_and_relations(hierarchy, doc.get('full_text') or '')
        try:
            cross_links = database.find_cross_module_links(
                code=doc.get('code') or '',
                date_str=doc.get('issue_date') or '',
                exclude=('qppl', doc_id)
            )
        except Exception:
            cross_links = {"links": [], "all_files": [], "has_file": False, "link_count": 0}
        file_types = [f['file_type'] for f in doc.get('files', [])]
        if 'docx' in file_types:
            source_priority = "Bản Word (.docx) - Ưu tiên cao nhất"
            source_badge_color = "emerald"
        elif 'pdf' in file_types:
            source_priority = "Bản PDF (.pdf) - Cần đối soát nếu có bản Word"
            source_badge_color = "sky"
        else:
            source_priority = "Dữ liệu nhập nội bộ"
            source_badge_color = "slate"
        return render_template(
            'lexmaster_document_detail.html', doc=doc, hierarchy=hierarchy,
            legal_view=legal_view, svg_mindmap=svg_mindmap, eff_info=eff_info,
            cross_links=cross_links,
            source_priority=source_priority, source_badge_color=source_badge_color
        )

    @app.route('/lexmaster/document/<int:doc_id>/mindmap.svg')
    def lm_document_mindmap_svg(doc_id: int):
        """LexMaster: Tải SVG Mindmap văn bản."""
        import re as _re
        doc = lm_get_document_by_id(doc_id)
        if not doc:
            return "Không tìm thấy văn bản", 404
        hierarchy = lm_get_document_hierarchy(doc_id)
        svg_content = lm_generate_svg_mindmap(hierarchy, doc)
        filename = f"Mindmap_{_re.sub(r'[^a-zA-Z0-9_-]', '_', doc.get('code', 'vanban'))}.svg"
        return FlaskResponse(svg_content, mimetype="image/svg+xml",
                             headers={"Content-Disposition": f"attachment; filename={filename}"})

    @app.route('/lexmaster/upload')
    def lm_upload_page():
        """LexMaster: Trang thêm mới / upload văn bản."""
        return render_template('lexmaster_upload.html', doc_types=LM_DOC_TYPES, issuers=LM_ISSUERS)

    @app.route('/lexmaster/mindmap-studio')
    def lm_mindmap_studio():
        """LexMaster: Studio tạo sơ đồ Mindmap độc lập."""
        return render_template('lexmaster_mindmap_studio.html')

    @app.route('/lexmaster/api/search')
    def lm_api_search():
        """LexMaster API: Tìm kiếm điều, khoản."""
        query = request.args.get('q', '').strip()
        res = lm_search_legal_provisions(
            keyword=query,
            doc_type=request.args.get('doc_type'),
            issuer=request.args.get('issuer'),
            status=request.args.get('status'),
            year=request.args.get('year'),
            unit_filter=request.args.get('unit_filter'),
            limit=int(request.args.get('limit', 50)),
            offset=int(request.args.get('offset', 0))
        )
        return jsonify(res)

    @app.route('/lexmaster/api/document/<int:doc_id>/tree')
    def lm_api_document_tree(doc_id: int):
        """LexMaster API: Cây phân cấp JSON cho mindmap."""
        doc = lm_get_document_by_id(doc_id)
        if not doc:
            return jsonify({"error": "Not found"}), 404
        hierarchy = lm_get_document_hierarchy(doc_id)
        tree = lm_build_tree_structure(hierarchy, doc)
        return jsonify(tree)

    def _lm_safe_upload_name(orig_name: str) -> tuple[str, str]:
        """Tạo tên file an toàn giữ nguyên phần mở rộng ngay cả khi tên gốc là tiếng Việt có dấu."""
        ext = os.path.splitext(orig_name or "")[1].lower()
        cleaned = secure_filename(orig_name or "")
        if not cleaned or (ext and not cleaned.lower().endswith(ext)):
            cleaned = f"doc{ext}"
        return f"{uuid.uuid4().hex[:10]}_{cleaned}", ext

    @app.route('/lexmaster/api/document/preview', methods=['POST'])
    def lm_api_document_preview():
        """LexMaster API: Xem trước phân tích văn bản."""
        try:
            os.makedirs(LM_UPLOAD_DIR, exist_ok=True)
            uploaded_files = request.files.getlist('files')
            manual_text = request.form.get('manual_text', '')
            saved_files = []
            for f in uploaded_files:
                if f and f.filename:
                    orig_name = f.filename
                    safe_name, ext = _lm_safe_upload_name(orig_name)
                    save_path = os.path.join(LM_UPLOAD_DIR, safe_name)
                    f.save(save_path)
                    file_type = 'pdf' if ext == '.pdf' else ('docx' if ext in ('.docx', '.doc') else ('image' if ext in ('.jpg', '.jpeg', '.png') else 'other'))
                    saved_files.append({"original_filename": orig_name, "file_path": save_path,
                                        "file_type": file_type, "file_size": os.path.getsize(save_path),
                                        "is_primary": 1 if file_type == 'pdf' else 0})
            manual_meta = {
                "code": request.form.get('code', ''), "title": request.form.get('title', ''),
                "doc_type": request.form.get('doc_type', ''), "issuer": request.form.get('issuer', ''),
                "signer": request.form.get('signer', ''), "issue_date": request.form.get('issue_date', ''),
                "effective_date": request.form.get('effective_date', ''), "status": request.form.get('status', 'Còn hiệu lực'),
                "domain": request.form.get('domain', ''), "summary": request.form.get('summary', ''),
                "notes": request.form.get('notes', ''), "manual_text": manual_text
            }
            meta, units = lm_process_uploaded_document_files(saved_files, manual_meta)
            svg_preview = lm_generate_svg_mindmap(units, meta)
            return jsonify({"success": True, "metadata": meta, "units": units, "units_count": len(units),
                            "articles_count": sum(1 for u in units if u.get('unit_type') == 'article'),
                            "clauses_count": sum(1 for u in units if u.get('unit_type') == 'clause'),
                            "chapters_count": sum(1 for u in units if u.get('unit_type') in ('chapter', 'part')),
                            "files": saved_files, "svg_mindmap": svg_preview})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route('/lexmaster/api/document/save', methods=['POST'])
    def lm_api_document_save():
        """LexMaster API: Lưu văn bản chính thức."""
        try:
            data = request.json or {}
            meta = data.get('metadata', {})
            units = data.get('units', [])
            files = data.get('files', [])
            if not meta.get('title'):
                return jsonify({"success": False, "error": "Vui lòng nhập trích yếu văn bản"}), 400
            doc_id = lm_insert_document(meta)
            for f in files:
                lm_add_document_file(doc_id=doc_id, file_path=f.get('file_path', ''),
                                      original_filename=f.get('original_filename', ''),
                                      file_type=f.get('file_type', 'other'),
                                      is_primary=f.get('is_primary', 0), file_size=f.get('file_size', 0))
            if units:
                lm_insert_legal_units(doc_id, units)
            return jsonify({"success": True, "doc_id": doc_id})
        except Exception as e:
            return jsonify({"success": False, "error": f"Lỗi lưu văn bản: {e}"}), 500

    @app.route('/lexmaster/api/document/<int:doc_id>/status', methods=['POST'])
    def lm_api_update_document_status(doc_id: int):
        """LexMaster API: Cập nhật tình trạng văn bản."""
        data = request.json or {}
        status = data.get('status')
        if not status:
            return jsonify({"success": False, "error": "Thiếu trạng thái"}), 400
        success = lm_update_document_status(doc_id, status, data.get('notes'), data.get('expire_date'))
        return jsonify({"success": success})

    @app.route('/lexmaster/api/document/<int:doc_id>/attach-file', methods=['POST'])
    def lm_api_attach_file_to_document(doc_id: int):
        """LexMaster API: Đính kèm thêm file vào văn bản."""
        try:
            os.makedirs(LM_UPLOAD_DIR, exist_ok=True)
            f = request.files.get('file')
            if not f or not f.filename:
                return jsonify({"success": False, "error": "Chưa chọn file"}), 400
            orig_name = f.filename
            safe_name, ext = _lm_safe_upload_name(orig_name)
            save_path = os.path.join(LM_UPLOAD_DIR, safe_name)
            f.save(save_path)
            file_type = 'pdf' if ext == '.pdf' else ('docx' if ext in ('.docx', '.doc') else ('svg' if ext == '.svg' else ('image' if ext in ('.png', '.jpg', '.jpeg') else 'other')))
            file_id = lm_add_document_file(doc_id=doc_id, file_path=save_path, original_filename=orig_name,
                                            file_type=file_type, is_primary=1 if file_type in ('pdf', 'docx') else 0,
                                            file_size=os.path.getsize(save_path))
            reindexed = False
            message = "Đính kèm tệp thành công."
            if file_type == 'docx':
                try:
                    word_text = lm_extract_text_from_docx(save_path)
                    if word_text:
                        new_units = lm_parse_legal_text(word_text)
                        if new_units:
                            lm_insert_legal_units(doc_id, new_units)
                            lm_update_document(doc_id, {"full_text": word_text})
                            reindexed = True
                            message = "Đã đính kèm file Word và tự động tái đối soát!"
                except Exception as e:
                    message = f"Đính kèm thành công (Lỗi bóc tách: {e})"
            return jsonify({"success": True, "file_id": file_id, "file_type": file_type,
                            "reindexed": reindexed, "message": message})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

    @app.route('/lexmaster/api/document/<int:doc_id>/file/<int:file_id>', methods=['DELETE'])
    def lm_api_delete_document_file(doc_id: int, file_id: int):
        """LexMaster API: Xóa file đính kèm."""
        conn = lm_get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT file_path FROM document_files WHERE id = ? AND doc_id = ?", (file_id, doc_id))
        row = cursor.fetchone()
        if row and row['file_path'] and os.path.exists(row['file_path']):
            try:
                os.remove(row['file_path'])
            except Exception:
                pass
        cursor.execute("DELETE FROM document_files WHERE id = ? AND doc_id = ?", (file_id, doc_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    @app.route('/lexmaster/api/document/<int:doc_id>/update-metadata', methods=['POST'])
    def lm_api_update_document_metadata(doc_id: int):
        """LexMaster API: Cập nhật metadata văn bản."""
        data = request.json or {}
        conn = lm_get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE documents SET signer = COALESCE(?, signer),
                effective_date = COALESCE(?, effective_date), expire_date = COALESCE(?, expire_date),
                status = COALESCE(?, status), notes = COALESCE(?, notes), issuer = COALESCE(?, issuer),
                updated_at = CURRENT_TIMESTAMP WHERE id = ?
        """, (data.get('signer'), data.get('effective_date'), data.get('expire_date'),
              data.get('status'), data.get('notes'), data.get('issuer'), doc_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    @app.route('/lexmaster/api/document/<int:doc_id>', methods=['DELETE'])
    def lm_api_delete_document(doc_id: int):
        """LexMaster API: Xóa văn bản."""
        success = lm_delete_document(doc_id)
        return jsonify({"success": success})

    @app.route('/lexmaster/api/mindmap/generate-from-raw', methods=['POST'])
    def lm_api_mindmap_generate_raw():
        """LexMaster API: Sinh Mindmap từ text hoặc file."""
        try:
            os.makedirs(LM_UPLOAD_DIR, exist_ok=True)
            text = ""
            f = request.files.get('file')
            if f and f.filename:
                safe_name, ext = _lm_safe_upload_name(f.filename)
                temp_path = os.path.join(LM_UPLOAD_DIR, f"temp_{safe_name}")
                f.save(temp_path)
                try:
                    if ext in ('.docx', '.doc'):
                        text = lm_extract_text_from_docx(temp_path)
                    elif ext == '.pdf':
                        text = lm_extract_text_from_pdf(temp_path)
                finally:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
            else:
                text = request.form.get('text', '')
            meta = lm_detect_metadata(text)
            if request.form.get('title'):
                meta['title'] = request.form.get('title')
            if request.form.get('code'):
                meta['code'] = request.form.get('code')
            units = lm_parse_legal_text(text)
            svg = lm_generate_svg_mindmap(units, meta)
            tree = lm_build_tree_structure(units, meta)
            return jsonify({"success": True, "metadata": meta, "units_count": len(units),
                            "articles_count": sum(1 for u in units if u.get('unit_type') == 'article'),
                            "svg": svg, "tree": tree})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route('/lexmaster/files/<path:filename>')
    def lm_serve_file(filename):
        """LexMaster: Tải hoặc xem file đính kèm."""
        return send_from_directory(LM_UPLOAD_DIR, filename)

    @app.route('/lexmaster/api/congbao-source-info', methods=['GET'])
    def lm_api_congbao_source_info():
        """Kiểm tra thông tin CSDL Công báo Chính phủ mặc định trên máy."""
        try:
            from lexmaster_backend.congbao_importer import DEFAULT_CONGBAO_DB, inspect_congbao_db
            info = inspect_congbao_db(DEFAULT_CONGBAO_DB)
            return jsonify({"success": True, **info})
        except Exception as e:
            return jsonify({"success": False, "exists": False, "error": str(e)}), 500

    @app.route('/lexmaster/api/import-congbao-db', methods=['POST'])
    def lm_api_import_congbao_db():
        """Nhập dữ liệu từ tệp CSDL congbao.db (upload hoặc đường dẫn cục bộ) vào Văn bản QPPL."""
        temp_db_path = None
        try:
            from lexmaster_backend.congbao_importer import DEFAULT_CONGBAO_DB, import_congbao_to_qppl
            filter_mode = (request.form.get('filter_mode') or 'all').strip().lower()
            if filter_mode not in ('all', 'police'):
                filter_mode = 'all'

            db_file = request.files.get('db_file')
            if db_file and db_file.filename:
                temp_db_path = os.path.join(tempfile.gettempdir(), f"congbao_import_{uuid.uuid4().hex}.db")
                db_file.save(temp_db_path)
                source_path = temp_db_path
            else:
                req_path = (request.form.get('db_path') or '').strip()
                source_path = req_path if req_path else DEFAULT_CONGBAO_DB

            stats = import_congbao_to_qppl(source_path, filter_mode=filter_mode)
            msg = (
                f"Đã nhập thành công từ Công báo: Thêm mới {stats['added']} văn bản, "
                f"Cập nhật {stats['updated']} văn bản, Lập chỉ mục {stats['units_indexed']} điều/khoản."
            )
            return jsonify({"success": True, "stats": stats, "message": msg})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400
        finally:
            if temp_db_path and os.path.exists(temp_db_path):
                try:
                    os.remove(temp_db_path)
                except Exception:
                    pass

    @app.route('/lexmaster/api/open-linked-file', methods=['POST'])
    def lm_open_linked_file():
        """Mở tệp đính kèm từ bất kỳ phân hệ nào được liên kết sang QPPL."""
        data = request.json or {}
        fpath = data.get("file_path") or ""
        resolved = database.resolve_existing_file_path(fpath)
        if not resolved or not os.path.exists(resolved):
            return jsonify({"success": False, "message": "Tệp không tồn tại trên máy tính!"}), 404
        try:
            if sys.platform == "win32":
                os.startfile(resolved)
                return jsonify({"success": True, "message": "Đã mở tệp trên máy tính!"})
            return jsonify({"success": False, "message": "Chỉ hỗ trợ hệ điều hành Windows!"}), 400
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500


@app.errorhandler(404)
def handle_404_error(e):
    if request.path.startswith("/api/") or request.path.startswith("/lexmaster/api/"):
        return jsonify({"success": False, "error": "Không tìm thấy API endpoint yêu cầu."}), 404
    return e


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    from werkzeug.exceptions import HTTPException
    code = e.code if isinstance(e, HTTPException) else 500
    if request.path.startswith("/api/") or request.path.startswith("/lexmaster/api/"):
        return jsonify({"success": False, "error": str(e)}), code
    if isinstance(e, HTTPException):
        return e
    return jsonify({"success": False, "error": str(e)}), 500


# =========================================================================
# KHỞI CHẠY MÁY CHỦ WEB
# =========================================================================
def run_web_server(port=5000, open_browser=True):
    ip = get_local_ip()
    print("=" * 70)
    print(" 🚀 HỆ THỐNG QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG")
    print(f" 🌐 Truy cập trên máy này:   http://localhost:{port}")
    print(f" 📡 Truy cập qua mạng LAN:   http://{ip}:{port}")
    print(" 🔒 Chế độ: 100% OFFLINE (Không yêu cầu Internet)")
    print("=" * 70)

    if open_browser:
        def _open_when_ready():
            for _ in range(40):
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                        break
                except OSError:
                    time.sleep(0.2)
            webbrowser.open(f"http://localhost:{port}")

        threading.Thread(target=_open_when_ready, daemon=True).start()

    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    run_web_server(port=5000, open_browser=True)

