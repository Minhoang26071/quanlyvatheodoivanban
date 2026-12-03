# -*- coding: utf-8 -*-
"""
Điểm khởi động chính: Quản lý và theo dõi văn bản - Lê Minh Hoàng
Hỗ trợ tham số dòng lệnh:
  python main.py --web            -> Khởi chạy Web App
  python main.py --desktop        -> Khởi chạy Desktop App (mặc định)
  python main.py --tab <tab_key>  -> Khởi chạy Desktop App và mở thẳng vào tab chỉ định (ví dụ: --tab tracuu_luat)
  python main.py --lexmaster      -> Khởi chạy trực tiếp Cửa sổ Ứng dụng Tra cứu Luật (LexMaster Pro)
  python main.py --all            -> Khởi chạy cả hai phiên bản đồng thời
"""

import sys
import os
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
import threading
import time
import json
import socket
import subprocess
import webbrowser
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database
database.init_db()

DEFAULT_PORT = 5000


def _is_this_app_running(port: int = DEFAULT_PORT) -> bool:
    """Xác minh đúng máy chủ Web của 'Quản lý và theo dõi văn bản' đang chạy trên cổng này."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.8) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8", "ignore"))
                if isinstance(data, dict) and data.get("app") == "quanlytheodoivanban":
                    return True
    except Exception:
        pass
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/lan-info", timeout=0.8) as r_lan:
            lan_data = json.loads(r_lan.read().decode("utf-8", "ignore"))
            if not (isinstance(lan_data, dict) and "ip" in lan_data and "port" in lan_data):
                return False
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=0.8) as r_home:
            html = r_home.read(4096).decode("utf-8", "ignore")
            return "Quản lý và theo dõi văn bản - Lê Minh Hoàng" in html
    except Exception:
        return False


def _is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def find_target_port(preferred_port: int = DEFAULT_PORT) -> tuple[int, bool]:
    """Trả về (port, already_running_same_app) trong dải 5000..5009."""
    for p in range(preferred_port, preferred_port + 10):
        if _is_this_app_running(p):
            return p, True
        if _is_port_free(p):
            return p, False
    return preferred_port, False


def start_web(open_browser=True, default_path="/"):
    port, already_up = find_target_port(DEFAULT_PORT)
    if already_up:
        if open_browser:
            path = default_path if default_path.startswith("/") else f"/{default_path}"
            webbrowser.open(f"http://localhost:{port}{path}")
        return
    import app_web
    app_web.run_web_server(port=port, open_browser=open_browser)


def start_desktop(initial_tab=None):
    import app_desktop
    app_desktop.run_desktop_app(initial_tab=initial_tab)


def is_server_running(url="http://127.0.0.1:5000/lexmaster/"):
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        port = parsed.port or DEFAULT_PORT
        if not _is_this_app_running(port):
            return False
        with urllib.request.urlopen(url, timeout=0.8) as response:
            return response.status == 200
    except Exception:
        return False


def open_lexmaster_app_window():
    """Mở cửa sổ Desktop App Mode chuẩn gốc cho phần mềm Tra cứu Luật (LexMaster Pro)."""
    port, already_up = find_target_port(DEFAULT_PORT)
    url = f"http://127.0.0.1:{port}/lexmaster/"

    # 1. Kiểm tra xem máy chủ web đã chạy chưa, nếu chưa thì chạy nền
    if not already_up:
        import app_web
        t = threading.Thread(target=lambda: app_web.run_web_server(port=port, open_browser=False), daemon=True)
        t.start()
        # Chờ tối đa 8 giây cho máy chủ khởi động
        start_t = time.time()
        while time.time() - start_t < 8:
            if _is_this_app_running(port):
                break
            time.sleep(0.2)

    # 2. Mở trình duyệt ở chế độ App Window độc lập (Edge / Chrome)
    candidate_browsers = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    for b_path in candidate_browsers:
        if os.path.exists(b_path):
            try:
                subprocess.Popen([
                    b_path,
                    f"--app={url}",
                    "--window-size=1440,920",
                    "--window-position=40,40"
                ])
                return
            except Exception:
                pass
    webbrowser.open(url)

def main():
    args = sys.argv[1:]
    initial_tab = None
    if "--tab" in args:
        idx = args.index("--tab")
        if idx + 1 < len(args):
            initial_tab = args[idx + 1]

    if "--lexmaster" in args or "--luat" in args:
        open_lexmaster_app_window()
        # Nếu web server chạy trong thread daemon, cần giữ process sống
        while True:
            time.sleep(1)
    elif "--web" in args:
        start_web(open_browser=("--no-browser" not in args))
    elif "--all" in args:
        t = threading.Thread(target=lambda: start_web(open_browser=("--no-browser" not in args)), daemon=True)
        t.start()
        start_desktop(initial_tab=initial_tab)
    else:
        start_desktop(initial_tab=initial_tab)

if __name__ == "__main__":
    main()
