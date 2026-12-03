# -*- coding: utf-8 -*-
"""
Script đồng bộ dữ liệu đã lưu trữ từ phần mềm `congbaochinhphu` (data/congbao.db)
vào kho Văn bản QPPL của `quanlytheodoivanban` (data/lexmaster_data/legal_docs.db).
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT_DIR, "app")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from lexmaster_backend.congbao_importer import DEFAULT_CONGBAO_DB, import_congbao_to_qppl


if __name__ == "__main__":
    res = import_congbao_to_qppl(DEFAULT_CONGBAO_DB)
    print("=== KET QUA DONG BO CONG BAO -> VAN BAN QPPL ===")
    for k, v in res.items():
        print(f"  {k}: {v}")
