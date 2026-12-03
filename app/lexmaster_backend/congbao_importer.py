# -*- coding: utf-8 -*-
"""
Module đồng bộ dữ liệu đã lưu trữ từ CSDL Công báo Chính phủ (congbao.db)
vào kho Văn bản QPPL (data/lexmaster_data/legal_docs.db).
Dùng chung cho cả Web App, Desktop App và CLI script.
"""

import hashlib
import io
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional

try:
    import docx
    from docx.shared import Pt
except ImportError:
    docx = None

from lexmaster_backend.database import DB_PATH, UPLOAD_DIR, init_db
from lexmaster_backend.legal_parser import (
    detect_effectiveness_and_relations,
    parse_legal_text,
)
from lexmaster_backend.vietnamese_utils import (
    clean_issuer_name,
    clean_text,
    remove_accents,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CONGBAO_DB = os.path.join(
    os.path.dirname(ROOT_DIR), "congbaochinhphu", "data", "congbao.db"
)

_INVALID_FS_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def _clean_ws(val: Any) -> str:
    return re.sub(r"\s+", " ", str(val or "")).strip()


def _format_iso_to_vn(iso_str: str) -> str:
    s = _clean_ws(iso_str)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        y, m, d = s.split("-")
        return f"{d}/{m}/{y}"
    return s


def _build_citation(row: sqlite3.Row) -> str:
    keys = row.keys()
    so_cb = _clean_ws(row["so_cong_bao"]) if "so_cong_bao" in keys else ""
    ngay_cb_raw = row["ngay_cong_bao"] if "ngay_cong_bao" in keys else ""
    ngay_cb_iso = row["ngay_cong_bao_iso"] if "ngay_cong_bao_iso" in keys else ""
    ngay_cb = _clean_ws(ngay_cb_raw) or _format_iso_to_vn(ngay_cb_iso)
    trang_cb = _clean_ws(row["trang_cong_bao"]) if "trang_cong_bao" in keys else ""
    if not so_cb:
        return "Nguồn: Công báo Chính phủ"
    parts = [f"Đăng Công báo số {so_cb}"]
    if ngay_cb:
        parts.append(f"ngày {ngay_cb}")
    if trang_cb:
        parts.append(trang_cb)
    return ", ".join(parts)


def _safe_filename(orig_name: str, doc_id: int) -> str:
    digest = hashlib.sha1(f"{doc_id}:{orig_name}".encode("utf-8")).hexdigest()[:10]
    base, ext = os.path.splitext(orig_name)
    ascii_slug = remove_accents(base).lower()
    ascii_slug = re.sub(r"[^a-z0-9._-]+", "-", ascii_slug).strip("-")[:70]
    return f"{digest}_{ascii_slug or 'vanban'}{ext.lower()}"


def _generate_docx_bytes(meta: Dict[str, str], full_text: str, citation: str) -> Optional[bytes]:
    if docx is None:
        return None

    document = docx.Document()
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)

    head_sample = full_text[:400].lower()
    code = meta.get("code", "")
    need_header = not (code and code.lower() in head_sample)
    if need_header:
        if meta.get("issuer"):
            p = document.add_paragraph(meta["issuer"].upper())
            if p.runs:
                p.runs[0].bold = True
        if code:
            p = document.add_paragraph(f"Số: {code}")
            if p.runs:
                p.runs[0].bold = True
        if meta.get("issue_date"):
            p = document.add_paragraph(f"Ngày ban hành: {_format_iso_to_vn(meta['issue_date'])}")
        if meta.get("title"):
            p = document.add_paragraph(meta["title"])
            if p.runs:
                p.runs[0].bold = True
        if citation:
            p = document.add_paragraph(f"({citation})")
            if p.runs:
                p.runs[0].italic = True
        document.add_paragraph("")

    for block in full_text.split("\n"):
        line = block.strip()
        if line:
            document.add_paragraph(line)

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def _normalize_existing_upload_paths(conn: sqlite3.Connection) -> int:
    fixed = 0
    rows = conn.execute("SELECT id, file_path FROM document_files").fetchall()
    for r in rows:
        fp = r["file_path"] or ""
        local_candidate = os.path.join(UPLOAD_DIR, os.path.basename(fp))
        if os.path.exists(local_candidate) and os.path.abspath(fp) != os.path.abspath(local_candidate):
            conn.execute("UPDATE document_files SET file_path = ? WHERE id = ?", (local_candidate, r["id"]))
            fixed += 1
    return fixed


def _insert_units_fast(
    conn: sqlite3.Connection,
    doc_id: int,
    code: str,
    title: str,
    doc_type: str,
    units: List[Dict[str, Any]],
) -> None:
    conn.execute("DELETE FROM legal_units WHERE doc_id = ?", (doc_id,))
    conn.execute("DELETE FROM legal_units_fts WHERE doc_id = ?", (doc_id,))
    unit_id_map: Dict[int, int] = {}
    fts_batch = []

    for idx, u in enumerate(units):
        parent_order = u.get("parent_order")
        parent_id = unit_id_map.get(parent_order) if parent_order is not None else None
        order_idx = u.get("order_index", idx)
        content = u.get("content", "")
        u_type = u.get("unit_type", "article")
        u_num = u.get("unit_number", "")
        u_title = u.get("unit_title", "")

        cur = conn.execute(
            """
            INSERT INTO legal_units (
                doc_id, unit_type, unit_number, unit_title,
                parent_id, content, full_path, order_index
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (doc_id, u_type, u_num, u_title, parent_id, content, u.get("full_path", ""), order_idx),
        )
        uid = cur.lastrowid
        unit_id_map[order_idx] = uid
        fts_batch.append(
            (
                uid,
                doc_id,
                code,
                title,
                doc_type,
                u_type,
                u_num,
                u_title,
                content,
                remove_accents(content),
            )
        )

    if fts_batch:
        conn.executemany(
            """
            INSERT INTO legal_units_fts (
                unit_id, doc_id, doc_code, doc_title, doc_type,
                unit_type, unit_number, unit_title, content, content_unaccented
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fts_batch,
        )


def inspect_congbao_db(congbao_db_path: str = DEFAULT_CONGBAO_DB) -> Dict[str, Any]:
    """Kiểm tra thông tin tệp CSDL Công báo nguồn."""
    path = os.path.abspath(congbao_db_path)
    if not os.path.exists(path):
        return {"exists": False, "path": path, "total_docs": 0, "police_docs": 0}
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        has_docs = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'"
        ).fetchone()
        if not has_docs:
            conn.close()
            return {"exists": False, "path": path, "total_docs": 0, "police_docs": 0, "error": "Không có bảng documents"}
        total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        cols = {r[1] for r in conn.execute("PRAGMA table_info(documents)").fetchall()}
        police = 0
        if "is_bca" in cols and "is_police_related" in cols:
            police = conn.execute(
                "SELECT COUNT(*) FROM documents WHERE is_bca = 1 OR is_police_related = 1"
            ).fetchone()[0]
        conn.close()
        return {"exists": True, "path": path, "total_docs": total, "police_docs": police}
    except Exception as exc:
        return {"exists": False, "path": path, "total_docs": 0, "police_docs": 0, "error": str(exc)}


def import_congbao_to_qppl(
    congbao_db_path: str = DEFAULT_CONGBAO_DB,
    filter_mode: str = "all",
) -> Dict[str, Any]:
    """
    Nhập và bóc tách dữ liệu từ congbao.db vào data/lexmaster_data/legal_docs.db.
    filter_mode: 'all' (tất cả văn bản) hoặc 'police' (chỉ văn bản Công an / liên quan ANTT).
    """
    if not os.path.exists(congbao_db_path):
        raise FileNotFoundError(f"Không tìm thấy cơ sở dữ liệu nguồn: {congbao_db_path}")

    init_db()
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    try:
        src = sqlite3.connect(congbao_db_path)
        src.row_factory = sqlite3.Row
        has_docs = src.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'"
        ).fetchone()
        if not has_docs:
            src.close()
            raise ValueError("Tệp cơ sở dữ liệu không hợp lệ (không tìm thấy bảng 'documents' của Công báo).")
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Tệp không phải cơ sở dữ liệu SQLite hợp lệ: {exc}")

    dst = sqlite3.connect(DB_PATH, timeout=30.0)
    dst.row_factory = sqlite3.Row
    dst.execute("PRAGMA foreign_keys = ON;")
    dst.execute("PRAGMA journal_mode = WAL;")

    stats = {
        "source_total": 0,
        "added": 0,
        "updated": 0,
        "files_attached": 0,
        "units_indexed": 0,
        "paths_fixed": 0,
    }

    try:
        stats["paths_fixed"] = _normalize_existing_upload_paths(dst)

        cols = {r[1] for r in src.execute("PRAGMA table_info(documents)").fetchall()}
        where_clause = ""
        if filter_mode == "police" and ("is_bca" in cols or "is_police_related" in cols):
            conds = []
            if "is_bca" in cols:
                conds.append("is_bca = 1")
            if "is_police_related" in cols:
                conds.append("is_police_related = 1")
            where_clause = " WHERE " + " OR ".join(conds)

        rows = src.execute(f"SELECT * FROM documents{where_clause} ORDER BY id ASC").fetchall()
        stats["source_total"] = len(rows)

        for r in rows:
            r_keys = set(r.keys())
            code = _clean_ws(r["so_ky_hieu"] if "so_ky_hieu" in r_keys else "") or f"CB-{r['id']}"
            trich_yeu = r["trich_yeu"] if "trich_yeu" in r_keys else ""
            tieu_de = r["tieu_de"] if "tieu_de" in r_keys else ""
            raw_title = _clean_ws(trich_yeu) or _clean_ws(tieu_de) or code
            if raw_title == code and _clean_ws(tieu_de):
                raw_title = _clean_ws(tieu_de)

            doc_type = _clean_ws(r["loai_van_ban"] if "loai_van_ban" in r_keys else "") or "Văn bản"
            issuer = clean_issuer_name(_clean_ws(r["co_quan_ban_hanh"] if "co_quan_ban_hanh" in r_keys else ""))
            signer = _clean_ws(r["nguoi_ky"] if "nguoi_ky" in r_keys else "")
            issue_date = _clean_ws(r["ngay_ban_hanh_iso"] if "ngay_ban_hanh_iso" in r_keys else "")
            effective_date = _clean_ws(r["ngay_hieu_luc_iso"] if "ngay_hieu_luc_iso" in r_keys else "")
            status = _clean_ws(r["trang_thai_hieu_luc"] if "trang_thai_hieu_luc" in r_keys else "") or "Còn hiệu lực"

            police_topics = _clean_ws(r["police_topics"] if "police_topics" in r_keys else "")
            is_bca = r["is_bca"] if "is_bca" in r_keys else 0
            is_pol = r["is_police_related"] if "is_police_related" in r_keys else 0
            domain = police_topics or ("Ngành Công an" if (is_bca or is_pol) else "Công báo Chính phủ")

            full_text = clean_text((r["full_text"] if "full_text" in r_keys else "") or "")
            citation = _build_citation(r)

            units = parse_legal_text(full_text) if full_text else []
            eff_info = detect_effectiveness_and_relations(units, full_text) if units else {}
            if not effective_date and eff_info.get("effective_date"):
                effective_date = eff_info["effective_date"]
            replaces_doc = ", ".join(eff_info.get("replaces") or [])

            summary_parts = [p for p in (citation, _clean_ws(tieu_de)) if p]
            summary = " — ".join(summary_parts)
            notes = _clean_ws(r["user_notes"] if "user_notes" in r_keys else "")
            if citation and citation not in notes:
                notes = f"{notes}\n{citation}".strip() if notes else citation
            if replaces_doc and replaces_doc not in notes:
                notes = f"{notes}\nThay thế / liên quan: {replaces_doc}".strip()

            existing = dst.execute(
                "SELECT id FROM documents WHERE lower(trim(code)) = lower(trim(?)) LIMIT 1",
                (code,),
            ).fetchone()
            if not existing and code:
                code_slug = _INVALID_FS_CHARS.sub("_", code)
                existing = dst.execute(
                    """
                    SELECT d.id FROM documents d
                    JOIN document_files f ON f.doc_id = d.id
                    WHERE trim(d.code) = '' AND f.original_filename LIKE ?
                    LIMIT 1
                    """,
                    (f"%{code_slug}%",),
                ).fetchone()

            if existing:
                doc_id = existing["id"]
                dst.execute(
                    """
                    UPDATE documents SET
                        code = COALESCE(NULLIF(trim(code), ''), ?),
                        title = CASE WHEN trim(title) = '' THEN ? ELSE COALESCE(NULLIF(?, ''), title) END,
                        doc_type = CASE WHEN trim(doc_type) IN ('', 'Văn bản') THEN ? ELSE COALESCE(NULLIF(?, ''), doc_type) END,
                        issuer = COALESCE(NULLIF(?, ''), issuer),
                        signer = COALESCE(NULLIF(?, ''), signer),
                        issue_date = COALESCE(NULLIF(?, ''), issue_date),
                        effective_date = COALESCE(NULLIF(?, ''), effective_date),
                        status = COALESCE(NULLIF(?, ''), status),
                        domain = COALESCE(NULLIF(?, ''), domain),
                        summary = COALESCE(NULLIF(?, ''), summary),
                        notes = COALESCE(NULLIF(?, ''), notes),
                        full_text = COALESCE(NULLIF(?, ''), full_text),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        code, raw_title, raw_title, doc_type, doc_type,
                        issuer, signer, issue_date, effective_date,
                        status, domain, summary, notes, full_text, doc_id,
                    ),
                )
                stats["updated"] += 1
            else:
                cur = dst.execute(
                    """
                    INSERT INTO documents (
                        code, title, doc_type, issuer, signer,
                        issue_date, effective_date, expire_date, status,
                        domain, summary, notes, full_text, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                    (
                        code, raw_title, doc_type, issuer, signer,
                        issue_date, effective_date, status,
                        domain, summary, notes, full_text,
                    ),
                )
                doc_id = cur.lastrowid
                stats["added"] += 1

            has_docx = dst.execute(
                "SELECT id, file_path FROM document_files WHERE doc_id = ? AND file_type = 'docx' LIMIT 1",
                (doc_id,),
            ).fetchone()
            need_write_docx = not (has_docx and has_docx["file_path"] and os.path.exists(has_docx["file_path"]))
            if need_write_docx and full_text:
                meta_for_docx = {
                    "code": code,
                    "title": raw_title,
                    "issuer": issuer,
                    "issue_date": issue_date,
                }
                doc_bytes = _generate_docx_bytes(meta_for_docx, full_text, citation)
                if doc_bytes:
                    clean_code = _INVALID_FS_CHARS.sub("-", code).strip("-")
                    orig_docx_name = f"CongBao_{clean_code}.docx"
                    safe_name = _safe_filename(orig_docx_name, doc_id)
                    dest_path = os.path.join(UPLOAD_DIR, safe_name)
                    with open(dest_path, "wb") as wf:
                        wf.write(doc_bytes)
                    has_pdf = dst.execute(
                        "SELECT 1 FROM document_files WHERE doc_id = ? AND file_type = 'pdf' LIMIT 1",
                        (doc_id,),
                    ).fetchone()
                    is_primary = 0 if has_pdf else 1
                    if has_docx:
                        dst.execute(
                            "UPDATE document_files SET file_path = ?, file_size = ?, extracted_text = ? WHERE id = ?",
                            (dest_path, len(doc_bytes), full_text, has_docx["id"]),
                        )
                    else:
                        dst.execute(
                            """
                            INSERT INTO document_files (
                                doc_id, file_path, original_filename, file_type,
                                is_primary, file_size, extracted_text
                            ) VALUES (?, ?, ?, 'docx', ?, ?, ?)
                            """,
                            (doc_id, dest_path, orig_docx_name, is_primary, len(doc_bytes), full_text),
                        )
                    stats["files_attached"] += 1

            if units:
                existing_units = dst.execute(
                    "SELECT COUNT(*) FROM legal_units WHERE doc_id = ?", (doc_id,)
                ).fetchone()[0]
                if existing_units == 0:
                    _insert_units_fast(dst, doc_id, code, raw_title, doc_type, units)
                    stats["units_indexed"] += len(units)

        dst.commit()
        dst.execute("PRAGMA optimize;")
    finally:
        src.close()
        dst.close()

    return stats
