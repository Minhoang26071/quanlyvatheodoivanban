import sqlite3
import os
import re
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from lexmaster_backend.vietnamese_utils import remove_accents, clean_issuer_name

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_DIR = os.path.join(ROOT_DIR, 'data', 'lexmaster_data')
DB_PATH = os.path.join(DB_DIR, 'legal_docs.db')
UPLOAD_DIR = os.path.join(DB_DIR, 'uploads')

os.makedirs(DB_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_db_connection() -> sqlite3.Connection:
    """Tạo kết nối tới SQLite database với row_factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def init_db():
    """Khởi tạo cấu trúc các bảng và FTS5 index cho hệ thống tra cứu."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Bảng lưu trữ thông tin văn bản quy phạm pháp luật
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL,                     -- Số hiệu văn bản (vd: 13/2020/NĐ-CP)
        title TEXT NOT NULL,                    -- Trích yếu nội dung
        doc_type TEXT NOT NULL,                 -- Loại văn bản (Luật, Nghị định, Thông tư...)
        issuer TEXT,                            -- Cơ quan ban hành
        signer TEXT,                            -- Người ký
        issue_date TEXT,                        -- Ngày ban hành (YYYY-MM-DD)
        effective_date TEXT,                    -- Ngày có hiệu lực (YYYY-MM-DD)
        expire_date TEXT,                       -- Ngày hết hiệu lực (nếu có)
        status TEXT DEFAULT 'Còn hiệu lực',     -- Còn hiệu lực, Hết hiệu lực, Hết hiệu lực 1 phần...
        domain TEXT,                            -- Lĩnh vực (Dân sự, Thuế, Doanh nghiệp...)
        summary TEXT,                           -- Tóm tắt / mô tả
        notes TEXT,                             -- Ghi chú nghiên cứu
        full_text TEXT,                         -- Toàn văn nguyên bản văn bản
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Index cho bảng documents
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_code ON documents(code);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_type ON documents(doc_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_status ON documents(status);")

    # Đảm bảo cột full_text tồn tại nếu db đã tạo trước đó
    try:
        cursor.execute("ALTER TABLE documents ADD COLUMN full_text TEXT;")
    except Exception:
        pass

    # 2. Bảng lưu các file đính kèm (PDF, DOCX, Ảnh,...)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS document_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_id INTEGER NOT NULL,
        file_path TEXT NOT NULL,
        original_filename TEXT NOT NULL,
        file_type TEXT NOT NULL,                -- 'pdf', 'docx', 'image', 'other'
        is_primary INTEGER DEFAULT 0,           -- 1 nếu là file chính (thường là PDF scan)
        file_size INTEGER DEFAULT 0,            -- Bytes
        extracted_text TEXT,                    -- Nội dung thô trích xuất
        uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (doc_id) REFERENCES documents (id) ON DELETE CASCADE
    );
    """)

    # 3. Bảng phân cấp Điều, Khoản, Điểm, Chương, Phần
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS legal_units (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_id INTEGER NOT NULL,
        unit_type TEXT NOT NULL,                -- 'part', 'chapter', 'section', 'article', 'clause', 'point'
        unit_number TEXT NOT NULL,              -- 'Phần I', 'Chương II', 'Điều 15', 'Khoản 2', 'Điểm a'
        unit_title TEXT,                        -- Tên điều hoặc tên chương
        parent_id INTEGER,                      -- ID của đơn vị cha (Khoản thuộc Điều, Điều thuộc Chương)
        content TEXT NOT NULL,                  -- Nội dung văn bản chi tiết
        full_path TEXT,                         -- Chuỗi dẫn đường: 'Chương I > Điều 3 > Khoản 2'
        order_index INTEGER DEFAULT 0,          -- Thứ tự hiển thị
        FOREIGN KEY (doc_id) REFERENCES documents (id) ON DELETE CASCADE,
        FOREIGN KEY (parent_id) REFERENCES legal_units (id) ON DELETE SET NULL
    );
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_units_doc_id ON legal_units(doc_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_units_type ON legal_units(unit_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_units_parent ON legal_units(parent_id);")

    # 4. Bảng FTS5 để Full-Text Search siêu tốc hỗ trợ tiếng Việt có dấu và không dấu
    cursor.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS legal_units_fts USING fts5(
        unit_id UNINDEXED,
        doc_id UNINDEXED,
        doc_code,
        doc_title,
        doc_type,
        unit_type,
        unit_number,
        unit_title,
        content,
        content_unaccented,
        tokenize = 'unicode61 remove_diacritics 0'
    );
    """)

    # 5. Bảng quan hệ văn bản (Hướng dẫn, Sửa đổi, Bổ sung, Thay thế...)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doc_relations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_doc_id INTEGER NOT NULL,
        target_doc_id INTEGER NOT NULL,
        relation_type TEXT NOT NULL,            -- 'huong_dan', 'sua_doi', 'thay_the', 'can_cu', 'bai_bo'
        note TEXT,
        FOREIGN KEY (source_doc_id) REFERENCES documents (id) ON DELETE CASCADE,
        FOREIGN KEY (target_doc_id) REFERENCES documents (id) ON DELETE CASCADE
    );
    """)

    # Tự động chuẩn hóa cơ quan ban hành cho tất cả văn bản hiện có
    cursor.execute("SELECT id, issuer FROM documents")
    for r in cursor.fetchall():
        if r['issuer']:
            cleaned = clean_issuer_name(r['issuer'])
            if cleaned != r['issuer']:
                cursor.execute("UPDATE documents SET issuer = ? WHERE id = ?", (cleaned, r['id']))

    conn.commit()
    conn.close()

# Khởi tạo DB ngay khi import
init_db()

def insert_document(doc_data: Dict[str, Any]) -> int:
    """Thêm văn bản mới vào CSDL."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    clean_issuer = clean_issuer_name(doc_data.get('issuer', ''))

    cursor.execute("""
        INSERT INTO documents (
            code, title, doc_type, issuer, signer,
            issue_date, effective_date, expire_date,
            status, domain, summary, notes, full_text, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (
        doc_data.get('code', '').strip(),
        doc_data.get('title', '').strip(),
        doc_data.get('doc_type', 'Văn bản'),
        clean_issuer,
        doc_data.get('signer', ''),
        doc_data.get('issue_date', ''),
        doc_data.get('effective_date', ''),
        doc_data.get('expire_date', ''),
        doc_data.get('status', 'Còn hiệu lực'),
        doc_data.get('domain', ''),
        doc_data.get('summary', ''),
        doc_data.get('notes', ''),
        doc_data.get('full_text', '')
    ))
    doc_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return doc_id

def update_document(doc_id: int, doc_data: Dict[str, Any]) -> bool:
    """Cập nhật thông tin văn bản."""
    conn = get_db_connection()
    cursor = conn.cursor()

    clean_issuer = clean_issuer_name(doc_data.get('issuer', ''))

    cursor.execute("""
        UPDATE documents SET
            code = ?, title = ?, doc_type = ?, issuer = ?, signer = ?,
            issue_date = ?, effective_date = ?, expire_date = ?,
            status = ?, domain = ?, summary = ?, notes = ?,
            full_text = COALESCE(NULLIF(?, ''), full_text),
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (
        doc_data.get('code', '').strip(),
        doc_data.get('title', '').strip(),
        doc_data.get('doc_type', 'Văn bản'),
        clean_issuer,
        doc_data.get('signer', ''),
        doc_data.get('issue_date', ''),
        doc_data.get('effective_date', ''),
        doc_data.get('expire_date', ''),
        doc_data.get('status', 'Còn hiệu lực'),
        doc_data.get('domain', ''),
        doc_data.get('summary', ''),
        doc_data.get('notes', ''),
        doc_data.get('full_text', ''),
        doc_id
    ))
    conn.commit()
    conn.close()
    return True

def update_document_status(doc_id: int, status: str, notes: Optional[str] = None, expire_date: Optional[str] = None) -> bool:
    """Cập nhật nhanh tình trạng theo dõi và hiệu lực của văn bản."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE documents SET
            status = ?,
            notes = COALESCE(?, notes),
            expire_date = COALESCE(?, expire_date),
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (status, notes, expire_date, doc_id))
    conn.commit()
    conn.close()
    return True

def delete_document(doc_id: int) -> bool:
    """Xóa văn bản và toàn bộ đơn vị pháp lý, file đính kèm, FTS index."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT file_path FROM document_files WHERE doc_id = ?", (doc_id,))
    files = cursor.fetchall()
    for f in files:
        fp = f['file_path']
        if fp:
            candidates = [fp, os.path.join(UPLOAD_DIR, os.path.basename(fp))]
            for cand in candidates:
                if cand and os.path.exists(cand):
                    try:
                        os.remove(cand)
                    except Exception:
                        pass

    cursor.execute("DELETE FROM legal_units_fts WHERE doc_id = ?", (doc_id,))
    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()
    return True

def add_document_file(doc_id: int, file_path: str, original_filename: str, file_type: str, is_primary: int = 0, file_size: int = 0, extracted_text: str = '') -> int:
    """Ghi nhận thông tin file đính kèm."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO document_files (
            doc_id, file_path, original_filename, file_type,
            is_primary, file_size, extracted_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (doc_id, file_path, original_filename, file_type, is_primary, file_size, extracted_text))
    file_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return file_id

def insert_legal_units(doc_id: int, units: List[Dict[str, Any]]):
    """Lưu danh sách các đơn vị pháp lý và lập chỉ mục vào FTS5."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT code, title, doc_type FROM documents WHERE id = ?", (doc_id,))
    doc_row = cursor.fetchone()
    doc_code = doc_row['code'] if doc_row else ''
    doc_title = doc_row['title'] if doc_row else ''
    doc_type = doc_row['doc_type'] if doc_row else ''

    cursor.execute("DELETE FROM legal_units WHERE doc_id = ?", (doc_id,))
    cursor.execute("DELETE FROM legal_units_fts WHERE doc_id = ?", (doc_id,))

    unit_id_map = {}

    for idx, u in enumerate(units):
        parent_id = None
        if u.get('parent_order') is not None and u.get('parent_order') in unit_id_map:
            parent_id = unit_id_map[u['parent_order']]

        cursor.execute("""
            INSERT INTO legal_units (
                doc_id, unit_type, unit_number, unit_title,
                parent_id, content, full_path, order_index
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            doc_id,
            u.get('unit_type', 'article'),
            u.get('unit_number', ''),
            u.get('unit_title', ''),
            parent_id,
            u.get('content', ''),
            u.get('full_path', ''),
            u.get('order_index', idx)
        ))
        unit_id = cursor.lastrowid
        unit_id_map[u.get('order_index', idx)] = unit_id

        content = u.get('content', '')
        unaccented_content = remove_accents(content)

        cursor.execute("""
            INSERT INTO legal_units_fts (
                unit_id, doc_id, doc_code, doc_title, doc_type,
                unit_type, unit_number, unit_title, content, content_unaccented
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            unit_id,
            doc_id,
            doc_code,
            doc_title,
            doc_type,
            u.get('unit_type', ''),
            u.get('unit_number', ''),
            u.get('unit_title', ''),
            content,
            unaccented_content
        ))

    conn.commit()
    conn.close()

def search_legal_provisions(
    keyword: str,
    doc_type: Optional[str] = None,
    issuer: Optional[str] = None,
    status: Optional[str] = None,
    year: Optional[str] = None,
    unit_filter: Optional[str] = None,
    limit: int = 20,
    offset: int = 0
) -> Dict[str, Any]:
    """
    Tra cứu quy định pháp luật:
    - 1 KẾT QUẢ = 1 VĂN BẢN (Grouped by document)
    - VĂN BẢN CÓ TỪ/CỤM TỪ XUẤT HIỆN NHIỀU HƠN NẰM TRÊN CÙNG (Ranked by keyword match count descending)
    - Liệt kê chi tiết ở Khoản nào, Điều mấy của văn bản đó
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    keyword = keyword.strip()
    if not keyword:
        conn.close()
        return {"total": 0, "total_matches": 0, "results": [], "keyword": ""}

    keyword_unaccented = remove_accents(keyword)
    is_accented = (keyword != keyword_unaccented)

    search_col = "content" if is_accented else "content_unaccented"
    search_term = keyword if is_accented else keyword_unaccented

    clean_search_term = search_term.replace('"', '""').replace("'", "''")
    fts_query = f'"{clean_search_term}"'

    base_query = f"""
        SELECT 
            fts.unit_id,
            fts.doc_id,
            fts.doc_code,
            fts.doc_title,
            fts.doc_type,
            fts.unit_type,
            fts.unit_number,
            fts.unit_title,
            u.full_path,
            u.parent_id,
            u.content,
            d.issuer,
            d.issue_date,
            d.effective_date,
            d.status,
            d.domain,
            snippet(legal_units_fts, 8, '<mark class=\"bg-yellow-200 text-yellow-900 font-bold px-1 rounded\">', '</mark>', '...', 30) AS snippet_text,
            bm25(legal_units_fts) as rank
        FROM legal_units_fts fts
        JOIN legal_units u ON fts.unit_id = u.id
        JOIN documents d ON fts.doc_id = d.id
        WHERE legal_units_fts MATCH ?
    """
    params = [f"{search_col} : {fts_query}"]

    if doc_type:
        base_query += " AND d.doc_type = ?"
        params.append(doc_type)

    if issuer:
        base_query += " AND d.issuer LIKE ?"
        params.append(f"%{issuer}%")

    if status:
        base_query += " AND d.status = ?"
        params.append(status)

    if year:
        base_query += " AND (d.issue_date LIKE ? OR d.effective_date LIKE ?)"
        params.append(f"{year}%")
        params.append(f"{year}%")

    if unit_filter:
        base_query += " AND fts.unit_type = ?"
        params.append(unit_filter)

    # Kiểm tra số lượng dòng khớp
    count_query = f"SELECT COUNT(*) as count FROM ({base_query})"
    cursor.execute(count_query, params)
    total_raw = cursor.fetchone()['count']

    # Nếu tìm chính xác không có kết quả, thử tìm OR từng từ
    if total_raw == 0 and ' ' in clean_search_term:
        words = clean_search_term.split()
        fts_query_or = ' OR '.join([f'"{w}"' for w in words if len(w) > 1])
        if fts_query_or:
            params[0] = f"{search_col} : ({fts_query_or})"

    # Lấy toàn bộ các dòng khớp để nhóm theo văn bản
    cursor.execute(base_query, params)
    rows = cursor.fetchall()

    # Nhóm theo văn bản (1 Văn bản = 1 Kết quả)
    grouped_docs: Dict[int, Dict[str, Any]] = {}
    pattern = re.compile(re.escape(search_term), re.IGNORECASE)

    for r in rows:
        doc_id = r['doc_id']
        if doc_id not in grouped_docs:
            grouped_docs[doc_id] = {
                "doc_id": doc_id,
                "doc_code": r['doc_code'],
                "doc_title": r['doc_title'],
                "doc_type": r['doc_type'],
                "issuer": clean_issuer_name(r['issuer'] or ''),
                "issue_date": r['issue_date'],
                "effective_date": r['effective_date'],
                "status": r['status'],
                "domain": r['domain'],
                "provisions": [],
                "match_count": 0,
                "term_occurrences": 0
            }

        # Tìm đơn vị cha (Điều mấy)
        parent_info = ""
        parent_article = ""
        if r['parent_id']:
            cursor.execute("SELECT unit_type, unit_number, unit_title FROM legal_units WHERE id = ?", (r['parent_id'],))
            parent_row = cursor.fetchone()
            if parent_row:
                parent_info = parent_row['unit_number']
                if parent_row['unit_title']:
                    parent_info += f" ({parent_row['unit_title']})"
                if parent_row['unit_type'] == 'article':
                    parent_article = parent_row['unit_number']

        clause_desc = ""
        article_desc = ""

        if r['unit_type'] == 'clause':
            clause_desc = r['unit_number']
            article_desc = parent_article or "Trong văn bản"
        elif r['unit_type'] == 'point':
            clause_desc = f"{parent_info} > {r['unit_number']}"
            article_desc = "Trong Điều"
        elif r['unit_type'] == 'article':
            article_desc = r['unit_number']
            clause_desc = "Toàn văn Điều"
        else:
            article_desc = r['unit_number']

        # Đếm tần suất xuất hiện từ khóa trong đơn vị này
        content_to_check = r['content'] if is_accented else remove_accents(r['content'])
        occurrences = len(pattern.findall(content_to_check))
        if occurrences == 0:
            occurrences = 1

        grouped_docs[doc_id]["term_occurrences"] += occurrences
        grouped_docs[doc_id]["match_count"] += 1

        grouped_docs[doc_id]["provisions"].append({
            "unit_id": r['unit_id'],
            "unit_type": r['unit_type'],
            "unit_number": r['unit_number'],
            "unit_title": r['unit_title'],
            "full_path": r['full_path'],
            "parent_info": parent_info,
            "article_desc": article_desc,
            "clause_desc": clause_desc,
            "content": r['content'],
            "snippet": r['snippet_text'] if r['snippet_text'] else r['content'][:250] + "..."
        })

    # SẮP XẾP: VĂN BẢN NÀO CÓ TỪ HOẶC CỤM TỪ NHIỀU HƠN NẰM TRÊN CÙNG
    sorted_documents = sorted(
        grouped_docs.values(),
        key=lambda d: (d['term_occurrences'], d['match_count']),
        reverse=True
    )

    total_docs = len(sorted_documents)
    total_matches = sum(d['match_count'] for d in sorted_documents)

    # Phân trang theo số lượng văn bản
    paginated_docs = sorted_documents[offset:offset + limit]

    conn.close()
    return {
        "total": total_docs,
        "total_matches": total_matches,
        "results": paginated_docs,
        "keyword": keyword
    }

def get_document_by_id(doc_id: int) -> Optional[Dict[str, Any]]:
    """Lấy chi tiết văn bản kèm danh sách file đính kèm và thống kê cấu trúc."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    doc = cursor.fetchone()
    if not doc:
        conn.close()
        return None

    doc_dict = dict(doc)
    doc_dict['issuer'] = clean_issuer_name(doc_dict.get('issuer', ''))

    cursor.execute("SELECT * FROM document_files WHERE doc_id = ? ORDER BY is_primary DESC, id ASC", (doc_id,))
    files = [dict(f) for f in cursor.fetchall()]
    doc_dict['files'] = files

    cursor.execute("""
        SELECT unit_type, COUNT(*) as count 
        FROM legal_units 
        WHERE doc_id = ? 
        GROUP BY unit_type
    """, (doc_id,))
    counts = {r['unit_type']: r['count'] for r in cursor.fetchall()}
    doc_dict['structure_counts'] = counts

    conn.close()
    return doc_dict

def get_document_hierarchy(doc_id: int) -> List[Dict[str, Any]]:
    """Lấy toàn bộ cây cấu trúc (Chương -> Điều -> Khoản) của văn bản."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, doc_id, unit_type, unit_number, unit_title, parent_id, content, full_path, order_index
        FROM legal_units
        WHERE doc_id = ?
        ORDER BY order_index ASC
    """, (doc_id,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def list_documents(
    doc_type: Optional[str] = None,
    issuer: Optional[str] = None,
    status: Optional[str] = None,
    search_q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
) -> Dict[str, Any]:
    """Lấy danh sách văn bản có lọc và phân trang."""
    conn = get_db_connection()
    cursor = conn.cursor()

    where_clauses = ["1=1"]
    params = []

    if doc_type:
        where_clauses.append("d.doc_type = ?")
        params.append(doc_type)

    if issuer:
        where_clauses.append("d.issuer LIKE ?")
        params.append(f"%{issuer}%")

    if status:
        where_clauses.append("d.status = ?")
        params.append(status)

    if search_q:
        where_clauses.append("(d.code LIKE ? OR d.title LIKE ? OR d.summary LIKE ?)")
        params.extend([f"%{search_q}%", f"%{search_q}%", f"%{search_q}%"])

    where_str = " AND ".join(where_clauses)

    count_sql = f"SELECT COUNT(*) as count FROM documents d WHERE {where_str}"
    cursor.execute(count_sql, params)
    total = cursor.fetchone()['count']

    sql = f"""
        SELECT d.*, 
               (SELECT COUNT(*) FROM document_files f WHERE f.doc_id = d.id) as file_count,
               (SELECT COUNT(*) FROM legal_units u WHERE u.doc_id = d.id AND u.unit_type = 'article') as article_count
        FROM documents d
        WHERE {where_str}
        ORDER BY d.issue_date DESC, d.id DESC
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])
    cursor.execute(sql, params)
    items = []
    for r in cursor.fetchall():
        d = dict(r)
        d['issuer'] = clean_issuer_name(d.get('issuer', ''))
        items.append(d)

    conn.close()
    return {"total": total, "items": items}

def get_stats() -> Dict[str, Any]:
    """Thống kê tổng quan cho trang chủ Dashboard quản lý và theo dõi văn bản."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as total FROM documents")
    total_docs = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM legal_units WHERE unit_type = 'article'")
    total_articles = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM legal_units WHERE unit_type = 'clause'")
    total_clauses = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM document_files")
    total_files = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM documents WHERE status = 'Còn hiệu lực'")
    active_docs = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM documents WHERE status = 'Hết hiệu lực'")
    expired_docs = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM documents WHERE status = 'Hết hiệu lực một phần'")
    partial_docs = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM documents WHERE status = 'Chưa có hiệu lực'")
    pending_docs = cursor.fetchone()['total']

    cursor.execute("SELECT doc_type, COUNT(*) as count FROM documents GROUP BY doc_type ORDER BY count DESC")
    by_type = [dict(r) for r in cursor.fetchall()]

    cursor.execute("SELECT status, COUNT(*) as count FROM documents GROUP BY status ORDER BY count DESC")
    by_status = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return {
        "total_docs": total_docs,
        "total_articles": total_articles,
        "total_clauses": total_clauses,
        "total_files": total_files,
        "active_docs": active_docs,
        "expired_docs": expired_docs,
        "partial_docs": partial_docs,
        "pending_docs": pending_docs,
        "by_type": by_type,
        "by_status": by_status
    }
