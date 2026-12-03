import html
from typing import List, Dict, Any, Tuple

# Bảng màu sắc chuyên nghiệp cho các nhánh Chương
BRANCH_COLORS = [
    {"stroke": "#2563eb", "bg": "#eff6ff", "text": "#1e40af", "badge": "#3b82f6"}, # Blue
    {"stroke": "#059669", "bg": "#ecfdf5", "text": "#065f46", "badge": "#10b981"}, # Emerald
    {"stroke": "#7c3aed", "bg": "#f5f3ff", "text": "#5b21b6", "badge": "#8b5cf6"}, # Purple
    {"stroke": "#d97706", "bg": "#fffbeb", "text": "#92400e", "badge": "#f59e0b"}, # Amber
    {"stroke": "#e11d48", "bg": "#fff1f2", "text": "#9f1239", "badge": "#f43f5e"}, # Rose
    {"stroke": "#0891b2", "bg": "#ecfeff", "text": "#155e75", "badge": "#06b6d4"}, # Cyan
    {"stroke": "#4f46e5", "bg": "#eef2ff", "text": "#3730a3", "badge": "#6366f1"}, # Indigo
    {"stroke": "#65a30d", "bg": "#f7fee7", "text": "#3f6212", "badge": "#84cc16"}, # Lime
]

def build_tree_structure(units: List[Dict[str, Any]], doc_info: Dict[str, Any]) -> Dict[str, Any]:
    """
    Chuyển đổi danh sách phẳng các units thành cây phân cấp:
    Root (Văn bản) -> Chương / Phần -> Điều -> Khoản
    """
    root = {
        "id": "root",
        "type": "root",
        "code": doc_info.get("code", "VĂN BẢN"),
        "title": doc_info.get("title", "Sơ đồ cấu trúc văn bản"),
        "doc_type": doc_info.get("doc_type", "Văn bản"),
        "children": []
    }

    current_chapter = None
    orphan_articles = []

    for u in units:
        utype = u.get("unit_type")

        if utype in ("chapter", "part"):
            current_chapter = {
                "id": f"u_{u.get('order_index', len(root['children']))}",
                "unit_id": u.get("id"),
                "type": utype,
                "number": u.get("unit_number", ""),
                "title": u.get("unit_title", "") or u.get("unit_number", ""),
                "children": []
            }
            root["children"].append(current_chapter)

        elif utype == "article":
            art_node = {
                "id": f"u_{u.get('order_index')}",
                "unit_id": u.get("id"),
                "type": "article",
                "number": u.get("unit_number", ""),
                "title": u.get("unit_title", "") or u.get("unit_number", ""),
                "content_preview": (u.get("content", "")[:120] + "...") if u.get("content") else "",
                "children": []
            }
            if current_chapter is not None:
                current_chapter["children"].append(art_node)
            else:
                orphan_articles.append(art_node)

        elif utype == "clause":
            # Gắn vào Điều gần nhất
            target_art = None
            if current_chapter and current_chapter["children"]:
                target_art = current_chapter["children"][-1]
            elif orphan_articles:
                target_art = orphan_articles[-1]

            if target_art:
                clause_node = {
                    "id": f"u_{u.get('order_index')}",
                    "unit_id": u.get("id"),
                    "type": "clause",
                    "number": u.get("unit_number", ""),
                    "title": (u.get("content", "")[:80] + "...") if u.get("content") else ""
                }
                target_art["children"].append(clause_node)

    # Nếu có các Điều không nằm trong Chương nào (như văn bản ngắn không chia chương)
    if orphan_articles:
        if root["children"]:
            # Tạo nhóm quy định chung
            general_group = {
                "id": "group_general",
                "type": "chapter",
                "number": "Các điều khoản",
                "title": "Nội dung quy định",
                "children": orphan_articles
            }
            root["children"].insert(0, general_group)
        else:
            root["children"] = orphan_articles

    return root

def generate_svg_mindmap(units: List[Dict[str, Any]], doc_info: Dict[str, Any], show_clauses: bool = True) -> str:
    """
    Sinh mã SVG hoàn chỉnh cho sơ đồ Mindmap phân nhánh cực nét, trực quan.
    Bố cục:
    - Root nằm ở cột 1 (trái)
    - Các Chương phân bố ở cột 2
    - Các Điều phân bố ở cột 3
    - Tự động đo khoảng cách, vẽ đường cong Bezier mềm mại
    """
    tree = build_tree_structure(units, doc_info)

    # Nếu văn bản chưa có đơn vị phân tích
    if not tree["children"]:
        return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 200" width="100%" height="200">
            <rect width="100%" height="100%" fill="#f8fafc" rx="12"/>
            <text x="400" y="105" text-anchor="middle" fill="#64748b" font-family="sans-serif" font-size="16">
                Chưa có dữ liệu phân tích cấu trúc Điều/Khoản để sinh Mindmap.
            </text>
        </svg>"""

    # Tính toán tọa độ không gian (Layout Engine)
    # Cột 1: Root Node (x = 50, y = trung tâm)
    # Cột 2: Chương/Phần (x = 450)
    # Cột 3: Điều (x = 850)
    root_width = 300
    root_height = 90

    chap_width = 320
    chap_height = 65

    art_width = 380
    art_height = 55

    col_gap_1 = 120
    col_gap_2 = 120

    x_root = 60
    x_chap = x_root + root_width + col_gap_1
    x_art = x_chap + chap_width + col_gap_2

    row_gap = 18

    # Đo tổng chiều cao theo các Điều
    items_positions = []
    current_y = 60

    chap_positions = []
    art_positions = []
    connectors = []

    for chap_idx, chap in enumerate(tree["children"]):
        color = BRANCH_COLORS[chap_idx % len(BRANCH_COLORS)]
        chap_articles = chap.get("children", [])
        
        chap_start_y = current_y

        if chap.get("type") == "article":
            # Trường hợp văn bản không có chương, root chứa thẳng các điều
            art_y = current_y
            art_positions.append({
                "x": x_chap,
                "y": art_y,
                "width": art_width,
                "height": art_height,
                "node": chap,
                "color": color,
                "clause_count": len(chap.get("children", []))
            })
            current_y += art_height + row_gap
        else:
            if not chap_articles:
                chap_articles_count = 1
                art_mid_y = current_y + chap_height / 2
                current_y += chap_height + row_gap
            else:
                for art in chap_articles:
                    art_y = current_y
                    art_positions.append({
                        "x": x_art,
                        "y": art_y,
                        "width": art_width,
                        "height": art_height,
                        "node": art,
                        "color": color,
                        "parent_chap_idx": chap_idx,
                        "clause_count": len(art.get("children", []))
                    })
                    current_y += art_height + row_gap

            chap_end_y = current_y - row_gap
            chap_y = (chap_start_y + chap_end_y) / 2 - (chap_height / 2)
            chap_positions.append({
                "x": x_chap,
                "y": chap_y,
                "width": chap_width,
                "height": chap_height,
                "node": chap,
                "color": color,
                "art_count": len(chap_articles)
            })

    total_canvas_height = max(current_y + 80, 500)
    total_canvas_width = x_art + art_width + 100

    y_root = total_canvas_height / 2 - (root_height / 2)

    # Xây dựng các đường nối Bezier
    # Từ Root tới các Chương
    for c in chap_positions:
        x1 = x_root + root_width
        y1 = y_root + root_height / 2
        x2 = c["x"]
        y2 = c["y"] + c["height"] / 2
        cx1 = x1 + (x2 - x1) * 0.55
        cy1 = y1
        cx2 = x1 + (x2 - x1) * 0.45
        cy2 = y2
        path_d = f"M {x1:.1f} {y1:.1f} C {cx1:.1f} {cy1:.1f}, {cx2:.1f} {cy2:.1f}, {x2:.1f} {y2:.1f}"
        connectors.append({
            "d": path_d,
            "color": c["color"]["stroke"],
            "width": 3
        })

    # Từ Chương tới các Điều
    for a in art_positions:
        chap_idx = a.get("parent_chap_idx")
        if chap_idx is not None and chap_idx < len(chap_positions):
            c = chap_positions[chap_idx]
            x1 = c["x"] + c["width"]
            y1 = c["y"] + c["height"] / 2
            x2 = a["x"]
            y2 = a["y"] + a["height"] / 2
            cx1 = x1 + (x2 - x1) * 0.55
            cy1 = y1
            cx2 = x1 + (x2 - x1) * 0.45
            cy2 = y2
            path_d = f"M {x1:.1f} {y1:.1f} C {cx1:.1f} {cy1:.1f}, {cx2:.1f} {cy2:.1f}, {x2:.1f} {y2:.1f}"
            connectors.append({
                "d": path_d,
                "color": a["color"]["stroke"],
                "width": 2
            })

    # Render mã SVG
    doc_code_esc = html.escape(tree.get("code", "VĂN BẢN"))
    doc_title_esc = html.escape(tree.get("title", "")[:95] + ("..." if len(tree.get("title", "")) > 95 else ""))
    doc_type_esc = html.escape(tree.get("doc_type", "Văn bản"))

    svg_parts = []
    svg_parts.append(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_canvas_width} {total_canvas_height}" width="{total_canvas_width}" height="{total_canvas_height}" style="background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
    <defs>
        <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%" filterUnits="userSpaceOnUse">
            <feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#0f172a" flood-opacity="0.08"/>
        </filter>
        <filter id="glow" x="-10%" y="-10%" width="120%" height="120%">
            <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#2563eb" flood-opacity="0.18"/>
        </filter>
        <linearGradient id="rootGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#1e3a8a"/>
            <stop offset="100%" stop-color="#2563eb"/>
        </linearGradient>
    </defs>
    
    <!-- Background Grid Subtitle -->
    <text x="40" y="35" font-size="14" font-weight="600" fill="#64748b" letter-spacing="1">SƠ ĐỒ TƯ DUY PHÂN NHÁNH VĂN BẢN QUY PHẠM PHÁP LUẬT (MINDMAP)</text>
    <text x="{total_canvas_width - 40}" y="35" text-anchor="end" font-size="12" fill="#94a3b8">Hệ thống hóa bởi LexMaster Pro</text>

    <!-- Connectors / Bezier Branches -->
    <g class="connectors">""")

    for conn in connectors:
        svg_parts.append(f"""        <path d="{conn['d']}" fill="none" stroke="{conn['color']}" stroke-width="{conn['width']}" stroke-opacity="0.65" stroke-linecap="round"/>""")

    svg_parts.append("    </g>\n    <!-- Nodes -->\n    <g class=\"nodes\">")

    # 1. Root Node
    svg_parts.append(f"""
        <!-- ROOT NODE -->
        <g id="mindmap_root" filter="url(#glow)" style="cursor: pointer;">
            <rect x="{x_root}" y="{y_root}" width="{root_width}" height="{root_height}" rx="14" fill="url(#rootGrad)"/>
            <rect x="{x_root + 14}" y="{y_root + 14}" width="70" height="20" rx="4" fill="#3b82f6" fill-opacity="0.4"/>
            <text x="{x_root + 49}" y="{y_root + 28}" text-anchor="middle" font-size="11" font-weight="700" fill="#ffffff">{doc_type_esc.upper()}</text>
            <text x="{x_root + 95}" y="{y_root + 29}" font-size="13" font-weight="700" fill="#93c5fd">{doc_code_esc}</text>
            <text x="{x_root + 18}" y="{y_root + 56}" font-size="13" font-weight="600" fill="#ffffff">{doc_title_esc[:36]}</text>
            <text x="{x_root + 18}" y="{y_root + 75}" font-size="12" fill="#e0e7ff">{doc_title_esc[36:72] + ('...' if len(doc_title_esc) > 72 else '')}</text>
        </g>
    """)

    # 2. Chương / Phần Nodes
    for c in chap_positions:
        num = html.escape(c["node"].get("number", ""))
        title = html.escape(c["node"].get("title", ""))
        if title == num:
            title = ""
        color = c["color"]
        art_count = c.get("art_count", 0)

        svg_parts.append(f"""
        <!-- CHAPTER NODE: {num} -->
        <g class="chapter-node" filter="url(#shadow)" style="cursor: pointer;">
            <rect x="{c['x']}" y="{c['y']}" width="{c['width']}" height="{c['height']}" rx="10" fill="{color['bg']}" stroke="{color['stroke']}" stroke-width="2"/>
            <rect x="{c['x'] + 12}" y="{c['y'] + 10}" width="90" height="22" rx="6" fill="{color['badge']}"/>
            <text x="{c['x'] + 57}" y="{c['y'] + 25}" text-anchor="middle" font-size="12" font-weight="700" fill="#ffffff">{num}</text>
            
            <circle cx="{c['x'] + c['width'] - 22}" cy="{c['y'] + 21}" r="12" fill="{color['stroke']}"/>
            <text x="{c['x'] + c['width'] - 22}" y="{c['y'] + 25}" text-anchor="middle" font-size="11" font-weight="700" fill="#ffffff">{art_count}</text>

            <text x="{c['x'] + 14}" y="{c['y'] + 48}" font-size="12" font-weight="600" fill="{color['text']}">{title[:42] + ('...' if len(title) > 42 else '')}</text>
        </g>
        """)

    # 3. Điều Nodes
    for a in art_positions:
        num = html.escape(a["node"].get("number", ""))
        title = html.escape(a["node"].get("title", ""))
        color = a["color"]
        clauses = a.get("clause_count", 0)
        unit_id = a["node"].get("unit_id", "")

        svg_parts.append(f"""
        <!-- ARTICLE NODE: {num} -->
        <g class="article-node" data-unit-id="{unit_id}" data-article="{num}" filter="url(#shadow)" style="cursor: pointer;">
            <rect x="{a['x']}" y="{a['y']}" width="{a['width']}" height="{a['height']}" rx="8" fill="#ffffff" stroke="{color['stroke']}" stroke-width="1.2"/>
            <rect x="{a['x']}" y="{a['y']}" width="6" height="{a['height']}" rx="3" fill="{color['stroke']}"/>
            
            <text x="{a['x'] + 18}" y="{a['y'] + 22}" font-size="12" font-weight="700" fill="{color['text']}">{num}</text>
            <text x="{a['x'] + 85}" y="{a['y'] + 22}" font-size="12" font-weight="500" fill="#334155">{title[:38] + ('...' if len(title) > 38 else '')}</text>
            
            <text x="{a['x'] + 18}" y="{a['y'] + 42}" font-size="11" fill="#64748b">
                Quy định chi tiết{f' • {clauses} khoản' if clauses > 0 else ''}
            </text>
            
            <circle cx="{a['x'] + a['width'] - 20}" cy="{a['y'] + a['height'] / 2}" r="10" fill="#f1f5f9"/>
            <path d="M {a['x'] + a['width'] - 22} {a['y'] + a['height'] / 2 - 4} L {a['x'] + a['width'] - 18} {a['y'] + a['height'] / 2} L {a['x'] + a['width'] - 22} {a['y'] + a['height'] / 2 + 4}" stroke="#64748b" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        </g>
        """)

    svg_parts.append("    </g>\n</svg>")
    return "\n".join(svg_parts)
