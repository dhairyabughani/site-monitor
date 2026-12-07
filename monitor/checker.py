"""HTTP health check for a single URL."""
import time

import requests

HEADERS = {"User-Agent": "SiteMonitor/1.0 (educational project)"}


def check_url(url, timeout=8):
    """Return {'status_code', 'response_ms', 'is_up', 'error'}.

    A site counts as UP when it answers with a status code below 400.
    """
    start = time.perf_counter()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "status_code": resp.status_code,
            "response_ms": round(elapsed_ms, 1),
            "is_up": resp.status_code < 400,
            "error": None if resp.status_code < 400 else f"HTTP {resp.status_code}",
        }
    except requests.RequestException as exc:
        return {
            "status_code": None,
            "response_ms": None,
            "is_up": False,
            "error": type(exc).__name__,
        }
