# -*- coding: utf-8 -*-
"""
Scheduler module for automatic daily synchronization.
Supports multiple daily run times (e.g. '07:30, 11:30, 17:00') or interval hours.
"""

import threading
import time
from datetime import datetime
import logging

import database
from scraper import VBDHScraper

logger = logging.getLogger("VBDH_Scheduler")


class SyncScheduler:
    def __init__(self, log_callback=None, sync_complete_callback=None):
        self.log_callback = log_callback
        self.sync_complete_callback = sync_complete_callback
        self.is_running = False
        self.worker_thread = None
        self.abort_event = threading.Event()
        self.last_run_minute = None
        self.current_scraper = None

    def log(self, message, level="INFO"):
        if self.log_callback:
            try:
                self.log_callback(message, level)
            except Exception:
                pass
        logger.info(f"[Scheduler] {message}")

    def start(self):
        """Start the background scheduler thread."""
        if self.is_running:
            return
        self.is_running = True
        self.abort_event.clear()
        self.worker_thread = threading.Thread(target=self._run_loop, daemon=True)
        self.worker_thread.start()
        self.log("Đã kích hoạt dịch vụ tự động lập lịch quét định kỳ hàng ngày.")

    def stop(self):
        """Stop scheduler."""
        self.is_running = False
        self.abort_event.set()
        if self.current_scraper:
            self.current_scraper.abort_event.set()
        self.log("Đã tạm dừng dịch vụ lập lịch quét tự động.")

    def trigger_immediate_sync(self, selected_accounts=None):
        """Manually trigger a sync in a separate thread."""
        if self.current_scraper is not None:
            self.log("Hiện đang có một tiến trình quét đang chạy. Vui lòng chờ hoàn tất hoặc bấm Dừng!", "WARNING")
            return False

        t = threading.Thread(target=self._execute_sync, args=(selected_accounts,), daemon=True)
        t.start()
        return True

    def _execute_sync(self, selected_accounts=None):
        """Execute the sync process."""
        self.abort_event.clear()
        settings = database.get_all_settings()
        self.current_scraper = VBDHScraper(
            settings=settings,
            log_callback=self.log_callback,
            abort_event=self.abort_event
        )

        try:
            self.log(">>> BẮT ĐẦU QUY TRÌNH ĐỒNG BỘ VĂN BẢN TỰ ĐỘNG <<<", "INFO")
            results = self.current_scraper.run_multi_account_sync(selected_accounts)
            self.log(">>> QUY TRÌNH ĐỒNG BỘ ĐÃ HOÀN TẤT <<<", "SUCCESS")
            if self.sync_complete_callback:
                try:
                    self.sync_complete_callback(results)
                except Exception:
                    pass
        except Exception as e:
            self.log(f"Lỗi trong quá trình quét: {e}", "ERROR")
        finally:
            self.current_scraper = None

    def _run_loop(self):
        """Loop checking schedule times every 20 seconds."""
        while self.is_running and not self.abort_event.is_set():
            try:
                settings = database.get_all_settings()
                enabled = str(settings.get("auto_sync_enabled", "false")).lower() in ["true", "1", "yes"]

                if enabled:
                    now = datetime.now()
                    current_hhmm = now.strftime("%H:%M")
                    current_minute_tag = now.strftime("%Y-%m-%d %H:%M")

                    schedule_times_str = settings.get("auto_sync_time", "07:30,11:30,17:00")
                    schedule_times = [t.strip() for t in schedule_times_str.split(",") if t.strip()]

                    if current_hhmm in schedule_times and self.last_run_minute != current_minute_tag:
                        if self.current_scraper is None:
                            self.last_run_minute = current_minute_tag
                            self.log(f"Đến khung giờ quét định kỳ ({current_hhmm}), tự động khởi động tiến trình quét...")
                            self._execute_sync()
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")

            time.sleep(20)

