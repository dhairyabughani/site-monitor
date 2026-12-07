"""Background scheduler that checks every site on a fixed interval."""
import threading
from concurrent.futures import ThreadPoolExecutor

from . import db
from .checker import check_url


def check_all(db_path, checker=check_url, max_workers=8):
    """Check all sites in parallel, store results, return {site_id: result}."""
    sites = db.list_sites(db_path)
    if not sites:
        return {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(pool.map(lambda s: checker(s["url"]), sites))
    out = {}
    for site, result in zip(sites, results):
        db.record_check(db_path, site["id"], result)
        out[site["id"]] = result
    return out


class MonitorThread(threading.Thread):
    def __init__(self, db_path, interval_seconds, checker=check_url):
        super().__init__(daemon=True, name="monitor-thread")
        self.db_path = db_path
        self.interval = interval_seconds
        self.checker = checker
        self._stop_event = threading.Event()

    def run(self):
        while not self._stop_event.is_set():
            try:
                check_all(self.db_path, self.checker)
            except Exception as exc:  # keep the monitor alive on unexpected errors
                print(f"[monitor] check cycle failed: {exc}")
            self._stop_event.wait(self.interval)

    def stop(self):
        self._stop_event.set()
