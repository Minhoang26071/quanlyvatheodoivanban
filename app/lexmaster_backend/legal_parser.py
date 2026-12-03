import re
import os
import sys
import glob
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Tuple, Optional
from lexmaster_backend.vietnamese_utils import (
    clean_text, clean_issuer_name, RE_PART, RE_CHAPTER, RE_SECTION,
    RE_ARTICLE, RE_CLAUSE, RE_POINT, RE_DOC_CODE, DOC_TYPES
)

try:
    import docx
except ImportError:
    docx = None

try:
    import pypdf
except ImportError:
    pypdf = None
    # Tự động nạp pypdf từ thư mục gói cài đặt offline nếu máy chưa chạy pip install
    _pkg_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "cai_dat_offline", "packages")
    for _whl in glob.glob(os.path.join(_pkg_dir, "pypdf-*.whl")):
        if _whl not in sys.path:
            sys.path.insert(0, _whl)
        try:
            import pypdf
            break
        except Exception:
            pypdf = None

def _extract_docx_via_zip_xml(file_path: str) -> str:
    """Đọc nội dung .docx thuần Python (zipfile + XML), không phụ thuộc python-docx/lxml."""
    W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs = []
    with zipfile.ZipFile(file_path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Tệp không phải định dạng Word .docx hợp lệ.")
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find(f"{W_NS}body")
    if body is None:
        return ""

    def _para_text(p_elem) -> str:
        parts = []
        for elem in p_elem.iter():
            if elem.tag == f"{W_NS}t" and elem.text:
                parts.append(elem.text)
            elif elem.tag == f"{W_NS}tab":
                parts.append(" ")
            elif elem.tag == f"{W_NS}br":
                parts.append("\n")
        return "".join(parts).strip()

    for child in body:
        if child.tag == f"{W_NS}p":
            txt = _para_text(child)
            if txt:
                paragraphs.append(txt)
        elif child.tag == f"{W_NS}tbl":
            for tr in child.findall(f".//{W_NS}tr"):
                cells = []
                for tc in tr.findall(f"{W_NS}tc"):
                    cell_paras = [_para_text(p) for p in tc.findall(f".//{W_NS}p")]
                    c_txt = " ".join(cp for cp in cell_paras if cp).strip()
                    if c_txt:
                        cells.append(c_txt)
                if cells:
                    paragraphs.append(" | ".join(cells))
    return "\n\n".join(paragraphs)

def extract_text_from_docx(file_path: str) -> str:
    """Trích xuất toàn bộ nội dung văn bản từ file Word (.docx/.doc)."""
    with open(file_path, "rb") as fb:
        magic = fb.read(8)

    # Kiểm tra file .doc nhị phân cũ (OLE2 Compound File)
    if magic.startswith(b"\xd0\xcf\x11\xe0"):
        try:
            import win32com.client
            import pythoncom
            pythoncom.CoInitialize()
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            doc_com = word.Documents.Open(os.path.abspath(file_path), ReadOnly=True)
            txt = doc_com.Content.Text
            doc_com.Close(False)
            word.Quit()
            return clean_text(txt.replace("\r", "\n"))
        except Exception:
            raise ValueError(
                "Tệp đang ở định dạng Word cũ (.doc). Vui lòng mở bằng Word và Lưu dưới dạng (.docx) hoặc (.pdf) rồi tải lên lại."
            )

    if docx is not None:
        try:
            doc = docx.Document(file_path)
            paragraphs = []
            for p in doc.paragraphs:
                t = p.text.strip()
                if t:
                    paragraphs.append(t)
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)
            return "\n\n".join(paragraphs)
        except Exception:
            # Fallback sang đọc ZIP/XML thuần Python nếu python-docx gặp lỗi cấu trúc XML
            pass

    return _extract_docx_via_zip_xml(file_path)

def extract_text_from_pdf(file_path: str) -> str:
    """Trích xuất nội dung văn bản từ file PDF."""
    if not pypdf:
        raise ImportError(
            "Thư viện đọc PDF (pypdf) chưa được cài đặt trên máy này. Hãy chạy Cai_Dat_Offline_Cho_May_Moi.bat hoặc nạp file Word (.docx)."
        )
    reader = pypdf.PdfReader(file_path)
    if getattr(reader, "is_encrypted", False):
        try:
            reader.decrypt("")
        except Exception:
            raise ValueError("Tệp PDF đang được đặt mật khẩu bảo vệ, không thể bóc tách nội dung.")
    pages_text = []
    for page in reader.pages:
        t = page.extract_text()
        if t:
            pages_text.append(t)
    raw_text = "\n\n".join(pages_text)
    return clean_text(raw_text)

def detect_metadata(text: str) -> Dict[str, str]:
    """Tự động phát hiện thông tin metadata (Số hiệu, Loại văn bản, Cơ quan, Ngày ban hành)."""
    lines = [line.strip() for line in text.split('\n') if line.strip()][:35] # Quét 35 dòng đầu
    metadata = {
        "code": "",
        "doc_type": "Văn bản",
        "title": "",
        "issuer": "",
        "issue_date": ""
    }

    # 1. Quét số hiệu
    for line in lines:
        match_code = re.search(r'(?:Số|Số\s*:)\s*([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\-_]+)', line, re.IGNORECASE)
        if match_code:
            metadata["code"] = match_code.group(1).strip()
            break
        else:
            match_generic = RE_DOC_CODE.search(line)
            if match_generic and not metadata["code"]:
                metadata["code"] = match_generic.group(1).strip()

    # 2. Quét Loại văn bản
    for line in lines:
        for dtype in DOC_TYPES:
            if re.search(rf'\b{dtype}\b', line, re.IGNORECASE):
                metadata["doc_type"] = dtype
                break
        if metadata["doc_type"] != "Văn bản":
            break

    # 3. Quét Cơ quan ban hành (chuẩn hóa tên cơ quan, lọc bỏ Quốc hiệu/Tiêu ngữ)
    for line in lines:
        cleaned_iss = clean_issuer_name(line)
        if cleaned_iss:
            metadata["issuer"] = cleaned_iss
            break

    # 4. Quét Ngày tháng năm ban hành (vd: Hà Nội, ngày 15 tháng 02 năm 2021)
    date_pattern = re.compile(r'(?:ngày\s+([0-9]{1,2})\s+tháng\s+([0-9]{1,2})\s+năm\s+([0-9]{4}))', re.IGNORECASE)
    for line in lines:
        match_date = date_pattern.search(line)
        if match_date:
            day, month, year = match_date.groups()
            metadata["issue_date"] = f"{year}-{int(month):02d}-{int(day):02d}"
            break

    # 5. Quét Người ký ở cuối văn bản (quét 40 dòng cuối)
    last_lines = [l.strip() for l in text.split('\n') if l.strip()][-40:]
    signer_pattern = re.compile(r'\b((?:Đại tướng|Thượng tướng|Trung tướng|Thiếu tướng|Thủ tướng|Phó Thủ tướng|Bộ trưởng|Thứ trưởng|Chủ tịch)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,3})\b')
    for line in reversed(last_lines):
        m_signer = signer_pattern.search(line)
        if m_signer:
            metadata["signer"] = m_signer.group(1).strip()
            break

    # 6. Quét Trích yếu / Tên gọi
    # Thông thường nằm sau dòng NGHỊ ĐỊNH / THÔNG TƯ / LUẬT hoặc bắt đầu bằng "Về việc", "Quy định chi tiết"
    for i, line in enumerate(lines):
        if re.search(r'^(Về việc|Quy định|Về quy định|Về quản lý|Về chính sách|Ban hành)', line, re.IGNORECASE):
            metadata["title"] = line.strip()
            # Nếu dòng tiếp theo cũng thuộc trích yếu
            if i + 1 < len(lines) and not lines[i+1].startswith(('Chương', 'Điều', 'Căn cứ', 'Số:')):
                metadata["title"] += " " + lines[i+1].strip()
            break

    if not metadata["title"] and metadata["code"]:
        metadata["title"] = f"{metadata['doc_type']} số {metadata['code']}"

    return metadata

def detect_effectiveness_and_relations(hierarchy: List[Dict[str, Any]], text: str) -> Dict[str, Any]:
    """
    Tự động quét và phân tích từ Điều 'Hiệu lực thi hành':
    - Ngày bắt đầu có hiệu lực
    - Các văn bản bị thay thế / bãi bỏ / hết hiệu lực
    - Trích đoạn điều khoản để người dùng kiểm tra và điều chỉnh
    """
    res = {
        "effective_date": "",
        "replaces": [],
        "article_number": "",
        "article_text": ""
    }

    target_articles = []
    for u in hierarchy:
        if u.get('unit_type') == 'article':
            title_lower = (u.get('unit_title') or '').lower()
            if 'hiệu lực' in title_lower or 'thi hành' in title_lower:
                target_articles.append(u)

    if not target_articles:
        for u in hierarchy:
            if u.get('unit_type') == 'article' and 'hiệu lực thi hành' in (u.get('content') or '').lower():
                target_articles.append(u)

    for art in target_articles:
        art_content = art.get('content', '')
        art_order = art.get('order_index')
        
        # Tìm các khoản con thuộc điều này
        child_clauses = [c.get('content', '') for c in hierarchy if c.get('parent_order') == art_order]
        full_art_text = art_content + ("\n" + "\n".join(child_clauses) if child_clauses else "")

        # 1. Quét ngày có hiệu lực
        match_eff = re.search(r'(?:kể\s+từ|từ)\s+ngày\s+([0-9]{1,2})\s+tháng\s+([0-9]{1,2})\s+năm\s+([0-9]{4})', full_art_text, re.IGNORECASE)
        if match_eff and not res["effective_date"]:
            d, m, y = match_eff.groups()
            res["effective_date"] = f"{y}-{int(m):02d}-{int(d):02d}"
            res["article_number"] = art.get('unit_number', '')
            res["article_text"] = full_art_text.strip()

        # 2. Quét văn bản thay thế / hết hiệu lực
        matches_codes = re.findall(r'(?:Thông tư|Nghị định|Quyết định|Luật)?\s*(?:số)?\s*([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\-_]+)', full_art_text, re.IGNORECASE)
        for c in matches_codes:
            c_clean = c.strip()
            if c_clean not in res["replaces"] and c_clean != res.get("article_number"):
                res["replaces"].append(c_clean)

    return res


def parse_legal_text(text: str) -> List[Dict[str, Any]]:
    """
    Phân tích cấu trúc phân cấp văn bản pháp luật:
    Phần -> Chương -> Mục -> Điều -> Khoản -> Điểm.
    Mỗi unit trả về:
      - unit_type: 'part' | 'chapter' | 'section' | 'article' | 'clause' | 'point' | 'preamble'
      - unit_number: vd "Chương I", "Điều 5", "Khoản 2", "Điểm b"
      - unit_title: Tên điều hoặc tên chương
      - content: Toàn bộ nội dung của đơn vị đó
      - full_path: Đường dẫn phân cấp (vd: "Chương I > Điều 1 > Khoản 1")
      - parent_order: Thứ tự của đơn vị cha trực tiếp
      - order_index: Thứ tự xuất hiện
    """
    text = clean_text(text)
    raw_lines = text.split('\n')

    units: List[Dict[str, Any]] = []

    # Stack theo dõi thứ bậc hiện tại: { 'part': idx, 'chapter': idx, 'section': idx, 'article': idx, 'clause': idx }
    current_context = {
        'part': None,
        'chapter': None,
        'section': None,
        'article': None,
        'clause': None
    }

    # Bộ đệm tích lũy nội dung cho đơn vị đang duyệt
    current_unit = None
    order_counter = 0

    def finalize_current_unit():
        nonlocal current_unit
        if current_unit:
            current_unit['content'] = "\n".join(current_unit['_buffer_lines']).strip()
            del current_unit['_buffer_lines']
            units.append(current_unit)
            current_unit = None

    def build_path(unit_type: str, unit_label: str) -> str:
        parts = []
        if current_context['part'] is not None and unit_type != 'part':
            parts.append(units[current_context['part']]['unit_number'])
        if current_context['chapter'] is not None and unit_type not in ('part', 'chapter'):
            parts.append(units[current_context['chapter']]['unit_number'])
        if current_context['section'] is not None and unit_type not in ('part', 'chapter', 'section'):
            parts.append(units[current_context['section']]['unit_number'])
        if current_context['article'] is not None and unit_type not in ('part', 'chapter', 'section', 'article'):
            parts.append(units[current_context['article']]['unit_number'])
        parts.append(unit_label)
        return " > ".join(parts)

    i = 0
    total_lines = len(raw_lines)

    while i < total_lines:
        line = raw_lines[i].strip()
        if not line:
            i += 1
            continue

        # 1. Kiểm tra PHẦN
        match_part = RE_PART.match(line)
        if match_part:
            finalize_current_unit()
            part_num = match_part.group(1).strip()
            part_title = match_part.group(2).strip()
            # Nếu tiêu đề ở dòng tiếp theo
            if not part_title and i + 1 < total_lines and not RE_CHAPTER.match(raw_lines[i+1]) and not RE_ARTICLE.match(raw_lines[i+1]):
                i += 1
                part_title = raw_lines[i].strip()

            current_unit = {
                'unit_type': 'part',
                'unit_number': part_num,
                'unit_title': part_title,
                'parent_order': None,
                'full_path': part_num + (f": {part_title}" if part_title else ""),
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            current_context['part'] = order_counter
            current_context['chapter'] = None
            current_context['section'] = None
            current_context['article'] = None
            current_context['clause'] = None
            order_counter += 1
            i += 1
            continue

        # 2. Kiểm tra CHƯƠNG
        match_chapter = RE_CHAPTER.match(line)
        if match_chapter:
            finalize_current_unit()
            chap_num = match_chapter.group(1).strip()
            chap_title = match_chapter.group(2).strip()
            if not chap_title and i + 1 < total_lines and not RE_ARTICLE.match(raw_lines[i+1]) and not RE_SECTION.match(raw_lines[i+1]):
                i += 1
                chap_title = raw_lines[i].strip()

            parent_ord = current_context['part']
            full_path = build_path('chapter', chap_num)
            if chap_title:
                full_path += f" - {chap_title}"

            current_unit = {
                'unit_type': 'chapter',
                'unit_number': chap_num,
                'unit_title': chap_title,
                'parent_order': parent_ord,
                'full_path': full_path,
                'order_index': order_counter,
                '_buffer_lines': [line, chap_title] if chap_title and chap_title != line else [line]
            }
            current_context['chapter'] = order_counter
            current_context['section'] = None
            current_context['article'] = None
            current_context['clause'] = None
            order_counter += 1
            i += 1
            continue

        # 3. Kiểm tra MỤC
        match_section = RE_SECTION.match(line)
        if match_section:
            finalize_current_unit()
            sec_num = match_section.group(1).strip()
            sec_title = match_section.group(2).strip()
            if not sec_title and i + 1 < total_lines and not RE_ARTICLE.match(raw_lines[i+1]):
                i += 1
                sec_title = raw_lines[i].strip()

            parent_ord = current_context['chapter'] or current_context['part']
            full_path = build_path('section', sec_num)

            current_unit = {
                'unit_type': 'section',
                'unit_number': sec_num,
                'unit_title': sec_title,
                'parent_order': parent_ord,
                'full_path': full_path,
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            current_context['section'] = order_counter
            current_context['article'] = None
            current_context['clause'] = None
            order_counter += 1
            i += 1
            continue

        # 4. Kiểm tra ĐIỀU
        match_article = RE_ARTICLE.match(line)
        if match_article:
            finalize_current_unit()
            art_num = match_article.group(1).strip()
            art_title = match_article.group(2).strip()

            # Nếu tên điều không cùng dòng hoặc tiêu đề ngắn/trống
            if not art_title and i + 1 < total_lines and not RE_CLAUSE.match(raw_lines[i+1]) and not RE_ARTICLE.match(raw_lines[i+1]):
                next_l = raw_lines[i+1].strip()
                if len(next_l) < 120:
                    i += 1
                    art_title = next_l

            parent_ord = current_context['section'] or current_context['chapter'] or current_context['part']
            full_path = build_path('article', art_num)

            current_unit = {
                'unit_type': 'article',
                'unit_number': art_num,
                'unit_title': art_title,
                'parent_order': parent_ord,
                'full_path': full_path,
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            current_context['article'] = order_counter
            current_context['clause'] = None
            order_counter += 1
            i += 1
            continue

        # 5. Kiểm tra KHOẢN (Chỉ khi đang ở trong một Điều)
        match_clause = RE_CLAUSE.match(line)
        if match_clause and current_context['article'] is not None:
            # Kiểm tra xem đây có phải là Khoản thực sự (1. ..., 2. ...)
            clause_idx_str = match_clause.group(1)
            clause_num = f"Khoản {clause_idx_str}"
            clause_text = match_clause.group(2).strip()

            finalize_current_unit()
            parent_ord = current_context['article']
            full_path = build_path('clause', clause_num)

            current_unit = {
                'unit_type': 'clause',
                'unit_number': clause_num,
                'unit_title': '',
                'parent_order': parent_ord,
                'full_path': full_path,
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            current_context['clause'] = order_counter
            order_counter += 1
            i += 1
            continue

        # 6. Kiểm tra ĐIỂM (a), b), c)...)
        match_point = RE_POINT.match(line)
        if match_point and current_context['clause'] is not None:
            point_letter = match_point.group(1)
            point_num = f"Điểm {point_letter}"

            finalize_current_unit()
            parent_ord = current_context['clause']
            full_path = build_path('point', point_num)

            current_unit = {
                'unit_type': 'point',
                'unit_number': point_num,
                'unit_title': '',
                'parent_order': parent_ord,
                'full_path': full_path,
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            order_counter += 1
            i += 1
            continue

        # Nếu không phải tiêu đề phân cấp, đây là nội dung văn bản nối tiếp của đơn vị hiện tại
        if current_unit:
            current_unit['_buffer_lines'].append(line)
        else:
            # Phần mở đầu hoặc căn cứ ban hành (preamble) trước Điều 1
            current_unit = {
                'unit_type': 'preamble',
                'unit_number': 'Căn cứ ban hành',
                'unit_title': 'Phần mở đầu',
                'parent_order': None,
                'full_path': 'Căn cứ ban hành & Mở đầu',
                'order_index': order_counter,
                '_buffer_lines': [line]
            }
            order_counter += 1

        i += 1

    finalize_current_unit()
    return units

def process_uploaded_document_files(
    files: List[Dict[str, Any]],
    manual_metadata: Optional[Dict[str, Any]] = None
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Xử lý danh sách file tải lên của 1 văn bản (ví dụ có cả PDF và Word).
    - Ưu tiên bóc tách từ file Word (.docx) để có cấu trúc và văn bản chuẩn nhất.
    - Nếu không có Word, bóc tách từ PDF.
    - Trả về (metadata, parsed_units).
    """
    docx_file = None
    pdf_file = None
    other_files = []

    for f in files:
        ext = os.path.splitext(f['original_filename'])[1].lower()
        if ext in ('.docx', '.doc'):
            docx_file = f
        elif ext == '.pdf':
            pdf_file = f
        else:
            other_files.append(f)

    extracted_text = ""
    extract_error = None
    # Ưu tiên Word vì trích xuất không bị đứt dòng hay gãy font tiếng Việt
    if docx_file and os.path.exists(docx_file['file_path']):
        try:
            extracted_text = extract_text_from_docx(docx_file['file_path'])
        except Exception as e:
            extract_error = e
    if not extracted_text and pdf_file and os.path.exists(pdf_file['file_path']):
        try:
            extracted_text = extract_text_from_pdf(pdf_file['file_path'])
            extract_error = None
        except Exception as e:
            if not extract_error:
                extract_error = e
    if not extracted_text and manual_metadata and manual_metadata.get('manual_text'):
        extracted_text = manual_metadata['manual_text']
        extract_error = None

    if not extracted_text and extract_error is not None:
        raise extract_error

    # Phát hiện metadata từ text
    auto_meta = detect_metadata(extracted_text)

    # Kết hợp với metadata người dùng điền (ưu tiên thông tin người dùng xác nhận)
    final_meta = auto_meta.copy()
    if manual_metadata:
        for k, v in manual_metadata.items():
            if v and str(v).strip():
                final_meta[k] = str(v).strip()

    # Luôn làm sạch tên cơ quan ban hành
    if final_meta.get('issuer'):
        final_meta['issuer'] = clean_issuer_name(final_meta['issuer'])

    # Lưu trữ nội dung thô toàn văn
    final_meta['full_text'] = extracted_text
    final_meta['extraction_source'] = "docx" if docx_file else ("pdf" if pdf_file else "text")

    # Bóc tách cấu trúc phân cấp
    parsed_units = parse_legal_text(extracted_text) if extracted_text else []

    # Tự động quét từ Điều 'Hiệu lực thi hành' để lấy Ngày có hiệu lực và Văn bản bị thay thế
    eff_info = detect_effectiveness_and_relations(parsed_units, extracted_text)
    if eff_info.get('effective_date') and (not manual_metadata or not manual_metadata.get('effective_date')):
        final_meta['effective_date'] = eff_info['effective_date']
    if eff_info.get('replaces'):
        final_meta['replaces_doc'] = ", ".join(eff_info['replaces'])
    final_meta['effectiveness_info'] = eff_info

    return final_meta, parsed_units

def build_official_legal_view(doc: Dict[str, Any], hierarchy: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Xây dựng cấu trúc hiển thị toàn văn chuẩn thể thức văn bản quy phạm pháp luật
    Việt Nam (Nghị định 30/2020/NĐ-CP):
    - Góc trái: Cơ quan ban hành, Số hiệu
    - Góc phải: Quốc hiệu, Tiêu ngữ, Địa danh ngày tháng
    - Giữa: Loại văn bản, Trích yếu
    - Căn cứ ban hành (in nghiêng)
    - Toàn bộ Chương, Điều, Khoản, Điểm thụt lề chuẩn
    - Cuối: Nơi nhận và Chức vụ người ký
    """
    issuer = clean_issuer_name(doc.get('issuer', 'CƠ QUAN BAN HÀNH')).upper()
    code = doc.get('code', '')
    doc_type = doc.get('doc_type', 'VĂN BẢN').upper()
    title = doc.get('title', '')
    issue_date = doc.get('issue_date', '')
    signer = doc.get('signer', '')

    # Định dạng ngày ban hành kiểu Việt Nam: Hà Nội, ngày ... tháng ... năm ...
    date_str = ""
    if issue_date and '-' in issue_date:
        parts = issue_date.split('-')
        if len(parts) == 3:
            date_str = f"Hà Nội, ngày {int(parts[2]):02d} tháng {int(parts[1]):02d} năm {parts[0]}"
    if not date_str:
        date_str = "Ngày ban hành: " + (issue_date or "Chưa rõ")

    # Tách các units: phần mở đầu (preamble), các điều khoản (articles), phần kết (closings)
    preamble_units = []
    body_units = []
    closing_units = []

    for u in hierarchy:
        utype = u.get('unit_type')
        if utype == 'preamble':
            # Lọc bỏ quốc hiệu tiêu ngữ nếu bị dính trong nội dung preamble
            raw_lines = u.get('content', '').split('\n')
            clean_lines = []
            for l in raw_lines:
                sl = l.strip()
                if not sl:
                    continue
                # Bỏ qua nếu là dòng quốc hiệu tiêu ngữ lặp lại
                if re.search(r'CỘNG\s+H[ÒO]A\s+XÃ\s+HỘI\s+CHỦ\s+NGHĨA|ĐỘC\s+LẬP\s*[-–—]\s*TỰ\s+DO|Số\s*:', sl, re.IGNORECASE):
                    continue
                clean_lines.append(sl)
            if clean_lines:
                u_copy = dict(u)
                u_copy['content_lines'] = clean_lines
                preamble_units.append(u_copy)
        elif 'nơi nhận' in u.get('unit_number', '').lower() or 'nơi nhận' in u.get('content', '').lower()[:30]:
            closing_units.append(u)
        else:
            body_units.append(u)

    return {
        "issuer": issuer,
        "code": code,
        "date_str": date_str,
        "doc_type": doc_type,
        "title": title,
        "signer": signer,
        "preamble_units": preamble_units,
        "body_units": body_units,
        "closing_units": closing_units
    }

