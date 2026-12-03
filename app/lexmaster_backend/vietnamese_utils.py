import re
import unicodedata

# Bảng mã chuyển đổi ký tự tiếng Việt có dấu sang không dấu
VIETNAMESE_ACCENT_MAP = {
    'à': 'a', 'á': 'a', 'ả': 'a', 'ã': 'a', 'ạ': 'a',
    'ă': 'a', 'ằ': 'a', 'ắ': 'a', 'ẳ': 'a', 'ẵ': 'a', 'ặ': 'a',
    'â': 'a', 'ầ': 'a', 'ấ': 'a', 'ẩ': 'a', 'ẫ': 'a', 'ậ': 'a',
    'đ': 'd',
    'è': 'e', 'é': 'e', 'ẻ': 'e', 'ẽ': 'e', 'ẹ': 'e',
    'ê': 'e', 'ề': 'e', 'ế': 'e', 'ể': 'e', 'ễ': 'e', 'ệ': 'e',
    'ì': 'i', 'í': 'i', 'ỉ': 'i', 'ĩ': 'i', 'ị': 'i',
    'ò': 'o', 'ó': 'o', 'ỏ': 'o', 'õ': 'o', 'ọ': 'o',
    'ô': 'o', 'ồ': 'o', 'ố': 'o', 'ổ': 'o', 'ỗ': 'o', 'ộ': 'o',
    'ơ': 'o', 'ờ': 'o', 'ớ': 'o', 'ở': 'o', 'ỡ': 'o', 'ợ': 'o',
    'ù': 'u', 'ú': 'u', 'ủ': 'u', 'ũ': 'u', 'ụ': 'u',
    'ư': 'u', 'ừ': 'u', 'ứ': 'u', 'ử': 'u', 'ữ': 'u', 'ự': 'u',
    'ỳ': 'y', 'ý': 'y', 'ỷ': 'y', 'ỹ': 'y', 'ỵ': 'y',
    'Đ': 'D'
}

def remove_accents(text: str) -> str:
    """Chuyển đổi chuỗi tiếng Việt có dấu thành không dấu để hỗ trợ tìm kiếm linh hoạt."""
    if not text:
        return ""
    # Chuẩn hóa Unicode NFC trước
    text = unicodedata.normalize('NFC', text)
    result = []
    for char in text:
        lower_char = char.lower()
        if lower_char in VIETNAMESE_ACCENT_MAP:
            replacement = VIETNAMESE_ACCENT_MAP[lower_char]
            result.append(replacement.upper() if char.isupper() else replacement)
        else:
            result.append(char)
    return ''.join(result)

def clean_text(text: str) -> str:
    """Làm sạch khoảng trắng thừa, chuẩn hóa ngắt dòng."""
    if not text:
        return ""
    # Chuẩn hóa ký tự khoảng trắng
    text = text.replace('\xa0', ' ').replace('\r\n', '\n').replace('\r', '\n')
    # Thay nhiều dòng trống liên tiếp bằng 2 dòng trống
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

# Các biểu thức chính quy chuẩn theo kỹ thuật soạn thảo văn bản quy phạm pháp luật Việt Nam
RE_PART = re.compile(r'^\s*(PHẦN\s+(?:THỨ\s+[A-ZÀ-Ỹ]+|[IVXLCDM]+|[0-9]+))\b[:\.\s]*(.*)', re.IGNORECASE)
RE_CHAPTER = re.compile(r'^\s*(CHƯƠNG\s+(?:[IVXLCDM]+|[0-9]+))\b[:\.\s]*(.*)', re.IGNORECASE)
RE_SECTION = re.compile(r'^\s*(MỤC\s+(?:[0-9]+|[IVXLCDM]+))\b[:\.\s]*(.*)', re.IGNORECASE)
RE_SUBSECTION = re.compile(r'^\s*(TIỂU\s+MỤC\s+[0-9]+)\b[:\.\s]*(.*)', re.IGNORECASE)
RE_ARTICLE = re.compile(r'^\s*(Điều\s+[0-9]+[a-z]?)\b[\.\:\s]*(.*)', re.IGNORECASE)
RE_CLAUSE = re.compile(r'^\s*([0-9]+)\.\s*(.*)', re.IGNORECASE)
RE_POINT = re.compile(r'^\s*([a-zđ])\)\s*(.*)', re.IGNORECASE)

# Nhận diện số hiệu văn bản (vd: 13/2020/NĐ-CP, 05/2023/TT-BTP, 45/2019/QH14)
RE_DOC_CODE = re.compile(r'\b([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\-_]+)\b', re.IGNORECASE)

# Loại văn bản phổ biến
DOC_TYPES = [
    "Luật", "Bộ luật", "Nghị quyết", "Pháp lệnh", "Nghị định",
    "Thông tư", "Thông tư liên tịch", "Quyết định", "Chỉ thị",
    "Công văn", "Kế hoạch", "Quy chuẩn", "Văn bản hợp nhất"
]

STANDARDIZED_ISSUERS = [
    ("BỘ CÔNG AN", "Bộ Công an"),
    ("BỘ QUỐC PHÒNG", "Bộ Quốc phòng"),
    ("BỘ TƯ PHÁP", "Bộ Tư pháp"),
    ("BỘ TÀI CHÍNH", "Bộ Tài chính"),
    ("BỘ NỘI VỤ", "Bộ Nội vụ"),
    ("BỘ NGOẠI GIAO", "Bộ Ngoại giao"),
    ("BỘ KẾ HOẠCH VÀ ĐẦU TƯ", "Bộ Kế hoạch và Đầu tư"),
    ("BỘ CÔNG THƯƠNG", "Bộ Công Thương"),
    ("BỘ NÔNG NGHIỆP VÀ PHÁT TRIỂN NÔNG THÔN", "Bộ Nông nghiệp và Phát triển nông thôn"),
    ("BỘ GIAO THÔNG VẬN TẢI", "Bộ Giao thông vận tải"),
    ("BỘ XÂY DỰNG", "Bộ Xây dựng"),
    ("BỘ TÀI NGUYÊN VÀ MÔI TRƯỜNG", "Bộ Tài nguyên và Môi trường"),
    ("BỘ THÔNG TIN VÀ TRUYỀN THÔNG", "Bộ Thông tin và Truyền thông"),
    ("BỘ LAO ĐỘNG - THƯƠNG BINH VÀ XÃ HỘI", "Bộ Lao động - Thương binh và Xã hội"),
    ("BỘ LAO ĐỘNG, THƯƠNG BINH VÀ XÃ HỘI", "Bộ Lao động - Thương binh và Xã hội"),
    ("BỘ VĂN HÓA, THỂ THAO VÀ DU LỊCH", "Bộ Văn hóa, Thể thao và Du lịch"),
    ("BỘ VĂN HÓA - THỂ THAO VÀ DU LỊCH", "Bộ Văn hóa, Thể thao và Du lịch"),
    ("BỘ KHOA HỌC VÀ CÔNG NGHỆ", "Bộ Khoa học và Công nghệ"),
    ("BỘ GIÁO DỤC VÀ ĐÀO TẠO", "Bộ Giáo dục và Đào tạo"),
    ("BỘ Y TẾ", "Bộ Y tế"),
    ("NGÂN HÀNG NHÀ NƯỚC VIỆT NAM", "Ngân hàng Nhà nước Việt Nam"),
    ("THANH TRA CHÍNH PHỦ", "Thanh tra Chính phủ"),
    ("ỦY BAN THƯỜNG VỤ QUỐC HỘI", "Ủy ban Thường vụ Quốc hội"),
    ("QUỐC HỘI", "Quốc hội"),
    ("THỦ TƯỚNG CHÍNH PHỦ", "Thủ tướng Chính phủ"),
    ("CHÍNH PHỦ", "Chính phủ"),
    ("TÒA ÁN NHÂN DÂN TỐI CAO", "Tòa án nhân dân tối cao"),
    ("VIỆN KIỂM SÁT NHÂN DÂN TỐI CAO", "Viện kiểm sát nhân dân tối cao"),
    ("KIỂM TOÁN NHÀ NƯỚC", "Kiểm toán Nhà nước")
]

ISSUERS = [name for _, name in STANDARDIZED_ISSUERS] + ["UBND Tỉnh / Thành phố", "HĐND Tỉnh / Thành phố"]

def clean_issuer_name(raw_text: str) -> str:
    """Làm sạch tên cơ quan ban hành, loại bỏ hoàn toàn Quốc hiệu, Tiêu ngữ và rác văn bản."""
    if not raw_text:
        return ""
    raw_clean = raw_text.strip()
    upper = raw_clean.upper()

    for pattern, clean_name in STANDARDIZED_ISSUERS:
        if pattern in upper:
            return clean_name

    # Loại bỏ Quốc hiệu, Tiêu ngữ nếu bị nối liền
    cleaned = re.sub(r'CỘNG\s+H[ÒO]A\s+XÃ\s+HỘI\s+CHỦ\s+NGHĨA\s+VIỆT\s+NAM.*', '', raw_clean, flags=re.IGNORECASE)
    cleaned = re.sub(r'ĐỘC\s+LẬP\s*[-–—]\s*TỰ\s+DO\s*[-–—]\s*HẠNH\s+PHÚC.*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Số\s*:?.*', '', cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip(" -–—:;,.")
    return cleaned if cleaned else raw_text.strip()

