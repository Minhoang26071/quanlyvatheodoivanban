# -*- coding: utf-8 -*-
"""
Module parser tên văn bản thông minh dùng chung cho Desktop App và Web App.
Hỗ trợ tự động nhận diện và phân tích chính xác cả 2 định dạng tên file văn bản:
- Định dạng 1: teenloaivanban_đơnvi_so_ngaythangnam_trichyeu
- Định dạng 2: teenloaivanban_so_đơnvi_ngaythangnam_trichyeu
"""

import os
import re
from datetime import datetime

# Danh sách từ điển viết tắt và tên loại văn bản chuẩn hóa
DOC_TYPES_MAP = {
    # Viết tắt
    'CV': 'Công văn',
    'QĐ': 'Quyết định',
    'QD': 'Quyết định',
    'TT': 'Thông tư',
    'TTR': 'Tờ trình',
    'TTRINH': 'Tờ trình',
    'KH': 'Kế hoạch',
    'BC': 'Báo cáo',
    'TB': 'Thông báo',
    'HD': 'Hướng dẫn',
    'HĐ': 'Hướng dẫn',
    'NQ': 'Nghị quyết',
    'PA': 'Phương án',
    'CT': 'Chỉ thị',
    'GM': 'Giấy mời',
    'QC': 'Quy chế',
    'QĐINH': 'Quy định',
    'QĐNH': 'Quy định',
    'QDNH': 'Quy định',
    'TC': 'Thông cáo',
    'CTR': 'Chương trình',
    'ĐA': 'Đề án',
    'DA': 'Đề án',
    'BB': 'Biên bản',
    'HĐỒNG': 'Hợp đồng',
    'HDONG': 'Hợp đồng',
    'CĐ': 'Công điện',
    'CD': 'Công điện',
    'BGN': 'Bản ghi nhớ',
    'BTT': 'Bản thỏa thuận',
    'GUQ': 'Giấy ủy quyền',
    'GGT': 'Giấy giới thiệu',
    'GNP': 'Giấy nghỉ phép',
    'PG': 'Phiếu gửi',
    'PC': 'Phiếu chuyển',
    'PB': 'Phiếu báo',
    'THC': 'Thư công',
    'KL': 'Kết luận',
    'NĐ': 'Nghị định',
    'ND': 'Nghị định',

    # Tiếng Việt không dấu / dạng từ ghép
    'CONGVAN': 'Công văn',
    'QUYETDINH': 'Quyết định',
    'THONGTU': 'Thông tư',
    'TOTRINH': 'Tờ trình',
    'KEHOACH': 'Kế hoạch',
    'BAOCAO': 'Báo cáo',
    'THONGBAO': 'Thông báo',
    'HUONGDAN': 'Hướng dẫn',
    'NGHIQUYET': 'Nghị quyết',
    'PHUONGAN': 'Phương án',
    'CHITHI': 'Chỉ thị',
    'GIAYMOI': 'Giấy mời',
    'QUYCHE': 'Quy chế',
    'QUYDINH': 'Quy định',
    'THONGCAO': 'Thông cáo',
    'CHUONGTRINH': 'Chương trình',
    'DEAN': 'Đề án',
    'DUAN': 'Dự án',
    'BIENBAN': 'Biên bản',
    'HOPDONG': 'Hợp đồng',
    'CONGDIEN': 'Công điện',
    'NGHIDINH': 'Nghị định',
    'KETLUAN': 'Kết luận',
}

# Danh sách loại văn bản mặc định
DANH_SACH_LOAI_VB = [
    "Biên bản", "Báo cáo", "Chỉ thị", "Chương trình", "Công văn", 
    "Giấy mời", "Hướng dẫn", "Kế hoạch", "Nghị quyết", "Phương án", 
    "Quy chế", "Quy định", "Quyết định", "Thông báo", "Tờ trình", "Đề án", "Nghị định"
]

# Danh sách đơn vị trong ngành
DON_VI_TRONG_NGANH = [
    # Các phòng ban CATP
    "Phòng Tham mưu(PV01)", "Phòng Hồ sơ(PV06)", "Phòng Tổ chức cán bộ(PX01)", 
    "Phòng Công tác Đảng và công tác Chính trị(PX03)", "Thanh tra Công an Thành phố(PX05)", 
    "Ủy ban kiểm tra(PX06)", "Văn phòng Cơ quan Cảnh sát điều tra(PC01)", 
    "Phòng Cảnh sát hình sự(PC02)", "Phòng Cảnh sát kinh tế, tham nhũng và môi trường(PC03)", 
    "Phòng Cảnh sát điều tra tội phạm về ma túy(PC04)", "Phòng Cảnh sát QLHC về TTXH(PC06)", 
    "Phòng Cảnh sát PCCC & CNCH(PC07)", "Phòng Cảnh sát giao thông(PC08)", 
    "Phòng Kỹ thuật hình sự(PC09)", "Phòng Cảnh sát THAHS và HTTP(PC10)", 
    "Phòng Cảnh sát cơ động(PK02)", "Phòng An ninh đối ngoại(PA01)", 
    "Phòng An ninh nội địa(PA02)", "Phòng An ninh chính trị nội bộ(PA03)", 
    "Phòng An ninh kinh tế(PA04)", "Phòng ANM và phòng chống TPSDCNC(PA05)", 
    "Phòng Kỹ thuật nghiệp vụ và ngoại tuyến(PA06)", "Phòng Quản lý xuất nhập cảnh(PA08)", 
    "Phòng An ninh điều tra(PA09)", "Bệnh viện Công an thành phố(PH06)", 
    "Phòng Hậu cần(PH10)",

    # Công an các quận, huyện
    "Công an quận Ninh Kiều", "Công an quận Bình Thủy", "Công an quận Cái Răng",
    "Công an quận Ô Môn", "Công an quận Thốt Nốt", "Công an huyện Phong Điền",
    "Công an huyện Thới Lai", "Công an huyện Cờ Đỏ", "Công an huyện Vĩnh Thạnh",

    # Các đội nghiệp vụ thuộc Phòng / Công an quận huyện
    "Đội 1 - Tham mưu Tổng hợp", "Đội 2 - Hướng dẫn Kiểm tra",
    "Đội 3 - Văn thư - Lưu trữ & CNTT", "Đội 4 - Kế hoạch Tài chính",
    "Đội An ninh", "Đội Cảnh sát hình sự", "Đội Cảnh sát ĐTTP về kinh tế và ma túy",
    "Đội Cảnh sát QLHC về TTXH", "Đội Cảnh sát giao thông - trật tự",
    "Đội Cảnh sát PCCC và CNCH", "Đội Cảnh sát THAHS và HTTP", "Đội Tổng hợp",

    # Cơ quan cấp Bộ / Trung ương
    "Bộ Công an", "Văn phòng Bộ Công an (V01)",
    "Cục An ninh mạng và PCTP sử dụng CNC (A05)", "Cục Quản lý xuất nhập cảnh (A08)",
    "Cục Cảnh sát hình sự (C02)", "Cục Cảnh sát điều tra tội phạm về tham nhũng, kinh tế, buôn lậu (C03)",
    "Cục Cảnh sát điều tra tội phạm về ma túy (C04)", "Cục Cảnh sát QLHC về TTXH (C06)",
    "Cục Cảnh sát PCCC và CNCH (C07)", "Cục Cảnh sát giao thông (C08)"
]

# Danh sách đơn vị ngoài ngành
DON_VI_NGOAI_NGANH = [
    "Thành ủy Cần Thơ", "Hội đồng nhân dân thành phố Cần Thơ", "Ủy ban nhân dân thành phố Cần Thơ",
    "Văn phòng Ủy ban nhân dân thành phố", "Trung tâm Phục vụ hành chính công", 
    "Sở Khoa học và Công nghệ", "Sở Nội vụ", "Sở Tài chính", 
    "Sở Nông nghiệp và Môi trường", "Sở Xây dựng", "Sở Y tế", "Sở Công thương", 
    "Sở Văn hóa, Thể thao và Du lịch", "Sở Giáo dục và Đào tạo", "Sở Tư pháp", 
    "Sở Ngoại vụ", "Sở Dân tộc và Tôn giáo", "Ban Quản lý các KCN", 
    "Thanh tra thành phố", "Viện Kiểm sát nhân dân thành phố Cần Thơ", "Tòa án nhân dân thành phố Cần Thơ", 
    "Cục Thi hành án dân sự", "Kho bạc Nhà nước Cần Thơ", "Ngân hàng Nhà nước chi nhánh Cần Thơ"
]

# Ánh xạ mã phòng ban sang tên đầy đủ
MA_DON_VI_MAP = {}
for dv in DON_VI_TRONG_NGANH:
    match = re.search(r'\((P[A-Z0-9]+)\)', dv)
    if match:
        ma = match.group(1).upper()
        MA_DON_VI_MAP[ma] = dv


def parse_date_string(date_str):
    """
    Nhận diện ngày tháng năm từ chuỗi:
    - ddMMyyyy (04112026)
    - yyyyMMdd (20261104)
    - dd-MM-yyyy, yyyy-MM-dd, dd/MM/yyyy, yyyy/MM/dd, dd.MM.yyyy
    Trả về 'YYYY-MM-DD' hoặc None.
    """
    if not date_str:
        return None
    s = date_str.strip()
    
    # 8 chữ số liên tiếp
    if len(s) == 8 and s.isdigit():
        # Kiểm tra ddMMyyyy trước
        try:
            d = datetime.strptime(s, "%d%m%Y")
            if 1970 <= d.year <= 2099 and 1 <= d.month <= 12 and 1 <= d.day <= 31:
                return d.strftime("%Y-%m-%d")
        except ValueError:
            pass
        # Thử yyyyMMdd
        try:
            d = datetime.strptime(s, "%Y%m%d")
            if 1970 <= d.year <= 2099 and 1 <= d.month <= 12 and 1 <= d.day <= 31:
                return d.strftime("%Y-%m-%d")
        except ValueError:
            pass

    # Có ký tự phân cách -, /, .
    formats = [
        "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d",
        "%d.%m.%Y", "%Y.%m.%d", "%d-%m-%y", "%d/%m/%y"
    ]
    for fmt in formats:
        try:
            d = datetime.strptime(s, fmt)
            if 1970 <= d.year <= 2099:
                return d.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


def is_likely_unit(token):
    """
    Kiểm tra xem token có phải là Đơn Vị / Cơ Quan hay không.
    """
    if not token:
        return False
    t_clean = token.strip().upper()
    
    # Mã phòng ban công an: PV01, PX03, PC02, PA01, PK02, PH10...
    if re.match(r'^(P[A-Z]\d{2}|P[A-Z0-9]{3,4})$', t_clean):
        return True
    
    # Ký hiệu cơ quan nhà nước quen thuộc
    cq_keywords = {
        'UBND', 'BCA', 'CATP', 'HĐND', 'HDND', 'VP', 'STC', 'SXD', 'SYT', 
        'SNV', 'VKS', 'TAND', 'CAND', 'CAQ', 'CAH', 'CAP', 'PCST', 'TTCP', 
        'TW', 'C01', 'C02', 'C03', 'C04', 'A01', 'A02', 'A03', 'A04', 'V01',
        'BQP', 'BGD', 'BYT', 'BNV', 'BTP', 'BTC', 'NHNN', 'KBNN'
    }
    if t_clean in cq_keywords:
        return True
        
    t_lower = token.strip().lower()
    for kw in ['phòng', 'sở', 'ban', 'viện', 'tòa', 'cục', 'chi cục', 'ủy ban', 'công an', 'trung tâm', 'ubnd']:
        if kw in t_lower:
            return True
            
    # Bắt đầu bằng chữ cái và không có số đứng đầu
    if t_clean and t_clean[0].isalpha() and not any(c.isdigit() for c in t_clean[:2]):
        if not any(c.isdigit() for c in t_clean):
            return True

    return False


def is_likely_doc_number(token):
    """
    Kiểm tra xem token có phải là Số Hiệu Văn Bản hay không.
    Ví dụ: '123', '01', '456-QĐ', '12/KH-CA', '105/BC', '2026'
    """
    if not token:
        return False
    t = token.strip()
    
    # Toàn bộ là số
    if t.isdigit():
        return True
        
    # Bắt đầu bằng số (ví dụ: 123-BC, 45/QĐ, 01b)
    if re.match(r'^\d+[\/\-A-Za-z0-9_]*$', t):
        return True
        
    return False


def normalize_doc_type(raw_type):
    """
    Chuẩn hóa tên loại văn bản (từ viết tắt hoặc từ không dấu sang tiếng Việt có dấu).
    """
    if not raw_type:
        return "Công văn"
    cleaned = raw_type.strip()
    key = cleaned.upper()
    
    if key in DOC_TYPES_MAP:
        return DOC_TYPES_MAP[key]
        
    # Kiểm tra trong DANH_SACH_LOAI_VB
    for lvb in DANH_SACH_LOAI_VB:
        if lvb.lower() == cleaned.lower():
            return lvb
            
    return cleaned


def extract_info_from_filename(filename, match_full_unit_name=True):
    """
    Bóc tách thông tin văn bản từ tên file, hỗ trợ cả 2 định dạng cấu trúc:
    1) teenloaivanban_đơnvi_so_ngaythangnam_trichyeu
    2) teenloaivanban_so_đơnvi_ngaythangnam_trichyeu

    Trả về tuple: (so_hieu, don_vi_bh, ngay_ban_hanh, trich_yeu, loai_van_ban)
    """
    base_name = os.path.splitext(filename)[0]
    parts = base_name.split('_')
    parts = [p.strip() for p in parts if p.strip()]
    
    today_str = datetime.now().strftime("%Y-%m-%d")
    
    if not parts:
        return "", "", today_str, f"[Cần phân loại] {filename}", "Công văn"

    # 1. Xác định Loại Văn Bản
    loai_van_ban = normalize_doc_type(parts[0])
    
    # 2. Trường hợp tên file có từ 5 phần trở lên:
    if len(parts) >= 5:
        date_idx = -1
        ngay_bh = None
        
        # Thử vị trí 3 trước (chuẩn của cả 2 cấu trúc)
        parsed_d = parse_date_string(parts[3])
        if parsed_d:
            date_idx = 3
            ngay_bh = parsed_d
        else:
            # Dò tìm từ index 1 đến index 4 xem có phần tử nào là ngày không
            for idx in range(1, min(len(parts), 5)):
                parsed_d = parse_date_string(parts[idx])
                if parsed_d:
                    date_idx = idx
                    ngay_bh = parsed_d
                    break
                    
        if not ngay_bh:
            ngay_bh = today_str
            date_idx = 3

        # Phân biệt giữa Đơn vị và Số hiệu:
        if date_idx >= 3:
            part_a = parts[1]
            part_b = parts[2]
            
            is_so_a = is_likely_doc_number(part_a)
            is_so_b = is_likely_doc_number(part_b)
            is_unit_a = is_likely_unit(part_a)
            is_unit_b = is_likely_unit(part_b)

            # - TH 1: part_a là số, part_b là đơn vị -> Định dạng 2 (loai_so_donvi_ngay_trichyeu)
            if is_so_a and not is_so_b:
                so_hieu = part_a
                don_vi_bh = part_b
            # - TH 2: part_b là số, part_a là đơn vị -> Định dạng 1 (loai_donvi_so_ngay_trichyeu)
            elif is_so_b and not is_so_a:
                so_hieu = part_b
                don_vi_bh = part_a
            # - TH 3: Cả hai cùng có số hoặc chữ nhưng một cái là đơn vị rõ ràng
            elif is_unit_a and not is_unit_b:
                don_vi_bh = part_a
                so_hieu = part_b
            elif is_unit_b and not is_unit_a:
                don_vi_bh = part_b
                so_hieu = part_a
            # - TH 4: Ký tự đầu tiên
            elif part_a[0].isdigit() and not part_b[0].isdigit():
                so_hieu = part_a
                don_vi_bh = part_b
            elif part_b[0].isdigit() and not part_a[0].isdigit():
                so_hieu = part_b
                don_vi_bh = part_a
            else:
                # Mặc định theo Định dạng 1: đơn vị trước, số sau
                don_vi_bh = part_a
                so_hieu = part_b

            trich_yeu = "_".join(parts[date_idx + 1:]) if len(parts) > date_idx + 1 else base_name
            
        else:
            remaining = [p for i, p in enumerate(parts[1:], 1) if i != date_idx]
            if len(remaining) >= 2:
                p1, p2 = remaining[0], remaining[1]
                if is_likely_doc_number(p1) and not is_likely_doc_number(p2):
                    so_hieu, don_vi_bh = p1, p2
                else:
                    don_vi_bh, so_hieu = p1, p2
                trich_yeu = "_".join(remaining[2:]) if len(remaining) > 2 else base_name
            else:
                don_vi_bh = remaining[0] if remaining else ""
                so_hieu = ""
                trich_yeu = base_name

    # 3. Trường hợp 4 phần tử
    elif len(parts) == 4:
        p1, p2, p3 = parts[1], parts[2], parts[3]
        p3_date = parse_date_string(p3)
        if p3_date:
            ngay_bh = p3_date
            trich_yeu = f"{loai_van_ban} {p1} {p2}"
            if is_likely_doc_number(p1) and not is_likely_doc_number(p2):
                so_hieu, don_vi_bh = p1, p2
            else:
                don_vi_bh, so_hieu = p1, p2
        else:
            ngay_bh = today_str
            trich_yeu = p3
            if is_likely_doc_number(p1) and not is_likely_doc_number(p2):
                so_hieu, don_vi_bh = p1, p2
            else:
                don_vi_bh, so_hieu = p1, p2

    # 4. Trường hợp 3 phần tử
    elif len(parts) == 3:
        p1, p2 = parts[1], parts[2]
        ngay_bh = today_str
        trich_yeu = base_name
        if is_likely_doc_number(p1) and not is_likely_doc_number(p2):
            so_hieu, don_vi_bh = p1, p2
        else:
            don_vi_bh, so_hieu = p1, p2

    else:
        return "", "", today_str, f"[Cần phân loại] {filename}", loai_van_ban

    # Ánh xạ mã đơn vị sang tên đầy đủ
    if match_full_unit_name and don_vi_bh:
        u_upper = don_vi_bh.upper()
        if u_upper in MA_DON_VI_MAP:
            don_vi_bh = MA_DON_VI_MAP[u_upper]

    return so_hieu.strip(), don_vi_bh.strip(), ngay_bh, trich_yeu.strip(), loai_van_ban
