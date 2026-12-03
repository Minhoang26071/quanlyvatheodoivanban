# -*- coding: utf-8 -*-
"""
Scraper module for Quan Ly Van Ban Dieu Hanh.
Automates Edge browser via Selenium to log in, navigate, scrape documents,
handle retries, pagination, and multi-account sync.
"""

import os
import sys
import re
import time
import random
import logging
import tempfile
from datetime import datetime

# Configure safe UTF-8 output on Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
import selenium.webdriver.edge.webdriver
import selenium.webdriver.edge.service
import selenium.webdriver.edge.options
import selenium.webdriver.chromium.webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    WebDriverException,
    SessionNotCreatedException
)

import database

logger = logging.getLogger("VBDH_Scraper")


def get_installed_edge_version():
    """Detect the version of Microsoft Edge installed on the local system."""
    # 1. Try Windows Registry first (most authoritative)
    try:
        import winreg
        for key_root in [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]:
            for sub_key in [
                r"Software\Microsoft\Edge\BLBeacon",
                r"SOFTWARE\Microsoft\Edge\BLBeacon",
                r"SOFTWARE\WOW6432Node\Microsoft\Edge\BLBeacon"
            ]:
                try:
                    with winreg.OpenKey(key_root, sub_key) as k:
                        val, _ = winreg.QueryValueEx(k, "version")
                        if val and re.match(r'^\d+\.\d+\.\d+\.\d+$', str(val).strip()):
                            return str(val).strip()
                except Exception:
                    pass
    except Exception:
        pass

    # 2. Inspect Edge Application directories, picking the highest version directory
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application",
        r"C:\Program Files\Microsoft\Edge\Application",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application")
    ]
    detected_versions = []
    for c in candidates:
        if os.path.isdir(c):
            for item in os.listdir(c):
                if re.match(r'^\d+\.\d+\.\d+\.\d+$', item):
                    detected_versions.append(item)
    if detected_versions:
        def ver_key(v):
            try:
                return tuple(int(x) for x in v.split('.'))
            except Exception:
                return (0,)
        return max(detected_versions, key=ver_key)

    return None


def resolve_best_driver(installed_version=None):
    """
    Finds the best msedgedriver.exe matching the installed Edge version.
    Prioritizes driver matching major version (e.g. 156 vs 150).
    """
    if getattr(sys, 'frozen', False):
        app_dir = os.path.dirname(sys.executable)
        meipass = getattr(sys, '_MEIPASS', app_dir)
    else:
        app_dir = os.path.dirname(os.path.abspath(__file__))
        meipass = app_dir

    search_dirs = [
        os.path.join(os.path.dirname(app_dir), "driver"),
        os.path.join(app_dir, "driver"),
        os.path.join(meipass, "driver"),
        os.path.join(app_dir, "_internal", "driver"),
        app_dir
    ]

    major = None
    if installed_version:
        parts = installed_version.split(".")
        if parts:
            major = parts[0]

    # Priority 1: Driver named after major version, e.g. msedgedriver_156.exe or msedgedriver_150.exe
    if major:
        for d in search_dirs:
            p = os.path.join(d, f"msedgedriver_{major}.exe")
            if os.path.exists(p):
                return p

    # Priority 2: Standard msedgedriver.exe in driver folder
    for d in search_dirs:
        p = os.path.join(d, "msedgedriver.exe")
        if os.path.exists(p):
            return p

    # Priority 3: Check ~/.cache/selenium/msedgedriver/win64/<version>/msedgedriver.exe
    cache_base = os.path.expanduser(r"~/.cache/selenium/msedgedriver/win64")
    if os.path.isdir(cache_base):
        for sub in sorted(os.listdir(cache_base), reverse=True):
            if major and sub.startswith(major):
                cp = os.path.join(cache_base, sub, "msedgedriver.exe")
                if os.path.exists(cp):
                    return cp

    # Priority 4: Any msedgedriver*.exe in search_dirs
    for d in search_dirs:
        if os.path.isdir(d):
            for fname in os.listdir(d):
                if fname.lower().startswith("msedgedriver") and fname.lower().endswith(".exe"):
                    return os.path.join(d, fname)

    return None


TRICH_YEU_MARKERS = [
    r'\bV/v\b', r'\bv/v\b', r'\bVề việc\b', r'\bvề việc\b',
    r'\bKế hoạch\b', r'\bKH\b',
    r'\bThông báo\b', r'\bTB\b',
    r'\bQuyết định\b', r'\bQĐ\b',
    r'\bBáo cáo\b', r'\bBC\b',
    r'\bCông văn\b', r'\bCV\b',
    r'\bTGYK\b',
    r'\bHướng dẫn\b', r'\bHD\b',
    r'\bChỉ thị\b',
    r'\bKết luận\b',
    r'\bTriển khai\b',
    r'\bLịch\b', r'\bLỊCH\b',
    r'\bÝ kiến\b',
    r'\bQuy định\b',
    r'\bTờ trình\b',
    r'\bChương trình\b',
    r'\bThực hiện\b'
]
TRICH_YEU_MARKER_REGEX = re.compile('(' + '|'.join(TRICH_YEU_MARKERS) + ')', re.IGNORECASE)


def parse_unstructured_prefix(lines):
    """Splits prefix lines into so_den, raw_skh, don_vi_gui, trich_yeu when no tabs exist."""
    combined = " ".join(lines).strip()
    m_soden = re.match(r'^(\d+)(?:\s+\d{2}/\d{2}/\d{4})?\s+(.*)$', combined)
    so_den = ""
    rest = combined
    if m_soden:
        so_den = m_soden.group(1)
        rest = m_soden.group(2).strip()

    m_skh = re.match(r'^([ABCabc]\s+)?([^\s]+)\s+(.*)$', rest)
    raw_skh = ""
    if m_skh:
        prefix_c = m_skh.group(1) or ""
        sym = m_skh.group(2)
        raw_skh = (prefix_c + sym).strip()
        rest = m_skh.group(3).strip()

    m_marker = TRICH_YEU_MARKER_REGEX.search(rest)
    if m_marker:
        don_vi = rest[:m_marker.start()].strip()
        trich_yeu = rest[m_marker.start():].strip()
    else:
        parts = rest.split(' ')
        if len(parts) > 4:
            don_vi = " ".join(parts[:3])
            trich_yeu = " ".join(parts[3:])
        else:
            don_vi = rest
            trich_yeu = rest
    return so_den, raw_skh, don_vi, trich_yeu


def parse_row_cells(cell_texts, col_map=None):
    """
    Parses cell texts from a table row into a structured document dict.
    Supports:
    1. Header column mapping (col_map) for both incoming and outgoing document tables.
    2. Dynamic content-aware anchor detection with smart column identification.
    """
    if col_map and len(col_map) >= 3:
        def get_val(key):
            idx = col_map.get(key)
            if idx is not None and 0 <= idx < len(cell_texts):
                return cell_texts[idx].strip()
            return ""

        tt_str = get_val("tt")
        so_den_raw = get_val("so_den")
        raw_skh = get_val("so_ky_hieu")
        don_vi = get_val("don_vi_gui")
        trich_yeu = get_val("trich_yeu")
        phuong_an = get_val("phuong_an")
        ngay_nhan = get_val("ngay_nhan")
        trang_thai = get_val("trang_thai")

        so_den = so_den_raw.split('\n')[0].strip() if so_den_raw else ""
        # If so_den looks like a so_ky_hieu (contains /) and raw_skh is empty, reassign
        if '/' in so_den and not raw_skh:
            raw_skh = so_den
            so_den = ""
        do_mat, clean_skh = database.parse_do_mat(raw_skh)

        return {
            "tt": int(tt_str) if tt_str.isdigit() else 1,
            "so_den": so_den,
            "do_mat": do_mat,
            "so_ky_hieu_vb": clean_skh,
            "don_vi_gui": don_vi,
            "trich_yeu": trich_yeu,
            "phuong_an_de_xuat": phuong_an,
            "ngay_nhan_vb": ngay_nhan,
            "trang_thai_vb": trang_thai,
        }

    # Dynamic Anchor Fallback:
    # 1. Locate Date cell - search backwards from the end
    date_idx = -1
    date_val = ""
    date_regex = re.compile(r'\b(\d{2}/\d{2}/\d{4}(?:\s+\d{2}:\d{2})?)\b')

    for idx in range(len(cell_texts) - 1, -1, -1):
        txt = cell_texts[idx].strip()
        m = date_regex.search(txt)
        if m:
            date_idx = idx
            date_val = m.group(1).strip()
            break

    # If no date cell found by regex, fallback to non-empty indexing
    if date_idx == -1:
        non_empty = [(i, t.strip()) for i, t in enumerate(cell_texts) if t.strip()]
        if len(non_empty) >= 5:
            tt_val = non_empty[0][1] if non_empty[0][1].isdigit() else 1
            first_val = non_empty[1][1].split('\n')[0].strip()
            is_num = re.match(r'^\d+(\s*\(\d+\))?$', first_val) is not None
            if is_num and len(non_empty) >= 6:
                so_den = first_val
                do_mat, clean_skh = database.parse_do_mat(non_empty[2][1])
                don_vi = non_empty[3][1]
                trich_yeu = non_empty[4][1]
                phuong_an = non_empty[5][1] if len(non_empty) > 5 else ""
                ngay_nhan = non_empty[6][1] if len(non_empty) > 6 else ""
                trang_thai = non_empty[7][1] if len(non_empty) > 7 else ""
            else:
                so_den = ""
                do_mat, clean_skh = database.parse_do_mat(first_val)
                don_vi = non_empty[2][1] if len(non_empty) > 2 else ""
                trich_yeu = non_empty[3][1] if len(non_empty) > 3 else ""
                phuong_an = non_empty[4][1] if len(non_empty) > 4 else ""
                ngay_nhan = non_empty[5][1] if len(non_empty) > 5 else ""
                trang_thai = non_empty[6][1] if len(non_empty) > 6 else ""
            return {
                "tt": int(tt_val) if str(tt_val).isdigit() else 1,
                "so_den": so_den, "do_mat": do_mat, "so_ky_hieu_vb": clean_skh,
                "don_vi_gui": don_vi, "trich_yeu": trich_yeu, "phuong_an_de_xuat": phuong_an,
                "ngay_nhan_vb": ngay_nhan, "trang_thai_vb": trang_thai
            }
        return None

    # 2. Locate Status cell (after date_idx, or inside date cell)
    status_val = ""
    if date_idx + 1 < len(cell_texts) and cell_texts[date_idx + 1].strip():
        status_val = cell_texts[date_idx + 1].strip()
    else:
        # Check inside date cell
        txt = cell_texts[date_idx].strip()
        rem = date_regex.sub("", txt).strip()
        if rem:
            status_val = rem

    # 3. Locate Proposal cell (before date_idx)
    proposal_idx = date_idx - 1
    proposal_val = ""
    if proposal_idx >= 0:
        proposal_val = cell_texts[proposal_idx].strip()

    # 4. Prefix cells (before proposal_idx)
    prefix_items = []
    for idx in range(0, max(0, proposal_idx)):
        txt = cell_texts[idx].strip()
        if txt:  # Skip empty cells like checkbox/expand
            prefix_items.append(txt)

    # First item is TT if integer
    tt_val = 1
    if prefix_items and prefix_items[0].isdigit():
        tt_val = int(prefix_items.pop(0))

    so_den = ""
    raw_skh = ""
    don_vi = ""
    trich_yeu = ""

    # Smart detection: Is prefix_items[0] a so_den (pure number/integer) or so_ky_hieu (contains '/' or letters)?
    if prefix_items:
        first_item = prefix_items[0].split('\n')[0].strip()
        is_num = re.match(r'^\d+(\s*\(\d+\))?$', first_item) is not None

        if is_num and len(prefix_items) >= 2:
            # Traditional incoming document: [so_den, so_ky_hieu, don_vi, trich_yeu...]
            so_den = first_item
            raw_skh = prefix_items[1].strip()
            if len(prefix_items) >= 3:
                don_vi = prefix_items[2].strip()
            if len(prefix_items) >= 4:
                trich_yeu = " ".join(prefix_items[3:]).strip()
        else:
            # Outgoing document or without so_den: [so_ky_hieu, don_vi/noi_nhan, trich_yeu...]
            so_den = ""
            raw_skh = first_item
            if len(prefix_items) >= 2:
                don_vi = prefix_items[1].strip()
            if len(prefix_items) >= 3:
                trich_yeu = " ".join(prefix_items[2:]).strip()

    do_mat, clean_skh = database.parse_do_mat(raw_skh)

    return {
        "tt": tt_val,
        "so_den": so_den,
        "do_mat": do_mat,
        "so_ky_hieu_vb": clean_skh,
        "don_vi_gui": don_vi,
        "trich_yeu": trich_yeu,
        "phuong_an_de_xuat": proposal_val,
        "ngay_nhan_vb": date_val,
        "trang_thai_vb": status_val
    }


def parse_raw_text(text):
    """
    Robust text parser that converts copy-paste text or table innerText
    into structured document dictionaries.
    """
    if not text:
        return []

    # Match blocks starting with a number line (the TT counter)
    pattern = re.compile(r'(?:^|\n)\s*(\d+)\s*(?:\r?\n)', re.MULTILINE)
    splits = pattern.split(text)

    records = []
    i = 1
    while i < len(splits) - 1:
        try:
            tt = int(splits[i])
        except ValueError:
            i += 2
            continue

        chunk = splits[i + 1].strip()
        i += 2

        lines = [line.strip() for line in chunk.split('\n') if line.strip()]
        if not lines:
            continue

        # Look for date and status in the last line(s)
        # Format: DD/MM/YYYY HH:MM  Status (e.g. 30/10/2026 16:28  Hoàn thành)
        ngay_nhan = ""
        trang_thai = ""
        middle_lines = lines

        for idx in range(len(lines) - 1, -1, -1):
            line = lines[idx]
            m = re.search(r'(\d{2}/\d{2}/\d{4}(?:\s+\d{2}:\d{2})?)\s*(.*)$', line)
            if m:
                ngay_nhan = m.group(1).strip()
                trang_thai = m.group(2).strip()
                middle_lines = lines[:idx]
                break

        if not middle_lines:
            continue

        # Proposal lines or multiline continuation of trich_yeu
        proposal_lines = []
        prefix_lines = []
        in_proposal = False
        for line in middle_lines:
            if any(line.startswith(prefix) for prefix in [
                "Chỉ đạo:", "Xử lý:", "Nhận để biết:", "Phối hợp:", "Đồng chí", "Tham mưu:", "Ý kiến:"
            ]):
                in_proposal = True
                proposal_lines.append(line)
            elif in_proposal:
                proposal_lines.append(line)
            else:
                prefix_lines.append(line)

        phuong_an = "\n".join(proposal_lines).strip()

        # Parse prefix lines for: Số đến, Số ký hiệu VB, Đơn vị gửi, Trích yếu
        first_line = prefix_lines[0] if prefix_lines else ""
        first_parts = [p.strip() for p in first_line.split('\t') if p.strip()]

        if len(first_parts) >= 4:
            is_num = re.match(r'^\d+(\s*\(\d+\))?$', first_parts[0]) is not None
            if is_num:
                so_den = first_parts[0]
                raw_so_ky_hieu = first_parts[1]
                don_vi_gui = first_parts[2]
                trich_yeu = first_parts[3]
                if len(prefix_lines) > 1:
                    trich_yeu = (trich_yeu + " " + " ".join(prefix_lines[1:])).strip()
            else:
                so_den = ""
                raw_so_ky_hieu = first_parts[0]
                don_vi_gui = first_parts[1]
                trich_yeu = " ".join(first_parts[2:])
                if len(prefix_lines) > 1:
                    trich_yeu = (trich_yeu + " " + " ".join(prefix_lines[1:])).strip()
        elif len(first_parts) == 3:
            is_num = re.match(r'^\d+(\s*\(\d+\))?$', first_parts[0]) is not None
            if is_num:
                so_den = first_parts[0]
                raw_so_ky_hieu = first_parts[1]
                don_vi_gui = first_parts[2]
                trich_yeu = " ".join(prefix_lines[1:]).strip() if len(prefix_lines) > 1 else ""
            else:
                so_den = ""
                raw_so_ky_hieu = first_parts[0]
                don_vi_gui = first_parts[1]
                trich_yeu = first_parts[2]
                if len(prefix_lines) > 1:
                    trich_yeu = (trich_yeu + " " + " ".join(prefix_lines[1:])).strip()
        else:
            so_den, raw_so_ky_hieu, don_vi_gui, trich_yeu = parse_unstructured_prefix(prefix_lines)

        do_mat, clean_so_ky_hieu = database.parse_do_mat(raw_so_ky_hieu)

        records.append({
            "tt": tt,
            "so_den": so_den,
            "do_mat": do_mat,
            "so_ky_hieu_vb": clean_so_ky_hieu,
            "don_vi_gui": don_vi_gui,
            "trich_yeu": trich_yeu,
            "phuong_an_de_xuat": phuong_an,
            "ngay_nhan_vb": ngay_nhan,
            "trang_thai_vb": trang_thai,
            "raw_content": chunk
        })

    # Strategy 2 Fallback: Line-by-line TSV parsing (for clipboard tables from Excel or web rows)
    if not records:
        for line in text.splitlines():
            line_str = line.strip()
            if not line_str:
                continue
            parts = [p.strip() for p in line_str.split('\t')]
            if len(parts) >= 5:
                if parts[0].lower() in ["tt", "stt"] or "số đến" in parts[1].lower() or "số đến" in parts[0].lower():
                    continue

                col_offset = 0
                if parts[0].isdigit() and len(parts) >= 6:
                    tt_val = int(parts[0])
                    col_offset = 1
                else:
                    tt_val = len(records) + 1

                first_field = parts[col_offset] if len(parts) > col_offset else ""
                is_num = re.match(r'^\d+(\s*\(\d+\))?$', first_field) is not None
                if is_num:
                    so_den = first_field
                    raw_so_ky_hieu = parts[col_offset + 1] if len(parts) > col_offset + 1 else ""
                    don_vi_gui = parts[col_offset + 2] if len(parts) > col_offset + 2 else ""
                    trich_yeu = parts[col_offset + 3] if len(parts) > col_offset + 3 else ""
                    phuong_an = parts[col_offset + 4] if len(parts) > col_offset + 4 else ""
                    ngay_nhan = parts[col_offset + 5] if len(parts) > col_offset + 5 else ""
                    trang_thai = parts[col_offset + 6] if len(parts) > col_offset + 6 else ""
                else:
                    so_den = ""
                    raw_so_ky_hieu = first_field
                    don_vi_gui = parts[col_offset + 1] if len(parts) > col_offset + 1 else ""
                    trich_yeu = parts[col_offset + 2] if len(parts) > col_offset + 2 else ""
                    phuong_an = parts[col_offset + 3] if len(parts) > col_offset + 3 else ""
                    ngay_nhan = parts[col_offset + 4] if len(parts) > col_offset + 4 else ""
                    trang_thai = parts[col_offset + 5] if len(parts) > col_offset + 5 else ""
                trich_yeu = parts[col_offset + 3] if len(parts) > col_offset + 3 else ""
                phuong_an = parts[col_offset + 4] if len(parts) > col_offset + 4 else ""
                ngay_nhan = parts[col_offset + 5] if len(parts) > col_offset + 5 else ""
                trang_thai = parts[col_offset + 6] if len(parts) > col_offset + 6 else ""

                do_mat, clean_so_ky_hieu = database.parse_do_mat(raw_so_ky_hieu)
                if so_den or clean_so_ky_hieu or trich_yeu:
                    records.append({
                        "tt": tt_val,
                        "so_den": so_den,
                        "do_mat": do_mat,
                        "so_ky_hieu_vb": clean_so_ky_hieu,
                        "don_vi_gui": don_vi_gui,
                        "trich_yeu": trich_yeu,
                        "phuong_an_de_xuat": phuong_an,
                        "ngay_nhan_vb": ngay_nhan,
                        "trang_thai_vb": trang_thai,
                        "raw_content": line_str
                    })

    return records


ACCOUNT_WORKFLOWS = {
    "vanthu": [
        {
            "name": "Tiếp nhận văn bản đến -> Tra cứu thông tin",
            "steps": [
                {
                    "desc": "Menu Tiếp nhận văn bản đến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[3]/div[2]/ul/li[1]/span/div/div/span"
                },
                {
                    "desc": "Tab Tra cứu thông tin",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-tiep-nhan/div/nz-tabset/nz-tabs-nav/div/div/div[3]/button"
                }
            ]
        },
        {
            "name": "Ban hành văn bản đi -> Đã ban hành",
            "steps": [
                {
                    "desc": "Menu Ban hành văn bản đi",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[3]/div[2]/ul/li[2]/span/div/div/span"
                },
                {
                    "desc": "Tab Đã ban hành",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-ban-hanh/nz-spin/div/div/nz-tabset/nz-tabs-nav/div/div/div[4]/button/div"
                }
            ]
        }
    ],
    "vanthu.pv01": [
        {
            "name": "Tiếp nhận văn bản đến -> Tra cứu thông tin",
            "steps": [
                {
                    "desc": "Menu Tiếp nhận văn bản đến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[2]/div[2]/ul/li[1]/span/div/div/span"
                },
                {
                    "desc": "Tab Tra cứu thông tin",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-tiep-nhan/div/nz-tabset/nz-tabs-nav/div/div/div[3]/button"
                }
            ]
        },
        {
            "name": "Ban hành văn bản đi -> Đã ban hành",
            "steps": [
                {
                    "desc": "Menu Ban hành văn bản đi",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[2]/div[2]/ul/li[2]/span/div/div/span"
                },
                {
                    "desc": "Tab Đã ban hành",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-ban-hanh/nz-spin/div/div/nz-tabset/nz-tabs-nav/div/div/div[3]/button"
                }
            ]
        }
    ],
    "vanthu.doi3.pv01": [
        {
            "name": "Tiếp nhận văn bản đến -> Tra cứu thông tin",
            "steps": [
                {
                    "desc": "Menu Tiếp nhận văn bản đến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[2]/div[2]/ul/li[1]/span/div/div/span"
                },
                {
                    "desc": "Tab Tra cứu thông tin",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-tiep-nhan/div/nz-tabset/nz-tabs-nav/div/div/div[3]/button"
                }
            ]
        },
        {
            "name": "Ban hành văn bản đi -> Đã ban hành",
            "steps": [
                {
                    "desc": "Menu Ban hành văn bản đi",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[2]/div[2]/ul/li[2]/span/div/div/span"
                },
                {
                    "desc": "Tab Đã ban hành",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-ban-hanh/nz-spin/div/div/nz-tabset/nz-tabs-nav/div/div/div[3]/button"
                }
            ]
        }
    ],
    "tranhoangdo.catp": [
        {
            "name": "Xử lý văn bản đến -> Tra cứu thông tin",
            "steps": [
                {
                    "desc": "Menu Xử lý văn bản đến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[3]/div[2]/ul/li[1]/span/div/div/span"
                },
                {
                    "desc": "Tab Tra cứu thông tin",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[6]/button/div"
                }
            ]
        },
        {
            "name": "Xử lý văn bản đi -> Đã ban hành",
            "steps": [
                {
                    "desc": "Menu Xử lý văn bản đi",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[3]/div[2]/ul/li[3]/span/div/div/span"
                },
                {
                    "desc": "Tab Đã ban hành",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[6]/button/div"
                }
            ]
        }
    ],
    "nguyenhoangxinh.pv01": [
        {
            "name": "Xử lý văn bản đến -> Tra cứu thông tin",
            "steps": [
                {
                    "desc": "Menu Xử lý văn bản đến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[4]/div[2]/ul/li[2]/span/div/div/span"
                },
                {
                    "desc": "Tab Tra cứu thông tin",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[6]/button/div"
                }
            ]
        },
        {
            "name": "Xử lý văn bản đi -> Đã ban hành",
            "steps": [
                {
                    "desc": "Menu Xử lý văn bản đi",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-sider/div/ul/li[4]/div[2]/ul/li[4]/span/div/div/span"
                },
                {
                    "desc": "Tab Đã ban hành",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[7]/button/div"
                }
            ]
        },
        {
            "name": "Ý kiến -> Cho ý kiến -> Đã cho ý kiến",
            "steps": [
                {
                    "desc": "Tab Ý kiến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[2]/button"
                },
                {
                    "desc": "Sub-tab Cho ý kiến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/div/div/div/div/nz-tabset/nz-tabs-nav/div/div/div[2]/button/div"
                },
                {
                    "desc": "Nút Đã cho ý kiến",
                    "xpath": "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/div/div/div/div/nz-tabset/div/div/div[2]/div[1]/div/button[2]/span"
                }
            ]
        }
    ]
}


def get_account_workflow(username):
    """Retrieves custom workflow steps for an account, ignoring extra spaces and case."""
    if not username:
        return None
    normalized = username.strip().lower().replace(" ", "")
    for k, v in ACCOUNT_WORKFLOWS.items():
        if k.replace(" ", "").lower() == normalized:
            return v
    return None


class VBDHScraper:
    def __init__(self, settings=None, log_callback=None, abort_event=None, headless=None, stop_on_duplicates=None, max_pages=None, **kwargs):
        self.settings = dict(settings or database.get_all_settings())
        if headless is not None:
            self.settings["headless"] = "true" if headless else "false"
        if stop_on_duplicates is not None:
            self.settings["stop_on_duplicates"] = "true" if stop_on_duplicates else "false"
        if max_pages is not None:
            self.settings["max_pages"] = str(max_pages)
        for k, v in kwargs.items():
            self.settings[k] = v
        self.log_callback = log_callback
        self.abort_event = abort_event
        self.driver = None

    def start_browser(self):
        """Alias for init_driver to ensure backwards compatibility."""
        return self.init_driver()

    def quit(self):
        """Alias for close to ensure backwards compatibility."""
        self.close()

    def stop(self):
        """Alias for terminate to ensure backwards compatibility."""
        self.terminate()

    def log(self, message, level="INFO"):
        """Emit log to console and to callback for GUI display."""
        clean_msg = re.sub(r'^(\[\d{2}:\d{2}:\d{2}\]\s*)+(\[(INFO|WARNING|ERROR|SUCCESS)\]\s*)+', '', str(message)).strip()
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [{level}] {clean_msg}"
        if level == "ERROR":
            logger.error(clean_msg)
        elif level == "WARNING":
            logger.warning(clean_msg)
        else:
            logger.info(clean_msg)

        if self.log_callback:
            try:
                self.log_callback(formatted, level)
            except TypeError:
                try:
                    self.log_callback(formatted)
                except Exception:
                    pass
            except Exception:
                pass

    def _format_err(self, exc):
        """Format an exception to a clean, readable one-liner without C++ driver stacktraces."""
        if not exc:
            return "Hết thời gian chờ (Timeout)"
        s = str(exc).strip()
        if not s:
            return exc.__class__.__name__
        if "Stacktrace:" in s:
            s = s.split("Stacktrace:")[0].strip()
        lines = [line.strip() for line in s.splitlines() if line.strip()]
        if lines:
            first = lines[0]
            first = re.sub(r'^(Message:\s*)', '', first).strip()
            return first[:160] if first else exc.__class__.__name__
        return exc.__class__.__name__

    def check_abort(self):
        """Check if user requested to stop."""
        if self.abort_event and self.abort_event.is_set():
            self.log("Nhận được lệnh dừng từ người dùng. Đang thoát...", "WARNING")
            self.close()
            return True
        return False

    def init_driver(self):
        """Initialize Edge WebDriver with robust offline options."""
        if self.driver:
            return self.driver

        os.environ["SE_OFFLINE"] = "true"

        self.log("Khởi tạo trình duyệt Microsoft Edge...")

        # Detect installed Edge browser version
        installed_ver = get_installed_edge_version()
        if installed_ver:
            self.log(f"Phát hiện Microsoft Edge trên máy: Phiên bản {installed_ver}")
        else:
            self.log("Đang dò tìm phiên bản Microsoft Edge...")

        # Resolve matching driver
        local_driver_path = resolve_best_driver(installed_ver)
        if local_driver_path:
            self.log(f"Sử dụng EdgeDriver nội bộ: {local_driver_path}")
        else:
            self.log("Cảnh báo: Không tìm thấy tệp msedgedriver.exe nội bộ!", "WARNING")

        # Isolated user profile in TEMP to avoid conflicts with any running Edge instance
        profile_dir = os.path.join(tempfile.gettempdir(), f"edge_vbdh_session_{os.getpid()}")
        os.makedirs(profile_dir, exist_ok=True)
        self._profile_dir = profile_dir
        # Dọn dẹp tệp khóa cũ để tránh xung đột DevToolsActivePort hoặc crash tiến trình
        for stale_lock in ["lockfile", "DevToolsActivePort"]:
            lock_p = os.path.join(profile_dir, stale_lock)
            if os.path.exists(lock_p):
                try:
                    os.remove(lock_p)
                except Exception:
                    pass

        options = Options()
        is_headless = str(self.settings.get("headless", "false")).lower() in ["true", "1", "yes"]
        if is_headless:
            options.add_argument("--headless=new")
            self.log("Chế độ chạy: Ẩn trình duyệt (Headless)")
        else:
            self.log("Chế độ chạy: Hiện trình duyệt (Visible)")

        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--remote-debugging-port=0")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-search-engine-choice-screen")
        options.add_argument("--disable-background-networking")
        options.add_argument("--disable-features=msEdgeSidebarV2,msHub")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--allow-insecure-localhost")
        options.add_argument("--allow-running-insecure-content")
        options.add_argument("--disable-web-security")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-default-apps")
        options.add_argument("--mute-audio")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--lang=vi-VN,vi,en-US,en")
        options.add_argument("--log-level=3")

        # Thiết lập User-Agent chân thực tương ứng với phiên bản Edge thật
        edge_ver = installed_ver or "156.0.4314.58"
        major = edge_ver.split(".")[0] if edge_ver else "156"
        options.add_argument(
            f"--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{major}.0.0.0 Safari/537.36 Edg/{edge_ver}"
        )

        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_experimental_option("prefs", {
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False,
            "intl.accept_languages": "vi-VN,vi,en-US,en",
            "download.prompt_for_download": False
        })

        # Explicit binary location check
        edge_binaries = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe")
        ]
        for loc in edge_binaries:
            if os.path.exists(loc):
                options.binary_location = loc
                break

        service = None
        if local_driver_path and os.path.exists(local_driver_path):
            service = Service(executable_path=local_driver_path)

        try:
            self.log("Đang kết nối với trình duyệt Edge...")
            if service:
                try:
                    self.driver = selenium.webdriver.edge.webdriver.WebDriver(service=service, options=options)
                except SessionNotCreatedException as snc:
                    self.log(
                        f"Driver tại '{local_driver_path}' không tương thích ({str(snc)[:120]}...). "
                        f"Đang tự động chuyển sang chế độ Selenium Manager / Bộ đệm tự động...",
                        "WARNING"
                    )
                    self.driver = selenium.webdriver.edge.webdriver.WebDriver(options=options)
            else:
                self.driver = selenium.webdriver.edge.webdriver.WebDriver(options=options)

            # Áp dụng cơ chế tàng hình (Stealth Anti-Detection) qua CDP
            self._apply_stealth_anti_detection(installed_ver)

            self.driver.set_page_load_timeout(35)
            self.log("Khởi tạo trình duyệt thành công (Bật chế độ Stealth chống phát hiện)!", "SUCCESS")
            return self.driver
        except SessionNotCreatedException as e:
            err_msg = str(e)
            self.log(
                f"LỖI KHÔNG TƯƠNG THÍCH PHIÊN BẢN: {err_msg[:200]}...\n"
                f"Edge trên máy: {installed_ver or 'Không rõ'}. Hãy đảm bảo msedgedriver.exe khớp phiên bản!",
                "ERROR"
            )
            raise
        except Exception as e:
            err_msg = str(e)
            self.log(f"Lỗi khởi tạo trình duyệt Edge: {err_msg[:250]}", "ERROR")
            raise

    def _apply_stealth_anti_detection(self, installed_ver=None):
        """
        Áp dụng các kỹ thuật chống phát hiện bot tự động (Stealth Anti-Detection):
        - Xóa triệt để cờ navigator.webdriver (trả về undefined)
        - Giả lập ngôn ngữ Việt - Anh
        - Giả lập danh sách plugin trình duyệt chuẩn
        - Giả lập đối tượng window.chrome & window.edge
        - Thêm tiêu đề HTTP Client Hints tự nhiên
        """
        if not self.driver:
            return

        edge_ver = installed_ver or "156.0.4314.58"
        major = edge_ver.split(".")[0] if edge_ver else "156"

        stealth_js = f"""
        // 1. Ẩn hoàn toàn cờ navigator.webdriver
        Object.defineProperty(navigator, 'webdriver', {{
            get: () => undefined
        }});

        // 2. Thiết lập ngôn ngữ người dùng tự nhiên (Tiếng Việt ưu tiên)
        Object.defineProperty(navigator, 'languages', {{
            get: () => ['vi-VN', 'vi', 'en-US', 'en']
        }});

        // 3. Giả lập các plugin chuẩn của Microsoft Edge Desktop (tránh bị phát hiện trong chế độ headless)
        Object.defineProperty(navigator, 'plugins', {{
            get: () => {{
                var dummy = [
                    {{ name: 'PDF Viewer', filename: 'internal-pdf-viewer', description: 'Portable Document Format' }},
                    {{ name: 'Chrome PDF Viewer', filename: 'internal-pdf-viewer', description: 'Portable Document Format' }},
                    {{ name: 'Chromium PDF Viewer', filename: 'internal-pdf-viewer', description: 'Portable Document Format' }},
                    {{ name: 'Microsoft Edge PDF Viewer', filename: 'internal-pdf-viewer', description: 'Portable Document Format' }}
                ];
                dummy.item = function(i) {{ return this[i] || null; }};
                dummy.namedItem = function(n) {{
                    for (var i = 0; i < this.length; i++) {{
                        if (this[i].name === n) return this[i];
                    }}
                    return null;
                }};
                dummy.refresh = function() {{}};
                return dummy;
            }}
        }});

        // 4. Giả lập runtime window.chrome & window.edge
        if (!window.chrome) {{
            window.chrome = {{
                runtime: {{}},
                loadTimes: function() {{}},
                csi: function() {{}},
                app: {{}}
            }};
        }}

        // 5. Chuẩn hóa permissions query
        if (window.navigator.permissions) {{
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters && parameters.name === 'notifications' ?
                    Promise.resolve({{ state: Notification.permission }}) :
                    originalQuery(parameters)
            );
        }}
        """

        try:
            self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": stealth_js})
        except Exception as e:
            self.log(f"Cảnh báo CDP Stealth script: {e}", "DEBUG")

        try:
            self.driver.execute_cdp_cmd(
                "Network.setExtraHTTPHeaders",
                {
                    "headers": {
                        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
                        "Sec-CH-UA": f'"Microsoft Edge";v="{major}", "Chromium";v="{major}", "Not?A_Brand";v="24"',
                        "Sec-CH-UA-Mobile": "?0",
                        "Sec-CH-UA-Platform": '"Windows"'
                    }
                }
            )
        except Exception:
            pass

    def human_delay(self, min_sec=0.8, max_sec=2.0):
        """
        Tạo khoảng dừng tự nhiên kèm độ lệch ngẫu nhiên (jitter) như người dùng thật.
        Ngăn chặn các lượt gửi request dồn dập (burst), hạn chế tối đa việc bị máy chủ
        phát hiện hành vi tự động hoặc kích hoạt cơ chế giới hạn tần suất (rate-limit).
        """
        if self.check_abort():
            return
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)

    def type_like_human(self, element, text, min_delay=0.015, max_delay=0.045):
        """
        Mô phỏng thao tác gõ bàn phím tự nhiên từng ký tự của con người:
        - Xóa sạch dữ liệu cũ trong ô nhập liệu.
        - Gõ từng ký tự với độ trễ ngẫu nhiên siêu nhỏ (15-45ms).
        - Kích hoạt sự kiện input & change để Angular SPA cập nhật data binding.
        """
        if not element or not text:
            return
        try:
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
            time.sleep(0.2)
            element.click()
            element.send_keys(Keys.CONTROL + "a")
            element.send_keys(Keys.BACKSPACE)
            self.driver.execute_script("arguments[0].value = '';", element)
            for char in str(text):
                if self.check_abort():
                    break
                element.send_keys(char)
                time.sleep(random.uniform(min_delay, max_delay))
            # Kích hoạt sự kiện change/input cho Angular NgModel
            self.driver.execute_script(
                "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
                "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
                element
            )
        except Exception:
            try:
                element.send_keys(text)
            except Exception:
                pass

    def simulate_human_scroll(self):
        """
        Mô phỏng thao tác cuộn chuột mượt mà xuống phía dưới bảng dữ liệu
        như người dùng thật đang xem danh sách trước khi nhấn nút qua trang.
        """
        if not self.driver:
            return
        try:
            scroll_y = random.randint(250, 500)
            self.driver.execute_script(f"window.scrollBy({{top: {scroll_y}, behavior: 'smooth'}});")
            time.sleep(random.uniform(0.3, 0.6))
        except Exception:
            pass

    def terminate(self):
        """Forcefully terminate session and close driver immediately."""
        if self.abort_event:
            self.abort_event.set()
        self.close()

    def close(self):
        """Close browser driver."""
        if self.driver:
            try:
                self.log("Đóng trình duyệt...")
                self.driver.quit()
            except Exception:
                pass
            finally:
                self.driver = None

    def logout(self, username=""):
        """
        Explicitly log out of the current portal session:
        1. Close any open dropdown / mailbox popups first.
        2. Specifically locate and click the User Profile avatar / menu (strictly excluding mailbox/notification icons).
        3. Click the Logout / Đăng xuất menu item in the opened dropdown.
        4. Confirm logout if modal dialog appears.
        5. Clear all browser cookies, localStorage, sessionStorage, and IndexedDB.
        6. Navigate back to url_login so the login screen is ready for the next account.
        """
        user_msg = f" tài khoản [{username}]" if username else ""
        self.log(f"Đang tiến hành ĐĂNG XUẤT{user_msg}...", "INFO")
        if not self.driver:
            return

        # 1. Close any existing open popups / mailbox dropdowns by pressing Escape
        try:
            body = self.driver.find_element(By.TAG_NAME, "body")
            body.send_keys(Keys.ESCAPE)
            time.sleep(0.5)
        except Exception:
            pass

        # 2. Check if a Logout / Đăng xuất button is ALREADY visible and clickable
        clicked_logout = False
        try:
            visible_logout = self.driver.find_elements(
                By.XPATH,
                "//button[contains(normalize-space(.), 'Đăng xuất') or contains(., 'Logout')] | "
                "//a[contains(normalize-space(.), 'Đăng xuất') or contains(., 'Logout')] | "
                "//li[contains(normalize-space(.), 'Đăng xuất') or contains(., 'Logout')] | "
                "//span[contains(normalize-space(.), 'Đăng xuất') or contains(., 'Logout')]"
            )
            for btn in visible_logout:
                if btn.is_displayed():
                    self.driver.execute_script("arguments[0].click();", btn)
                    clicked_logout = True
                    self.log("Đã nhấn nút Đăng xuất trực tiếp.", "INFO")
                    time.sleep(1)
                    break
        except Exception:
            pass

        # 3. If not already clicked, locate the USER PROFILE / AVATAR in nz-header (EXCLUDING MAILBOX & NOTIFICATIONS)
        if not clicked_logout:
            try:
                # Explicit selectors targeting ONLY the user profile avatar or username, NEVER mail or bell
                user_avatar_selectors = [
                    # Avatar icon inside header
                    "//nz-header//span[contains(@class, 'ant-avatar')]",
                    "//header//span[contains(@class, 'ant-avatar')]",
                    # User icon inside dropdown trigger
                    "//nz-header//*[contains(@class, 'anticon-user')]/ancestor::*[contains(@class, 'ant-dropdown-trigger') or self::div or self::span][1]",
                    # Username text in header
                    "//nz-header//*[contains(@class, 'user-name') or contains(@class, 'username') or contains(@class, 'user-info') or contains(@class, 'user-profile')]",
                    # Dropdown trigger that contains avatar or user icon, NOT mail and NOT bell
                    "//nz-header//*[contains(@class, 'ant-dropdown-trigger') and not(contains(@class, 'mail')) and not(contains(@class, 'bell')) and not(contains(@class, 'message')) and not(contains(@title, 'hộp thư')) and not(contains(@title, 'Hộp thư')) and not(contains(@title, 'tin nhắn')) and not(contains(@title, 'Thông báo'))][last()]"
                ]

                user_menu_el = None
                for sel in user_avatar_selectors:
                    try:
                        candidates = self.driver.find_elements(By.XPATH, sel)
                        for c in candidates:
                            # Double check that this element does NOT mention mailbox, mail, or notifications
                            c_title = (c.get_attribute("title") or "").lower()
                            c_class = (c.get_attribute("class") or "").lower()
                            c_text = (c.text or "").lower()
                            if any(w in c_title or w in c_class or w in c_text for w in ["mail", "hộp thư", "tin nhắn", "bell", "notify", "thông báo"]):
                                continue
                            if c.is_displayed():
                                user_menu_el = c
                                break
                        if user_menu_el:
                            break
                    except Exception:
                        pass

                if user_menu_el:
                    # Click on the user profile to open the dropdown menu
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", user_menu_el)
                    time.sleep(0.3)
                    try:
                        user_menu_el.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", user_menu_el)
                    time.sleep(1)

                    # Now find and click the "Đăng xuất" / "Logout" menu item in the opened dropdown overlay
                    logout_selectors = [
                        "//div[contains(@class, 'ant-dropdown')]//*[contains(normalize-space(.), 'Đăng xuất') or contains(., 'Logout')]",
                        "//ul[contains(@class, 'ant-dropdown-menu')]//li[contains(., 'Đăng xuất') or contains(., 'Logout')]",
                        "//li[contains(@class, 'ant-dropdown-menu-item') and (contains(., 'Đăng xuất') or contains(., 'Logout'))]",
                        "//*[contains(@class, 'ant-dropdown')]//a[contains(., 'Đăng xuất') or contains(., 'Logout')]",
                        "//*[contains(@class, 'ant-dropdown')]//span[contains(., 'Đăng xuất') or contains(., 'Logout')]"
                    ]
                    for l_sel in logout_selectors:
                        try:
                            l_items = self.driver.find_elements(By.XPATH, l_sel)
                            for item in l_items:
                                if item.is_displayed():
                                    try:
                                        item.click()
                                    except Exception:
                                        self.driver.execute_script("arguments[0].click();", item)
                                    clicked_logout = True
                                    self.log("Đã chọn mục Đăng xuất từ menu người dùng.", "INFO")
                                    time.sleep(1)
                                    break
                            if clicked_logout:
                                break
                        except Exception:
                            pass
            except Exception as e:
                self.log(f"Lỗi khi tìm menu đăng xuất: {e}", "WARNING")

        # 4. Handle Modal Confirmation if any ("Bạn có chắc chắn muốn đăng xuất?")
        try:
            confirm_btns = self.driver.find_elements(
                By.XPATH,
                "//div[contains(@class, 'ant-modal-confirm')]//button[contains(@class, 'ant-btn-primary') or contains(., 'Đồng ý') or contains(., 'Xác nhận') or contains(., 'OK') or contains(., 'Có')] | "
                "//nz-modal-container//button[contains(@class, 'ant-btn-primary') or contains(., 'Đồng ý') or contains(., 'Xác nhận') or contains(., 'OK') or contains(., 'Có')]"
            )
            for cb in confirm_btns:
                if cb.is_displayed():
                    try:
                        cb.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", cb)
                    self.log("Đã xác nhận đăng xuất trên hộp thoại xác nhận.", "INFO")
                    time.sleep(1)
                    break
        except Exception:
            pass

        # 5. Clear all cookies, localStorage, sessionStorage, and delete session cookie
        try:
            self.driver.delete_all_cookies()
            self.driver.execute_script("""
                try {
                    window.localStorage.clear();
                    window.sessionStorage.clear();
                    document.cookie.split(";").forEach(function(c) {
                        document.cookie = c.replace(/^ +/, "").replace(/=.*/, "=;expires=" + new Date().toUTCString() + ";path=/");
                    });
                } catch(e) {}
            """)
        except Exception:
            pass

        # 6. Navigate back to login URL to confirm login form is ready for next account
        url_login = self.settings.get("url_login", "https://vbdh.cantho.bca")
        try:
            self.driver.get(url_login)
            time.sleep(2)
            self.log(f"Đã đăng xuất{user_msg} thành công, sẵn sàng cho tài khoản tiếp theo.", "SUCCESS")
        except Exception:
            self.log(f"Hoàn tất phiên đăng xuất{user_msg}.", "INFO")

    def _check_login_error_message(self):
        """Kiểm tra xem hệ thống có hiển thị thông báo lỗi đăng nhập (thông báo đỏ/popup) hay không."""
        try:
            selectors = [
                "//nz-alert[contains(@class, 'ant-alert-error')]",
                "//div[contains(@class, 'ant-message-error')]",
                "//div[contains(@class, 'ant-notification-notice-error')]",
                "//div[contains(@class, 'ant-form-item-explain-error')]",
                "//div[contains(@class, 'error-message') or contains(@class, 'text-danger')]",
                "//div[contains(@class, 'ant-alert-message')]"
            ]
            for sel in selectors:
                elements = self.driver.find_elements(By.XPATH, sel)
                for el in elements:
                    if el.is_displayed() and el.text.strip():
                        return el.text.strip()
        except Exception:
            pass
        return None

    def _bypass_security_warning_if_needed(self):
        """Nếu trình duyệt hiển thị màn hình cảnh báo bảo mật SSL nội bộ, tự động click Tiếp tục truy cập."""
        try:
            advanced_btns = self.driver.find_elements(By.ID, "details-button")
            for ab in advanced_btns:
                if ab.is_displayed():
                    self.log("Phát hiện màn hình cảnh báo chứng chỉ SSL nội bộ. Đang tự động mở tiếp...", "INFO")
                    ab.click()
                    time.sleep(1)
                    proceed_links = self.driver.find_elements(By.ID, "proceed-link")
                    for pl in proceed_links:
                        if pl.is_displayed():
                            pl.click()
                            time.sleep(2)
                            return True

            more_btns = self.driver.find_elements(By.XPATH, "//button[contains(., 'Nâng cao') or contains(., 'Advanced')]")
            for mb in more_btns:
                if mb.is_displayed():
                    mb.click()
                    time.sleep(1)
                    proceed_links = self.driver.find_elements(By.XPATH, "//a[contains(., 'Tiếp tục truy cập') or contains(., 'Proceed')]")
                    for pl in proceed_links:
                        if pl.is_displayed():
                            pl.click()
                            time.sleep(2)
                            return True
        except Exception:
            pass
        return False

    def wait_for_login_page_ready(self, timeout=40):
        """
        Chờ trang web hiển thị đúng giao diện đăng nhập như hình ảnh:
        - Khung thẻ đăng nhập 'HỆ THỐNG QLVB & DHTN'
        - Ô nhập 'Tên tài khoản hoặc email'
        - Ô nhập 'Mật khẩu'
        - Nút 'ĐĂNG NHẬP'
        Chỉ khi các thành phần này hiển thị đầy đủ trên màn hình mới trả về True kèm các phần tử.
        """
        start_time = time.time()
        xpath_user_cfg = self.settings.get("xpath_username", "").strip()
        xpath_pass_cfg = self.settings.get("xpath_password", "").strip()

        user_selectors = [
            "//input[@placeholder='Tên tài khoản hoặc email']",
            "//input[contains(@placeholder, 'tài khoản') or contains(@placeholder, 'email')]",
            "//app-login//nz-input-group[1]//input",
            "//app-login//input[not(@type='password') and not(@type='hidden') and not(@type='submit')]"
        ]
        if xpath_user_cfg and xpath_user_cfg not in user_selectors:
            user_selectors.append(xpath_user_cfg)

        pass_selectors = [
            "//input[@placeholder='Mật khẩu']",
            "//input[@type='password']",
            "//app-login//nz-input-group[2]//input",
            "//app-login//input[@type='password']"
        ]
        if xpath_pass_cfg and xpath_pass_cfg not in pass_selectors:
            pass_selectors.append(xpath_pass_cfg)

        btn_selectors = [
            "//button[contains(normalize-space(.), 'ĐĂNG NHẬP') or contains(., 'Đăng nhập') or contains(., 'Đăng Nhập')]",
            "//app-login//button",
            "//button[@type='submit']"
        ]

        while time.time() - start_time < timeout:
            if self.check_abort():
                return False, None, None, None

            # 1. Bỏ qua cảnh báo SSL nếu có
            self._bypass_security_warning_if_needed()

            # 2. Kiểm tra nếu phiên trước đã đăng nhập và đang ở màn hình làm việc
            if self.is_logged_in():
                return True, "ALREADY_LOGGED_IN", None, None

            # 3. Tìm ô Tên tài khoản
            user_el = None
            for sel in user_selectors:
                try:
                    candidates = self.driver.find_elements(By.XPATH, sel)
                    for c in candidates:
                        if c.is_displayed() and c.is_enabled():
                            user_el = c
                            break
                    if user_el:
                        break
                except Exception:
                    pass

            # 4. Tìm ô Mật khẩu
            pass_el = None
            for sel in pass_selectors:
                try:
                    candidates = self.driver.find_elements(By.XPATH, sel)
                    for c in candidates:
                        if c.is_displayed() and c.is_enabled():
                            pass_el = c
                            break
                    if pass_el:
                        break
                except Exception:
                    pass

            # 5. Tìm nút Đăng nhập
            btn_el = None
            for sel in btn_selectors:
                try:
                    candidates = self.driver.find_elements(By.XPATH, sel)
                    for c in candidates:
                        if c.is_displayed():
                            btn_el = c
                            break
                    if btn_el:
                        break
                except Exception:
                    pass

            # Nếu cả 2 ô nhập liệu hiển thị đầy đủ trên màn hình -> Giao diện đã sẵn sàng như trong ảnh
            if user_el and pass_el:
                return True, user_el, pass_el, btn_el

            # 6. Kiểm tra nếu trình duyệt báo lỗi mạng (chưa cắm mạng nội bộ BCA)
            try:
                body_txt = self.driver.find_element(By.TAG_NAME, "body").text.lower()
                if any(err in body_txt for err in ["dns_probe_finished", "err_name_not_resolved", "không thể truy cập trang web", "this site can’t be reached"]):
                    self.log("⚠️ CẢNH BÁO MẠNG: Máy chủ https://vbdh.cantho.bca không phản hồi (ERR_NAME_NOT_RESOLVED). Vui lòng đảm bảo máy tính đã cắm dây mạng nội bộ BCA hoặc bật VPN ngành!", "WARNING")
                    time.sleep(2)
                    return False, None, None, None
            except Exception:
                pass

            time.sleep(1)

        return False, None, None, None

    def is_logged_in(self):
        """Kiểm tra người dùng đã vào giao diện làm việc chính hay chưa."""
        try:
            if not self.driver:
                return False

            curr_url = self.driver.current_url.lower()

            # Nếu đang ở trang lỗi hoặc trang nội bộ trình duyệt
            if any(err in curr_url for err in ["error", "chrome://", "edge://"]):
                return False

            # Kiểm tra xem có phải trang lỗi kết nối mạng (chưa kết nối mạng BCA) hay không
            body_txt = self.driver.find_element(By.TAG_NAME, "body").text.lower()
            if any(net_err in body_txt for net_err in [
                "err_name_not_resolved", "dns_probe_finished", "err_connection",
                "không thể truy cập trang web", "this site can’t be reached",
                "net::err_"
            ]):
                return False

            # 1. Kiểm tra các thành phần của giao diện chính sau khi đăng nhập
            main_elements = self.driver.find_elements(
                By.CSS_SELECTOR,
                "app-main-layout, nz-header, app-xu-ly, app-van-ban, .ant-layout-header, nz-content .ant-table"
            )
            for el in main_elements:
                if el.is_displayed():
                    return True

            # 2. Kiểm tra URL hiện tại đã chuyển vào các trang chức năng
            if "vbdh.cantho.bca" in curr_url:
                if any(x in curr_url for x in ["#/document", "#/home", "/document", "/dashboard", "/xu-ly"]):
                    return True
                # Nếu URL có hash điều hướng và không phải trang đăng nhập
                if "#/" in curr_url and "login" not in curr_url and "passport" not in curr_url:
                    if self.driver.find_elements(By.CSS_SELECTOR, "nz-layout, app-main-layout"):
                        return True

        except Exception:
            pass
        return False

    def login(self, username, password):
        """
        Thực hiện quy trình đăng nhập tuần tự theo từng bước:
        - Bước 1: Mở trình duyệt và truy cập trang web https://vbdh.cantho.bca
        - Bước 2: Chờ trang web tải và hiển thị giao diện đăng nhập (HỆ THỐNG QLVB & DHTN) như trong hình ảnh
        - Bước 3: Điền thông tin Tên tài khoản và Mật khẩu
        - Bước 4: Nhấn nút [ĐĂNG NHẬP]
        - Bước 5: Chờ phản hồi hệ thống và xác nhận đăng nhập thành công
        """
        url_login = self.settings.get("url_login", "https://vbdh.cantho.bca")
        max_retries = int(self.settings.get("retry_count", 5))

        for attempt in range(1, max_retries + 1):
            if self.check_abort():
                return False

            self.log("=" * 60)
            self.log(f"🔑 [LẦN THỬ {attempt}/{max_retries}] BẮT ĐẦU ĐĂNG NHẬP TÀI KHOẢN: {username}")
            self.log("=" * 60)

            # BƯỚC 1: Truy cập trang web
            self.log(f"[BƯỚC 1/5] Mở trình duyệt và truy cập: {url_login}")
            try:
                curr_url = self.driver.current_url.lower() if self.driver else ""
                if "vbdh.cantho.bca" not in curr_url or attempt > 1:
                    self.driver.get(url_login)
                time.sleep(1)
            except Exception as e:
                self.log(f"Lỗi khi điều hướng tới trang web: {self._format_err(e)}", "WARNING")

            # Xử lý cảnh báo chứng chỉ SSL nếu có
            self._bypass_security_warning_if_needed()

            # BƯỚC 2: Chờ giao diện đăng nhập hiển thị như hình ảnh
            self.log("[BƯỚC 2/5] Đang chờ hệ thống tải và hiển thị giao diện đăng nhập (HỆ THỐNG QLVB & DHTN)...")
            ready, user_el, pass_el, btn_el = self.wait_for_login_page_ready(timeout=40)

            if self.check_abort():
                return False

            # Xử lý trường hợp phiên làm việc cũ đang mở
            if ready and user_el == "ALREADY_LOGGED_IN":
                self.log(f"Phát hiện phiên làm việc cũ đang mở, tiến hành đăng xuất trước khi đăng nhập tài khoản [{username}]...", "INFO")
                self.logout(username)
                time.sleep(2)
                continue

            # Nếu chưa thấy giao diện đăng nhập xuất hiện
            if not ready or not user_el or not pass_el:
                self.log(f"⚠️ Chưa hiển thị giao diện đăng nhập ở lần thử {attempt}. Chuẩn bị thử lại...", "WARNING")
                time.sleep(2)
                continue

            self.log("✓ Đã nhận diện giao diện đăng nhập (HỆ THỐNG QLVB & DHTN) hiển thị đầy đủ!", "SUCCESS")

            # BƯỚC 3: Điền thông tin đăng nhập
            self.log(f"[BƯỚC 3/5] Điền thông tin tài khoản: {username}...")
            try:
                # 3.1. Ô Tên đăng nhập / Email (Gõ tự nhiên như con người)
                self.type_like_human(user_el, username)
                self.log(f"✓ Đã điền Tên tài khoản: {username}")
                self.human_delay(0.2, 0.5)

                # 3.2. Ô Mật khẩu (Gõ tự nhiên như con người)
                self.type_like_human(pass_el, password)
                self.log("✓ Đã điền Mật khẩu.")
                self.human_delay(0.3, 0.6)

            except Exception as e:
                self.log(f"Gặp lỗi khi điền biểu mẫu đăng nhập lần {attempt}: {self._format_err(e)}", "WARNING")
                time.sleep(2)
                continue

            # BƯỚC 4: Nhấn nút ĐĂNG NHẬP
            self.log("[BƯỚC 4/5] Nhấn nút [ĐĂNG NHẬP]...")
            try:
                clicked = False
                if btn_el:
                    try:
                        if btn_el.is_displayed() and btn_el.is_enabled():
                            btn_el.click()
                            clicked = True
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", btn_el)
                        clicked = True

                if not clicked:
                    pass_el.send_keys(Keys.ENTER)
                    clicked = True

                self.log("✓ Đã gửi yêu cầu đăng nhập, đang chờ phản hồi từ máy chủ...")
            except Exception as e:
                self.log(f"Gặp lỗi khi nhấn nút đăng nhập: {self._format_err(e)}", "WARNING")
                time.sleep(2)
                continue

            # BƯỚC 5: Chờ phản hồi và kiểm tra kết quả
            self.log("[BƯỚC 5/5] Kiểm tra kết quả phản hồi đăng nhập...")
            start_wait = time.time()
            login_success = False

            while time.time() - start_wait < 15:
                if self.check_abort():
                    return False

                if self.is_logged_in():
                    login_success = True
                    break

                err_text = self._check_login_error_message()
                if err_text:
                    self.log(f"⚠️ Máy chủ thông báo: {err_text}", "WARNING")
                    break

                time.sleep(1)

            if login_success:
                self.log(f"🎉 ĐĂNG NHẬP THÀNH CÔNG tài khoản [{username}]!", "SUCCESS")
                time.sleep(1.5)
                return True
            else:
                self.log(f"Chưa vào được hệ thống (có thể mật khẩu sai hoặc mạng phản hồi chậm). Thử lại lần {attempt + 1}/{max_retries}...", "WARNING")
                time.sleep(2)

        self.log(f"❌ Không thể đăng nhập tài khoản [{username}] sau {max_retries} lần thử!", "ERROR")
        return False

    def navigate_to_documents(self):
        """
        Navigate to: https://vbdh.cantho.bca/#/document/van-ban-don-vi/van-ban-den/xu-ly/0/0
        and click tab Tra cứu thông tin.
        """
        url_doc = self.settings.get(
            "url_document",
            "https://vbdh.cantho.bca/#/document/van-ban-don-vi/van-ban-den/xu-ly/0/0"
        )
        xpath_tab = self.settings.get(
            "xpath_tab",
            "/html/body/app-root/div/app-main-layout/nz-layout/nz-layout/nz-content/div/app-xu-ly/div/nz-tabset/nz-tabs-nav/div/div/div[4]/button/div"
        )

        self.log(f"Truy cập trang văn bản: {url_doc}")
        try:
            self.driver.get(url_doc)
        except Exception as e:
            self.log(f"Điều hướng đến trang văn bản ({e})...", "WARNING")

        time.sleep(2.5)

        # Wait for tab button and click it dynamically
        self.log("Tìm và nhấp vào Tab Tra cứu thông tin...")
        clicked_tab = self.click_workflow_tab("Tra cứu thông tin", fallback_xpath=xpath_tab, timeout=12)

        if not clicked_tab:
            self.log("Không tìm thấy Tab theo XPath chính xác, kiểm tra dữ liệu bảng hiện hành...", "WARNING")

        # Wait for table to load
        time.sleep(2)
        self.wait_for_table_loaded()

    def click_sidebar_menu(self, menu_desc, fallback_xpath=None, timeout=12):
        """
        Dynamically finds and clicks a sidebar menu item in nz-sider by text and keywords,
        automatically expanding parent submenus if collapsed.
        """
        self.log(f"Đang mở menu thanh bên: {menu_desc}...")
        start = time.time()

        clean_desc = menu_desc.replace("Menu", "").strip()
        lower_desc = clean_desc.lower()

        # 1. Expand parent submenu in nz-sider if collapsed
        try:
            parent_keywords = []
            if "đến" in lower_desc:
                parent_keywords.extend(["văn bản đến", "tiếp nhận", "xử lý"])
            elif "đi" in lower_desc:
                parent_keywords.extend(["văn bản đi", "ban hành", "xử lý"])
            elif "ý kiến" in lower_desc:
                parent_keywords.extend(["ý kiến", "chỉ đạo"])

            submenus = self.driver.find_elements(By.XPATH, "//nz-sider//li[contains(@class, 'ant-menu-submenu')]")
            for sm in submenus:
                try:
                    sm_cls = sm.get_attribute("class") or ""
                    sm_text = (sm.text or "").lower()
                    if any(pk in sm_text for pk in parent_keywords):
                        if "ant-menu-submenu-open" not in sm_cls:
                            title_btn = sm.find_elements(By.XPATH, ".//div[contains(@class, 'ant-menu-submenu-title')]")
                            if title_btn and title_btn[0].is_displayed():
                                self.driver.execute_script("arguments[0].click();", title_btn[0])
                                time.sleep(0.8)
                except Exception:
                    pass
        except Exception:
            pass

        # 2. Build prioritized selectors for the sidebar menu item
        menu_selectors = []
        if fallback_xpath:
            menu_selectors.append(fallback_xpath)

        if "tiếp nhận" in lower_desc and "đến" in lower_desc:
            menu_selectors.extend([
                "//nz-sider//li[contains(@class, 'ant-menu-item') and (contains(., 'Tiếp nhận') or contains(., 'tiếp nhận'))]",
                "//nz-sider//span[contains(normalize-space(.), 'Tiếp nhận văn bản đến') or contains(., 'Tiếp nhận')]"
            ])
        elif "xử lý" in lower_desc and "đến" in lower_desc:
            menu_selectors.extend([
                "//nz-sider//li[contains(@class, 'ant-menu-item') and (contains(., 'Xử lý văn bản đến') or (contains(., 'Xử lý') and contains(., 'đến')))]",
                "//nz-sider//span[contains(normalize-space(.), 'Xử lý văn bản đến')]"
            ])
        elif "ban hành" in lower_desc and "đi" in lower_desc:
            menu_selectors.extend([
                "//nz-sider//li[contains(@class, 'ant-menu-item') and (contains(., 'Ban hành') or contains(., 'ban hành'))]",
                "//nz-sider//span[contains(normalize-space(.), 'Ban hành văn bản đi') or contains(., 'Ban hành')]"
            ])
        elif "xử lý" in lower_desc and "đi" in lower_desc:
            menu_selectors.extend([
                "//nz-sider//li[contains(@class, 'ant-menu-item') and (contains(., 'Xử lý văn bản đi') or (contains(., 'Xử lý') and contains(., 'đi')))]",
                "//nz-sider//span[contains(normalize-space(.), 'Xử lý văn bản đi')]"
            ])
        else:
            menu_selectors.extend([
                f"//nz-sider//li[contains(@class, 'ant-menu-item') and contains(., '{clean_desc}')]",
                f"//nz-sider//span[contains(., '{clean_desc}')]"
            ])

        menu_selectors.append(f"//nz-sider//*[contains(@class, 'ant-menu-item') and contains(., '{clean_desc}')]")

        while time.time() - start < timeout:
            if self.check_abort():
                return False

            # Thử qua các selectors
            for sel in menu_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, sel)
                    for el in elements:
                        if el.is_displayed():
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                            time.sleep(0.2)
                            try:
                                el.click()
                            except Exception:
                                self.driver.execute_script("arguments[0].click();", el)
                            self.log(f"-> Đã click menu: {menu_desc}")
                            time.sleep(1.5)
                            self.wait_for_table_loaded()
                            return True
                except Exception:
                    pass

            # Quét trực tiếp các mục li trong nz-sider
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "nz-sider .ant-menu-item, nz-sider li")
                for it in items:
                    if it.is_displayed():
                        it_text = (it.text or "").lower()
                        if clean_desc.lower() in it_text or (("tiếp nhận" in lower_desc and "tiếp nhận" in it_text) or ("ban hành" in lower_desc and "ban hành" in it_text)):
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", it)
                            time.sleep(0.2)
                            self.driver.execute_script("arguments[0].click();", it)
                            self.log(f"-> Đã click menu qua DOM scan: {it.text.strip()}")
                            time.sleep(1.5)
                            self.wait_for_table_loaded()
                            return True
            except Exception:
                pass

            time.sleep(0.5)

        self.log(f"Cảnh báo: Không thể click menu '{menu_desc}'", "WARNING")
        return False

    def click_workflow_tab(self, tab_desc, fallback_xpath=None, timeout=14):
        """
        Dynamically finds and clicks a workflow Tab in nz-tabset by matching tab title text,
        role='tab', or button text, and verifies the tab becomes ACTIVE.
        Solves the issue where accounts with incoming/outgoing documents fail to click 'Tra cứu thông tin'.
        """
        self.log(f"Đang tìm và chuyển sang: {tab_desc}...")
        start = time.time()

        clean_desc = tab_desc.replace("Tab", "").replace("Sub-tab", "").replace("Nút", "").strip()
        lower_desc = clean_desc.lower()

        # Xác định bộ từ khóa tìm kiếm theo ngữ nghĩa
        target_keywords = []
        if "tra cứu" in lower_desc or "tìm kiếm" in lower_desc:
            target_keywords = ["tra cứu thông tin", "tra cứu", "tìm kiếm"]
        elif "đã ban hành" in lower_desc:
            target_keywords = ["đã ban hành"]
        elif "chờ ban hành" in lower_desc:
            target_keywords = ["chờ ban hành"]
        elif "đã cho ý kiến" in lower_desc:
            target_keywords = ["đã cho ý kiến"]
        elif "cho ý kiến" in lower_desc:
            target_keywords = ["cho ý kiến"]
        elif "ý kiến" in lower_desc:
            target_keywords = ["ý kiến"]
        else:
            target_keywords = [lower_desc]

        def _is_matching_tab(text):
            t = (text or "").lower().strip()
            if not t:
                return False
            # Nếu mục tiêu là "đã ban hành", TUYỆT ĐỐI không match nếu có "chờ", "chưa", "dự thảo"
            if "đã ban hành" in lower_desc:
                if any(neg in t for neg in ["chờ", "chưa", "dự thảo"]):
                    return False
                return "đã ban hành" in t
            # Nếu mục tiêu là "đã cho ý kiến", TUYỆT ĐỐI không match nếu có "chờ", "chưa"
            if "đã cho ý kiến" in lower_desc:
                if any(neg in t for neg in ["chờ", "chưa"]):
                    return False
                return "đã cho ý kiến" in t
            # Nếu mục tiêu là "tra cứu", tránh match nhầm các tab khác
            if "tra cứu" in lower_desc or "tìm kiếm" in lower_desc:
                return any(kw in t for kw in ["tra cứu", "tìm kiếm"])
            return any(kw in t for kw in target_keywords)

        # 1. Kiểm tra nếu Tab này ĐÃ ĐANG HOẠT ĐỘNG thì không cần bấm lại
        try:
            active_tabs = self.driver.find_elements(
                By.XPATH,
                "//nz-tabset//div[contains(@class, 'ant-tabs-tab-active')] | "
                "//nz-tabs-nav//div[contains(@class, 'ant-tabs-tab-active')] | "
                "//div[contains(@class, 'ant-tabs-tab-active')] | "
                "//*[@role='tab' and @aria-selected='true']"
            )
            for at in active_tabs:
                if at.is_displayed():
                    if _is_matching_tab(at.text):
                        self.log(f"✓ '{tab_desc}' hiện ĐÃ ĐANG HOẠT ĐỘNG.", "SUCCESS")
                        return True
        except Exception:
            pass

        # 2. Xây dựng danh sách selectors theo từ khóa (ưu tiên fallback_xpath chính xác)
        tab_selectors = []
        if fallback_xpath:
            tab_selectors.append(fallback_xpath)
            if fallback_xpath.endswith("/button/div"):
                tab_selectors.append(fallback_xpath[:-4])
                tab_selectors.append(fallback_xpath[:-4] + "/span")
            elif fallback_xpath.endswith("/button"):
                tab_selectors.append(fallback_xpath + "/div")
                tab_selectors.append(fallback_xpath + "/span")

        for kw in target_keywords:
            tab_selectors.extend([
                f"//nz-tabset//div[contains(@class, 'ant-tabs-tab') and contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]",
                f"//nz-tabs-nav//*[@role='tab' and contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]",
                f"//nz-tabs-nav//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]",
                f"//nz-tabset//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]",
                f"//nz-tabset//*[contains(@class, 'ant-tabs-tab') and .//*[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]]",
            ])

        # Bổ sung selector cho nút hành động đặc thù (ví dụ: Nút Đã cho ý kiến)
        if "nút" in tab_desc.lower() or "button" in tab_desc.lower() or "đã cho ý kiến" in lower_desc:
            for kw in target_keywords:
                tab_selectors.extend([
                    f"//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĐ', 'abcdefghijklmnopqrstuvwxyzàáâãèéêìíòóôõùúýđ'), '{kw}')]",
                    f"//div[contains(@class, 'button') or contains(@class, 'btn')][contains(., '{kw}')]"
                ])

        while time.time() - start < timeout:
            if self.check_abort():
                return False

            # Chiến lược A: Dùng các XPaths chuyên biệt
            for sel in tab_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, sel)
                    for el in elements:
                        if el.is_displayed():
                            el_txt = (el.text or "").strip().lower()
                            # Bỏ qua nếu text chứa từ phủ định của tab đích
                            if el_txt:
                                if "đã ban hành" in lower_desc and any(neg in el_txt for neg in ["chờ", "chưa", "dự thảo"]):
                                    continue
                                if "đã cho ý kiến" in lower_desc and any(neg in el_txt for neg in ["chờ", "chưa"]):
                                    continue

                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                            time.sleep(0.2)
                            try:
                                el.click()
                            except Exception:
                                self.driver.execute_script("arguments[0].click();", el)
                            self.log(f"-> Đã nhấn: {tab_desc}")
                            time.sleep(1.5)
                            self.wait_for_table_loaded()

                            # Kiểm tra xác nhận Tab đã kích hoạt
                            try:
                                active = self.driver.find_elements(By.CSS_SELECTOR, ".ant-tabs-tab-active, [aria-selected='true']")
                                for a in active:
                                    if _is_matching_tab(a.text):
                                        self.log(f"✓ Xác nhận '{tab_desc}' đã chuyển thành công!", "SUCCESS")
                                        return True
                            except Exception:
                                pass
                            return True
                except Exception:
                    pass

            # Chiến lược B: Quét trực tiếp toàn bộ các Tab trong nz-tabset / nz-tabs-nav
            try:
                all_tabs = self.driver.find_elements(By.CSS_SELECTOR, "nz-tabs-nav .ant-tabs-tab, nz-tabset .ant-tabs-tab, div[role='tab'], nz-tabs-nav button")
                for tab in all_tabs:
                    if tab.is_displayed():
                        t_text = (tab.text or "").lower()
                        if _is_matching_tab(t_text):
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tab)
                            time.sleep(0.2)
                            try:
                                tab.click()
                            except Exception:
                                self.driver.execute_script("arguments[0].click();", tab)
                            self.log(f"-> Đã nhấn Tab qua DOM Scan: '{tab.text.strip()}'")
                            time.sleep(1.5)
                            self.wait_for_table_loaded()
                            return True
            except Exception:
                pass

            time.sleep(0.6)

        self.log(f"⚠️ CẢNH BÁO: Không thể click vào '{tab_desc}'!", "WARNING")
        return False

    def click_element_robust(self, xpath, description="", timeout=12):
        """
        Robustly clicks an element using XPath with auto-expanding sidebar submenus,
        scrolling, and JS click fallback. Delegates intelligently to menu/tab clickers if appropriate.
        """
        desc_lower = description.lower()
        if "menu" in desc_lower:
            return self.click_sidebar_menu(description, fallback_xpath=xpath, timeout=timeout)
        elif "tab" in desc_lower or "tra cứu" in desc_lower or "đã ban hành" in desc_lower:
            return self.click_workflow_tab(description, fallback_xpath=xpath, timeout=timeout)

        self.log(f"Đang mở/click: {description}...")
        start = time.time()

        # If xpath is inside a sidebar submenu (/nz-sider/.../li[X]/div[2]/...), check if submenu is collapsed
        m_sub = re.search(r'(.*?/nz-sider/div/ul/li\[\d+\])/div\[2\]', xpath)
        if m_sub:
            parent_li_xpath = m_sub.group(1)
            try:
                parent_lis = self.driver.find_elements(By.XPATH, parent_li_xpath)
                if parent_lis:
                    cls = parent_lis[0].get_attribute("class") or ""
                    if "ant-menu-submenu-open" not in cls:
                        title_els = parent_lis[0].find_elements(By.XPATH, "./div[1] | .//div[contains(@class, 'ant-menu-submenu-title')]")
                        if title_els:
                            self.driver.execute_script("arguments[0].click();", title_els[0])
                            time.sleep(1)
            except Exception:
                pass

        while time.time() - start < timeout:
            if self.check_abort():
                return False
            try:
                elements = self.driver.find_elements(By.XPATH, xpath)
                if elements and elements[0].is_displayed():
                    el = elements[0]
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                    time.sleep(0.3)
                    try:
                        el.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", el)
                    self.log(f"-> Đã click: {description}")
                    time.sleep(1.5)
                    self.wait_for_table_loaded()
                    return True
                elif elements:
                    el = elements[0]
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                    self.driver.execute_script("arguments[0].click();", el)
                    self.log(f"-> Đã click (JS): {description}")
                    time.sleep(1.5)
                    self.wait_for_table_loaded()
                    return True
            except Exception:
                time.sleep(0.5)

        self.log(f"Cảnh báo: Không thể click '{description}' (XPath: {xpath})", "WARNING")
        return False

    def is_table_loading(self):
        """Kiểm tra xem bảng dữ liệu có đang trong trạng thái loading (quay spinner, mờ, aria-busy) hay không."""
        try:
            spinners = self.driver.find_elements(
                By.CSS_SELECTOR,
                ".ant-spin-spinning, nz-spin.ant-spin, .ant-spin-dot, "
                ".ant-spin-nested-loading > div > .ant-spin, .ant-table-spin-holder"
            )
            for s in spinners:
                try:
                    if s.is_displayed():
                        return True
                except Exception:
                    pass

            blur_containers = self.driver.find_elements(By.CSS_SELECTOR, ".ant-spin-blur, [aria-busy='true']")
            for b in blur_containers:
                try:
                    if b.is_displayed():
                        return True
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def get_pagination_info(self):
        """
        Trích xuất thông tin phân trang Ant Design / Ng-Zorro:
        - current_page: Trang đang kích hoạt
        - total_pages: Tổng số trang có thể có (tính theo item lớn nhất)
        - total_items: Tổng số bản ghi nếu có hiển thị trên thanh phân trang
        - has_next: Nút Tiếp theo có đang khả dụng không (không bị disabled)
        - has_pagination: Có thanh phân trang trên màn hình hay không
        """
        info = {
            "current_page": 1,
            "total_pages": 1,
            "total_items": 0,
            "has_next": False,
            "has_pagination": False
        }
        try:
            active_items = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-item-active")
            for ai in active_items:
                if ai.is_displayed() and ai.text.strip().isdigit():
                    info["current_page"] = int(ai.text.strip())
                    info["has_pagination"] = True
                    break

            page_items = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-item")
            for pi in page_items:
                try:
                    txt = pi.text.strip()
                    if txt.isdigit():
                        val = int(txt)
                        if val > info["total_pages"]:
                            info["total_pages"] = val
                        info["has_pagination"] = True
                except Exception:
                    pass

            total_texts = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-total-text, .ant-pagination-total-text")
            for tt in total_texts:
                try:
                    txt = tt.text.strip().lower()
                    m = re.search(r'(\d+[\.,]?\d*)\s*(bản ghi|văn bản|mục|item|kết quả|\/)', txt)
                    if m:
                        num_str = m.group(1).replace(".", "").replace(",", "")
                        if num_str.isdigit():
                            info["total_items"] = int(num_str)
                except Exception:
                    pass

            next_btns = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-next")
            for nb in next_btns:
                cls = (nb.get_attribute("class") or "").lower()
                if "disabled" not in cls:
                    info["has_next"] = True
                    info["has_pagination"] = True
                    break
        except Exception:
            pass
        return info

    def click_page_number(self, page_number):
        """Bấm trực tiếp vào nút số trang trên thanh phân trang Ant Design (vd: trang 2, 3...)."""
        try:
            selectors = [
                f"//li[contains(@class, 'ant-pagination-item') and not(contains(@class, 'ant-pagination-item-active'))][.//a[normalize-space(text())='{page_number}'] or normalize-space(text())='{page_number}']",
                f"//li[contains(@class, 'ant-pagination-item')][.//a[normalize-space(text())='{page_number}'] or normalize-space(text())='{page_number}']"
            ]
            for sel in selectors:
                btns = self.driver.find_elements(By.XPATH, sel)
                if btns and btns[0].is_displayed():
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btns[0])
                    time.sleep(0.3)
                    self.driver.execute_script("arguments[0].click();", btns[0])
                    return True
        except Exception:
            pass
        return False

    def is_table_explicitly_empty(self, min_wait_elapsed=0.0):
        """
        Kiểm tra xem giao diện có ĐANG HIỂN THỊ CHÍNH THỨC thông báo không có dữ liệu hay không.
        Chống phán đoán nhầm khi mạng nội bộ bị chậm:
        - Không được coi là rỗng nếu đang loading spinner.
        - Không được coi là rỗng nếu chưa đợi tối thiểu 8 giây (tránh placeholder mặc định của Angular SPA).
        - Không được coi là rỗng nếu thanh phân trang vẫn báo có dữ liệu (total_pages > 1 hoặc has_next).
        """
        # Nếu đang có spinner quay -> chắc chắn đang load, không phải rỗng
        if self.is_table_loading():
            return False

        # Nếu chưa đợi tối thiểu 8 giây -> mạng nội bộ chưa kịp phản hồi, không được coi là rỗng
        if min_wait_elapsed < 8.0:
            return False

        # Kiểm tra thanh phân trang: Nếu có nhiều trang hoặc nút Next mở -> chắc chắn có dữ liệu
        p_info = self.get_pagination_info()
        if p_info["total_pages"] > 1 or p_info["has_next"] or p_info["total_items"] > 0:
            return False

        try:
            # 1. Kiểm tra các class rỗng tiêu chuẩn của Ng-Zorro / Ant Design
            empty_selectors = [
                ".ant-table-placeholder",
                ".ant-empty",
                "nz-embed-empty",
                ".ant-empty-description",
                ".ant-empty-normal"
            ]
            for sel in empty_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, sel)
                for el in elements:
                    try:
                        if el.is_displayed():
                            txt = el.text.strip().lower()
                            if any(k in txt for k in ["không có dữ liệu", "không tìm thấy dữ liệu", "chưa có dữ liệu", "no data"]):
                                return True
                    except Exception:
                        pass

            # 2. Kiểm tra text trong khối tbody của bảng
            tbodies = self.driver.find_elements(By.XPATH, "//nz-table//tbody | //table//tbody")
            for tb in tbodies:
                try:
                    if tb.is_displayed():
                        txt = tb.text.strip().lower()
                        if any(k in txt for k in ["không có dữ liệu", "không tìm thấy dữ liệu", "chưa có dữ liệu", "no data"]):
                            return True
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def get_table_data_rows(self):
        """
        Tìm tất cả các hàng dữ liệu thực tế (<tr>) đang hiển thị trong bảng.
        Loại trừ các hàng thông báo rỗng (placeholder) hoặc hàng mở rộng (expanded-row).
        """
        try:
            rows = self.driver.find_elements(
                By.XPATH,
                "//nz-table//tbody/tr[not(contains(@class, 'ant-table-placeholder')) and not(contains(@class, 'ant-table-expanded-row'))] | "
                "//table//tbody/tr[not(contains(@class, 'ant-table-placeholder')) and not(contains(@class, 'ant-table-expanded-row'))]"
            )
            valid_rows = []
            for r in rows:
                try:
                    if r.is_displayed():
                        txt = r.text.strip()
                        if txt and not any(k in txt.lower() for k in ["không có dữ liệu", "no data", "chưa có dữ liệu"]):
                            valid_rows.append(r)
                except Exception:
                    pass
            return valid_rows
        except Exception:
            return []

    def get_table_first_row_signature(self):
        """
        Lấy chữ ký (nội dung text ngắn) của dòng dữ liệu đầu tiên trong bảng.
        Dùng để phát hiện chính xác khi nào bảng đã nạp xong trang mới (khác trang cũ) khi phân trang.
        """
        try:
            rows = self.get_table_data_rows()
            if rows:
                return rows[0].text.strip()[:120]
        except Exception:
            pass
        return ""

    def wait_for_table_loaded(self, timeout=35, min_wait=1.2, previous_first_row_sig=None, expect_data=False):
        """
        Chờ đợi thông minh và bền bỉ để bảng dữ liệu tải xong khi mạng nội bộ bị chậm:
        1. Chờ tối thiểu min_wait giây để Angular SPA gửi request và cập nhật DOM.
        2. Chờ mọi biểu tượng loading/spinner (.ant-spin-spinning, nz-spin, v.v.) biến mất hoàn toàn.
        3. Đảm bảo bảng rơi vào 1 trong 2 trạng thái rõ ràng:
           a) ĐÃ CÓ DỮ LIỆU: Xuất hiện ít nhất 1 hàng tr hợp lệ (khác hàng trang cũ nếu có previous_first_row_sig).
           b) HOÀN TOÀN TRỐNG: Hiển thị thông báo rỗng chính thức và đã đợi đủ thời gian cho mạng nội bộ phản hồi.
        4. Nếu expect_data=True (vd qua trang sau): kiên nhẫn đợi đủ thời gian, tuyệt đối không vội vàng coi là rỗng.
        """
        if min_wait > 0:
            time.sleep(min_wait)

        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.check_abort():
                return False

            # Nếu đang có spinner quay, tiếp tục chờ
            if self.is_table_loading():
                time.sleep(0.5)
                continue

            # Kiểm tra hàng dữ liệu trong bảng
            rows = self.get_table_data_rows()
            if rows:
                first_text = rows[0].text.strip()
                if len(first_text) > 3:
                    # Nếu có chữ ký trang trước, đảm bảo dữ liệu đã đổi sang trang mới
                    if previous_first_row_sig and first_text[:120] == previous_first_row_sig:
                        time.sleep(0.4)
                        continue
                    # Bảng đã có dữ liệu hợp lệ và hoàn tất hiển thị
                    return True
                else:
                    # Hàng tr đã có nhưng text trống (Angular đang hoàn tất data-binding)
                    time.sleep(0.4)
                    continue

            elapsed = time.time() - start_time

            # Kiểm tra thanh phân trang: Nếu thanh phân trang chỉ ra có dữ liệu, tiếp tục chờ
            p_info = self.get_pagination_info()
            if p_info["total_pages"] > 1 or p_info["has_next"] or p_info["total_items"] > 0:
                time.sleep(0.5)
                continue

            # Nếu không kỳ vọng dữ liệu (trang 1 chưa biết có hay không) và đã đợi đủ lâu
            if not expect_data and elapsed > 8.0:
                if self.is_table_explicitly_empty(min_wait_elapsed=elapsed):
                    return True

            time.sleep(0.5)

        return False

    def extract_current_page_data(self, timeout=30, max_retries=3):
        """
        Trích xuất văn bản từ trang hiện tại với cơ chế chờ thích ứng mạng nội bộ bị chậm:
        - Tự động thử lại nhiều lần nếu mạng chậm chưa kịp hiển thị dữ liệu bảng.
        - Kết hợp trích xuất DOM hàng và phân tích innerText dự phòng.
        - Tuyệt đối không phán đoán nhầm 0 văn bản khi trang vẫn đang chờ dữ liệu từ mạng.
        """
        for attempt in range(1, max_retries + 1):
            if self.check_abort():
                return []

            documents = []

            # Strategy 1: DOM row extraction
            try:
                # 1. Detect header columns if present
                col_map = {}
                try:
                    headers = self.driver.find_elements(By.XPATH, "//nz-table//thead//th | //table//thead//th")
                    for idx, th in enumerate(headers):
                        txt = th.text.strip().lower()
                        if "số đến" in txt or "số văn bản đến" in txt:
                            col_map["so_den"] = idx
                        elif "số đi" in txt or "số ban hành" in txt or "số, ký hiệu" in txt or "số ký hiệu" in txt or "ký hiệu" in txt or "số vb" in txt:
                            col_map["so_ky_hieu"] = idx
                        elif "đơn vị" in txt or "cơ quan" in txt or "nơi gửi" in txt or "nơi nhận" in txt or "đơn vị nhận" in txt or "đơn vị gửi" in txt or "đơn vị soạn thảo" in txt:
                            col_map["don_vi_gui"] = idx
                        elif "trích yếu" in txt or "nội dung" in txt:
                            col_map["trich_yeu"] = idx
                        elif "phương án" in txt or "chỉ đạo" in txt or "đề xuất" in txt or "xử lý" in txt or "người ký" in txt or "lãnh đạo ký" in txt or "cán bộ ký" in txt:
                            col_map["phuong_an"] = idx
                        elif "ngày nhận" in txt or "ngày đến" in txt or "ngày ban hành" in txt or "ngày phát hành" in txt or "ngày ký" in txt or "ngày gửi" in txt or "ngày văn bản" in txt or "thời gian" in txt:
                            col_map["ngay_nhan"] = idx
                        elif "trạng thái" in txt or "tình trạng" in txt:
                            col_map["trang_thai"] = idx
                        elif txt in ["tt", "stt", "số tt"] or txt == "#":
                            col_map["tt"] = idx
                except Exception:
                    col_map = {}

                table_rows = self.get_table_data_rows()
                if table_rows:
                    for tr in table_rows:
                        tds = tr.find_elements(By.TAG_NAME, "td")
                        if not tds or len(tds) < 4:
                            continue

                        cell_texts = [td.text.strip() for td in tds]
                        doc_item = parse_row_cells(cell_texts, col_map=col_map if len(col_map) >= 3 else None)
                        if not doc_item:
                            continue

                        doc_item["raw_content"] = tr.text
                        if doc_item["so_den"] or doc_item["so_ky_hieu_vb"] or doc_item["trich_yeu"]:
                            documents.append(doc_item)
            except Exception as e:
                self.log(f"DOM extraction warning: {e}", "WARNING")

            # Strategy 2: Fallback text parsing if DOM returned 0 items
            if not documents:
                try:
                    container = None
                    for selector in ["nz-table", "app-xu-ly", "nz-content"]:
                        elements = self.driver.find_elements(By.TAG_NAME, selector)
                        if elements and elements[0].is_displayed():
                            container = elements[0]
                            break

                    raw_text = container.text if container else self.driver.find_element(By.TAG_NAME, "body").text
                    parsed_records = parse_raw_text(raw_text)
                    if parsed_records:
                        self.log(f"Trích xuất thành công {len(parsed_records)} văn bản từ cấu trúc văn bản giao diện!", "INFO")
                        documents = parsed_records
                except Exception as e:
                    self.log(f"Lỗi khi trích xuất text từ trang: {e}", "WARNING")

            # Nếu đã trích xuất được dữ liệu, trả về ngay
            if documents:
                return documents

            # Kiểm tra xem thanh phân trang có báo dữ liệu không
            p_info = self.get_pagination_info()
            if p_info["has_next"] or p_info["total_pages"] > 1 or p_info["total_items"] > 0:
                self.log(f"Máy chủ nội bộ đang nạp dữ liệu (Mạng chậm). Đang đợi thêm (Lần {attempt}/{max_retries})...", "INFO")
                time.sleep(2.5)
                self.wait_for_table_loaded(timeout=15, min_wait=0.5, expect_data=True)
                continue

            # Nếu chưa có dữ liệu và cũng KHÔNG hiển thị rỗng -> Mạng nội bộ đang phản hồi chậm
            if attempt < max_retries:
                self.log(f"Bảng dữ liệu đang tải chậm (mạng nội bộ), đang đợi thêm (Lần {attempt}/{max_retries})...", "INFO")
                time.sleep(2.5)
                self.wait_for_table_loaded(timeout=12, min_wait=0.5)

        return []

    def go_to_next_page(self, current_page=None):
        """
        Chuyển sang trang tiếp theo trên thanh phân trang Ant Design/Ng-Zorro.
        Bảo vệ chống nghẽn mạng nội bộ:
        1. Ghi nhận chữ ký dòng đầu tiên và số trang hiện tại trước khi bấm.
        2. Nhấn nút Next (trang sau).
        3. Chờ cho tới khi số trang thay đổi HOẶC chữ ký dòng đầu tiên thay đổi HOẶC bảng tải xong dữ liệu mới.
        4. Tự động hỗ trợ click trực tiếp số trang nếu nút Next không kích hoạt được request do Angular lag.
        """
        prev_first_sig = self.get_table_first_row_signature()
        prev_page_num = current_page
        target_page = (current_page + 1) if current_page else None

        try:
            active_items = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-item-active")
            for ai in active_items:
                if ai.is_displayed() and ai.text.strip().isdigit():
                    prev_page_num = int(ai.text.strip())
                    if not target_page:
                        target_page = prev_page_num + 1
                    break
        except Exception:
            pass

        # Mô phỏng người dùng cuộn chuột nhẹ xuống xem bảng trước khi bấm trang tiếp theo
        self.simulate_human_scroll()
        self.human_delay(0.3, 0.7)

        next_selectors = [
            "//li[contains(@class, 'ant-pagination-next') and not(contains(@class, 'ant-pagination-disabled'))]/button",
            "//li[contains(@class, 'ant-pagination-next') and not(contains(@class, 'ant-pagination-disabled'))]/a",
            "//li[contains(@class, 'ant-pagination-next') and not(contains(@class, 'ant-pagination-disabled'))]",
            "//button[contains(@class, 'ant-pagination-item-link')][.//i[contains(@class, 'anticon-right')]]",
            "//button[contains(@class, 'ant-pagination-item-link')][.//*[contains(@class, 'anticon-right')]]"
        ]

        clicked = False
        for sel in next_selectors:
            try:
                btns = self.driver.find_elements(By.XPATH, sel)
                if btns and btns[0].is_displayed() and btns[0].is_enabled():
                    cls = (btns[0].get_attribute("class") or "").lower()
                    aria_dis = (btns[0].get_attribute("aria-disabled") or "").lower()
                    parent_cls = (btns[0].find_element(By.XPATH, "..").get_attribute("class") or "").lower()
                    if "disabled" in cls or "disabled" in parent_cls or aria_dis == "true":
                        continue

                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btns[0])
                    time.sleep(0.4)
                    try:
                        btns[0].click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", btns[0])
                    clicked = True
                    break
            except Exception:
                continue

        # Nếu nút Next không click được, thử click trực tiếp vào nút số trang target_page
        if not clicked and target_page:
            clicked = self.click_page_number(target_page)

        if not clicked:
            return False

        # Đã nhấn nút Chuyển trang: Chờ mạng nội bộ phản hồi và tải dữ liệu trang mới
        start_wait = time.time()
        page_changed = False
        while time.time() - start_wait < 15:
            if self.check_abort():
                return False

            if prev_page_num:
                try:
                    curr_active = self.driver.find_elements(By.CSS_SELECTOR, "li.ant-pagination-item-active")
                    for ca in curr_active:
                        if ca.is_displayed() and ca.text.strip().isdigit():
                            if int(ca.text.strip()) > prev_page_num:
                                page_changed = True
                                break
                except Exception:
                    pass

            curr_sig = self.get_table_first_row_signature()
            if prev_first_sig and curr_sig and curr_sig != prev_first_sig:
                page_changed = True

            if self.is_table_loading():
                break

            if page_changed:
                break

            # Nếu đợi 6 giây mà trang vẫn chưa đổi, thử bấm trực tiếp số trang một lần nữa
            if time.time() - start_wait > 6 and target_page and not page_changed:
                self.click_page_number(target_page)

            time.sleep(0.4)

        # Chờ bảng dữ liệu trang mới hoàn tất tải
        self.wait_for_table_loaded(timeout=35, min_wait=1.0, previous_first_row_sig=prev_first_sig, expect_data=True)
        time.sleep(0.5)
        return True

    def scrape_section_pages(self, username, section_name, max_pages=50, duplicate_threshold=50):
        """
        Crawls documents from current page table sequentially.
        Stops when count of duplicate documents already in DB for this account reaches >= duplicate_threshold (50).
        Bảo vệ chống mất dữ liệu khi mạng nội bộ bị chậm ở trang đầu hoặc qua các trang tiếp theo.
        """
        sec_new = 0
        sec_updated = 0
        sec_skipped = 0
        sec_total = 0
        consecutive_account_duplicates = 0
        total_account_duplicates = 0

        current_page = 1
        while current_page <= max_pages:
            if self.check_abort():
                self.log(f"[{section_name}] Người dùng yêu cầu dừng.", "WARNING")
                break

            self.log(f"[{section_name}] Đang đọc dữ liệu trang {current_page}...")
            
            # Đọc dữ liệu với cơ chế thích ứng độ trễ mạng nội bộ
            docs = self.extract_current_page_data(timeout=30, max_retries=3)

            # Cơ chế bảo vệ đặc biệt: Tránh bỏ dở mục do mạng nội bộ bị nghẽn
            if not docs:
                if current_page == 1:
                    # Trang 1: Tuyệt đối không vội vàng kết luận là 0 văn bản
                    is_truly_empty = False
                    for check_attempt in range(1, 4):
                        if self.check_abort():
                            break
                        self.log(f"[{section_name}] Trang 1 chưa hiển thị văn bản (mạng nội bộ có thể bị chậm), đang kiên nhẫn đợi máy chủ phản hồi (Lần {check_attempt}/3)...", "WARNING")
                        time.sleep(4.0)
                        self.wait_for_table_loaded(timeout=25, min_wait=1.0)
                        retry_docs = self.extract_current_page_data(timeout=20, max_retries=2)
                        if retry_docs:
                            docs = retry_docs
                            self.log(f"[{section_name}] ✓ Đã nhận diện được dữ liệu trang 1 sau khi mạng phản hồi!", "SUCCESS")
                            break
                        if self.is_table_explicitly_empty(min_wait_elapsed=15.0):
                            is_truly_empty = True
                            break

                    if not docs:
                        if is_truly_empty or self.is_table_explicitly_empty(min_wait_elapsed=15.0):
                            self.log(f"[{section_name}] Trang 1: Hệ thống xác nhận không có dữ liệu văn bản ('Không có dữ liệu'). Kết thúc mục.", "INFO")
                        else:
                            self.log(f"[{section_name}] ⚠️ Mạng nội bộ phản hồi quá chậm, không nhận diện được dữ liệu bảng trang 1 sau nhiều lần thử. Kết thúc mục.", "WARNING")
                        break
                else:
                    # Trang > 1: Tuyệt đối không dừng ngang do lag mạng!
                    self.log(f"[{section_name}] Trang {current_page} chưa thấy dữ liệu, mạng nội bộ có thể bị lag. Đang kích hoạt thử lại...", "WARNING")
                    
                    # Thử bấm trực tiếp số trang để kích hoạt lại Angular request
                    self.click_page_number(current_page)
                    time.sleep(3.5)
                    self.wait_for_table_loaded(timeout=25, min_wait=1.0, expect_data=True)
                    retry_docs = self.extract_current_page_data(timeout=20, max_retries=2)
                    if retry_docs:
                        docs = retry_docs
                        self.log(f"[{section_name}] ✓ Đã nhận diện được dữ liệu trang {current_page} sau khi thử lại!", "SUCCESS")
                    else:
                        # Kiểm tra lại một lần nữa nút Next có còn khả dụng hay đã thật sự hết trang
                        p_info = self.get_pagination_info()
                        if p_info["has_next"] or current_page < p_info["total_pages"]:
                            self.log(f"[{section_name}] Thanh phân trang vẫn còn trang tiếp theo, đang thử lại lần cuối cho trang {current_page}...", "INFO")
                            self.click_page_number(current_page)
                            time.sleep(4.0)
                            retry_docs2 = self.extract_current_page_data(timeout=15, max_retries=1)
                            if retry_docs2:
                                docs = retry_docs2
                                self.log(f"[{section_name}] ✓ Đã nhận diện thành công trang {current_page}!", "SUCCESS")

                    if not docs:
                        self.log(f"[{section_name}] Đã quét hết tất cả các trang văn bản (kết thúc tại trang {current_page - 1}).", "INFO")
                        break

            self.log(f"[{section_name}] Trang {current_page}: Phát hiện {len(docs)} văn bản.")

            page_new = 0
            page_updated = 0
            page_skipped = 0

            for doc in docs:
                is_already = database.is_document_in_account(doc, username)
                res, _ = database.upsert_document(doc, account_used=username)
                if res == "NEW":
                    page_new += 1
                elif res == "UPDATED":
                    page_updated += 1
                elif res == "SKIPPED":
                    page_skipped += 1

                if is_already or res == "SKIPPED":
                    consecutive_account_duplicates += 1
                    total_account_duplicates += 1
                else:
                    consecutive_account_duplicates = 0

            sec_new += page_new
            sec_updated += page_updated
            sec_skipped += page_skipped
            sec_total += len(docs)

            self.log(f"[{section_name}] Trang {current_page} hoàn tất: +{page_new} mới, ~{page_updated} cập nhật, ={page_skipped} đã có. (Trùng tài khoản {username}: {total_account_duplicates}/{duplicate_threshold})")

            # Dừng crawl khi trùng dữ liệu cũ trên 50 dữ liệu đã có trong database với cùng tên tài khoản
            if total_account_duplicates >= duplicate_threshold or consecutive_account_duplicates >= duplicate_threshold:
                self.log(f"[{section_name}] Đã trùng {total_account_duplicates} văn bản cũ trong CSDL với cùng tài khoản '{username}' (đạt ngưỡng {duplicate_threshold}). Dừng quét mục này!", "SUCCESS")
                break

            # Khoảng nghỉ tự nhiên (human reading delay with jitter) mô phỏng người dùng đọc lướt bảng
            # trước khi bấm qua trang tiếp theo, ngăn chặn burst requests làm nghẽn máy chủ
            self.human_delay(1.2, 2.5)

            # Go to next page
            if not self.go_to_next_page(current_page=current_page):
                self.log(f"[{section_name}] Đã đến trang cuối cùng.", "INFO")
                break

            current_page += 1

        return sec_new, sec_updated, sec_skipped, sec_total

    def scrape_all(self, username, duplicate_threshold=50, max_pages=None, **kwargs):
        """
        Thực hiện quy trình cào chuyên biệt cho tài khoản đã đăng nhập:
        - Nhận diện đúng cấu hình quy trình theo tài khoản (ACCOUNT_WORKFLOWS).
        - Đối với leminhhoang.doi3.pv01: Giữ nguyên quy trình mặc định (navigate_to_documents).
        - Đối với vanthu, vanthu.pv01, vanthu.doi3.pv01, tranhoangdo.catp, nguyenhoangxinh.pv01:
          Thực hiện tuần tự từng mục, click các XPath điều hướng.
        - Mỗi mục quét và dừng lại khi trùng dữ liệu cũ trên 50 dữ liệu đã có trong CSDL cùng tên tài khoản.
        """
        stats = {
            "account": username,
            "new_count": 0,
            "updated_count": 0,
            "skipped_count": 0,
            "total_scraped": 0,
            "status": "SUCCESS",
            "message": ""
        }
        if max_pages is None:
            try:
                max_pages = int(self.settings.get("max_pages", 50))
            except Exception:
                max_pages = 50

        workflow = get_account_workflow(username)

        if workflow:
            self.log(f"Tài khoản '{username}' áp dụng quy trình quét chuyên biệt ({len(workflow)} mục):", "INFO")
            for sec_idx, sec in enumerate(workflow, 1):
                if self.check_abort():
                    stats["message"] = "Người dùng yêu cầu dừng"
                    break

                sec_name = sec.get("name", f"Mục {sec_idx}")
                self.log(f"--- BẮT ĐẦU MỤC [{sec_idx}/{len(workflow)}]: {sec_name} ---", "INFO")

                # Thực hiện các bước click XPath điều hướng (hỗ trợ thử lại tối đa 3 lần)
                nav_success = True
                steps = sec.get("steps", [])

                for attempt in range(1, 4):
                    if self.check_abort():
                        nav_success = False
                        break

                    nav_success = True
                    for step in steps:
                        if self.check_abort():
                            nav_success = False
                            break
                        desc = step.get("desc", "")
                        xpath = step.get("xpath", "")
                        step_ok = False

                        if "menu" in desc.lower():
                            step_ok = self.click_sidebar_menu(desc, fallback_xpath=xpath)
                        elif "tab" in desc.lower() or "nút" in desc.lower() or "tra cứu" in desc.lower() or "ban hành" in desc.lower():
                            step_ok = self.click_workflow_tab(desc, fallback_xpath=xpath)
                        else:
                            step_ok = self.click_element_robust(xpath, desc)

                        if not step_ok:
                            nav_success = False
                            self.log(f"Lần thử {attempt}: Chưa chuyển thành công bước '{desc}'.", "WARNING")
                            break

                    if nav_success:
                        break
                    else:
                        if attempt < 3:
                            self.log(f"Đang thử lại toàn bộ các bước mở mục '{sec_name}' (Lần {attempt + 1}/3)...", "INFO")
                            time.sleep(2)

                if not nav_success:
                    self.log(f"⚠️ BỎ QUA MỤC [{sec_name}] do không thể chuyển vào đúng Tab dữ liệu sau 3 lần thử (ngăn chặn cào sai hoặc thiếu dữ liệu).", "WARNING")
                    continue

                self.human_delay(1.0, 2.0)
                self.wait_for_table_loaded()

                # Tiến hành cào dữ liệu đến khi trùng dữ liệu cũ trên 50 dữ liệu đã có trong database với cùng tên tài khoản
                s_new, s_upd, s_skip, s_tot = self.scrape_section_pages(
                    username=username,
                    section_name=sec_name,
                    max_pages=max_pages,
                    duplicate_threshold=duplicate_threshold
                )

                stats["new_count"] += s_new
                stats["updated_count"] += s_upd
                stats["skipped_count"] += s_skip
                stats["total_scraped"] += s_tot

                self.log(f"--- KẾT THÚC MỤC [{sec_idx}/{len(workflow)}]: {sec_name} (+{s_new} mới, ~{s_upd} cập nhật, ={s_skip} đã có) ---", "SUCCESS")
        else:
            # Quy trình mặc định phù hợp (ví dụ tài khoản leminhhoang.doi3.pv01)
            self.navigate_to_documents()
            s_new, s_upd, s_skip, s_tot = self.scrape_section_pages(
                username=username,
                section_name="Văn bản đến",
                max_pages=max_pages,
                duplicate_threshold=duplicate_threshold
            )
            stats["new_count"] += s_new
            stats["updated_count"] += s_upd
            stats["skipped_count"] += s_skip
            stats["total_scraped"] += s_tot

        stats["message"] = f"Hoàn thành: {stats['new_count']} mới, {stats['updated_count']} cập nhật, {stats['skipped_count']} bỏ qua"
        return stats

    def scrape_single_account(self, username, password):
        """
        Full workflow for a single account:
        Login -> Check specific workflow for account -> Scrape each section -> Logout.
        """
        stats = {
            "account": username,
            "new_count": 0,
            "updated_count": 0,
            "skipped_count": 0,
            "total_scraped": 0,
            "status": "FAIL",
            "message": ""
        }

        self.log(f"========== BẮT ĐẦU QUÉT TÀI KHOẢN: {username} ==========")
        try:
            # Login
            if not self.login(username, password):
                stats["status"] = "FAIL"
                stats["message"] = "Đăng nhập thất bại"
                database.log_sync_history(username, "FAIL", 0, 0, 0, "Đăng nhập thất bại")
                database.update_account_status(username, "Đăng nhập thất bại")
                return stats

            # Gọi quy trình quét chuyên biệt
            stats = self.scrape_all(username=username, duplicate_threshold=50)
            stats["status"] = "SUCCESS"
            database.update_account_status(username, f"Thành công (+{stats['new_count']} mới)")
            database.log_sync_history(
                username, "SUCCESS",
                stats["new_count"], stats["updated_count"], stats["skipped_count"],
                stats["message"]
            )
            self.log(f"Tài khoản {username}: {stats['message']}", "SUCCESS")

            # Đăng xuất tài khoản sau khi đã lưu trữ xong dữ liệu
            self.logout(username)
            return stats

        except Exception as e:
            self.log(f"Lỗi khi quét tài khoản {username}: {e}", "ERROR")
            stats["status"] = "ERROR"
            stats["message"] = str(e)
            database.update_account_status(username, f"Lỗi: {e}")
            database.log_sync_history(username, "ERROR", stats["new_count"], stats["updated_count"], stats["skipped_count"], str(e))
            try:
                self.logout(username)
            except Exception:
                pass
        finally:
            # Ensure cookies and storage are cleared
            try:
                if self.driver:
                    self.driver.delete_all_cookies()
                    self.driver.execute_script("try { window.localStorage.clear(); window.sessionStorage.clear(); } catch(e){}")
            except Exception:
                pass

        return stats

    def run_multi_account_sync(self, selected_accounts=None):
        """
        Runs sync across multiple chosen accounts in exact order.
        After scraping and storing data from an account, logs out and logs into the next account.
        """
        if not selected_accounts:
            all_accs = database.get_all_accounts()
            selected_accounts = [a for a in all_accs if a["enabled"] == 1]

        if not selected_accounts:
            self.log("Không có tài khoản nào được chọn để quét.", "WARNING")
            return []

        self.log(f"Bắt đầu quy trình quét tuần tự cho {len(selected_accounts)} tài khoản...")
        summary_results = []

        try:
            self.init_driver()
            for idx, acc in enumerate(selected_accounts, 1):
                if self.check_abort():
                    self.log("Nhận được lệnh DỪNG. Ngắt tiến trình quét.", "WARNING")
                    break

                username = acc["username"]
                password = acc["password"]

                self.log("=" * 60)
                self.log(f"👉 [{idx}/{len(selected_accounts)}] TIẾN HÀNH QUÉT TÀI KHOẢN: {username}")
                self.log("=" * 60)

                res = self.scrape_single_account(username, password)
                summary_results.append(res)

                # Chuẩn bị đăng nhập tài khoản tiếp theo theo thứ tự
                if idx < len(selected_accounts) and not self.check_abort():
                    next_username = selected_accounts[idx]["username"]
                    self.log(f"Đã lưu trữ xong tài khoản [{username}]. Chuẩn bị đăng nhập tài khoản tiếp theo: [{next_username}]...")
                    self.human_delay(2.5, 4.0)
        finally:
            self.close()

        self.log("========== HOÀN THÀNH TẤT CẢ TÀI KHOẢN THEO THỨ TỰ ==========", "SUCCESS")
        return summary_results

