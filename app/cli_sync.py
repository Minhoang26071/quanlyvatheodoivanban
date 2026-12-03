# -*- coding: utf-8 -*-
"""
CLI runner for automated or headless synchronization via Windows Task Scheduler.
Quản lý và theo dõi văn bản - Lê Minh Hoàng
Usage:
    python cli_sync.py                      (Sync all enabled accounts)
    python cli_sync.py --account leminhhoang.doi3.pv01
    python cli_sync.py --export-excel backup.xlsx
"""

import sys
import os
import argparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database
from scraper import VBDHScraper
import excel_exporter


def main():
    parser = argparse.ArgumentParser(description="VBDH Sync CLI for offline intranet environment")
    parser.add_argument("--account", help="Specific account username to sync")
    parser.add_argument("--headless", action="store_true", default=True, help="Run Edge in headless mode")
    parser.add_argument("--export-excel", help="Filepath to export current database to Excel")

    args = parser.parse_args()

    database.init_db()

    if args.export_excel:
        docs, _ = database.search_documents(limit=100000)
        excel_exporter.export_documents_to_excel(docs, args.export_excel)
        print(f"Đã xuất {len(docs)} văn bản ra {args.export_excel}")
        return

    settings = database.get_all_settings()
    settings["headless"] = "true" if args.headless else "false"

    if args.account:
        all_accs = database.get_all_accounts()
        target = [a for a in all_accs if a["username"] == args.account]
        if not target:
            print(f"Không tìm thấy tài khoản {args.account} trong hệ thống!")
            sys.exit(1)
        selected_accounts = target
    else:
        all_accs = database.get_all_accounts()
        selected_accounts = [a for a in all_accs if a.get("enabled", 1) == 1]

    print(f"Bắt đầu đồng bộ cho {len(selected_accounts)} tài khoản...")
    scraper_inst = VBDHScraper(settings=settings, log_callback=lambda msg, lvl="INFO": print(f"[{lvl}] {msg}"))
    results = scraper_inst.run_multi_account_sync(selected_accounts)
    print("\nKết quả tổng hợp:")
    for r in results:
        print(f" - {r['account']}: {r['status']} | Mới: {r['new_count']} | Cập nhật: {r['updated_count']} | Đã có: {r['skipped_count']}")


if __name__ == "__main__":
    main()

