import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app  # noqa: E402
from monitor import db  # noqa: E402


class FakeChecker:
    """Replaces real HTTP calls so tests are fast and offline."""

    def __init__(self):
        self.up = True

    def __call__(self, url):
        if self.up:
            return {"status_code": 200, "response_ms": 120.0, "is_up": True, "error": None}
        return {"status_code": 500, "response_ms": 90.0, "is_up": False, "error": "HTTP 500"}


@pytest.fixture()
def setup(tmp_path):
    path = str(tmp_path / "test.db")
    checker = FakeChecker()
    app = create_app(db_path=path, start_scheduler=False, checker=checker)
    return app.test_client(), path, checker


def add(client, name="Site", url="https://example.com"):
    return client.post("/api/sites", json={"name": name, "url": url})


def test_add_site_runs_first_check(setup):
    client, path, _ = setup
    resp = add(client)
    assert resp.status_code == 201
    site_id = resp.get_json()["id"]
    assert len(db.history(path, site_id)) == 1


def test_rejects_invalid_url(setup):
    client, _, _ = setup
    assert add(client, url="ftp://example.com").status_code == 400
    assert add(client, url="not a url").status_code == 400


def test_rejects_duplicate_url(setup):
    client, _, _ = setup
    assert add(client).status_code == 201
    assert add(client, name="Again").status_code == 409


def test_uptime_calculation(setup):
    client, path, checker = setup
    add(client)                       # 1 up
    client.post("/api/check-now")     # 2 up
    checker.up = False
    client.post("/api/check-now")     # 1 down
    client.post("/api/check-now")     # 1 down
    sites = client.get("/api/sites").get_json()
    assert sites[0]["checks_24h"] == 4
    assert sites[0]["uptime_pct"] == 50.0
    assert sites[0]["last"]["is_up"] == 0


def test_history_endpoint(setup):
    client, _, _ = setup
    site_id = add(client).get_json()["id"]
    client.post("/api/check-now")
    rows = client.get(f"/api/sites/{site_id}/history").get_json()
    assert len(rows) == 2
    assert client.get("/api/sites/999/history").status_code == 404


def test_delete_cascades_checks(setup):
    client, path, _ = setup
    site_id = add(client).get_json()["id"]
    assert client.delete(f"/api/sites/{site_id}").status_code == 204
    assert client.delete(f"/api/sites/{site_id}").status_code == 404
    assert db.history(path, site_id) == []


def test_dashboard_page_loads(setup):
    client, _, _ = setup
    assert client.get("/").status_code == 200
