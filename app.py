"""Website Uptime Monitor: Flask REST API + dashboard.

Run:  python app.py      then open http://127.0.0.1:5000
Env:  DB_PATH (default monitor.db), CHECK_INTERVAL seconds (default 60)
"""
import hmac
import os
import sqlite3
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, render_template, request

from monitor import db
from monitor.checker import check_url
from monitor.scheduler import MonitorThread, check_all


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def create_app(db_path=None, interval=None, start_scheduler=True, checker=check_url):
    app = Flask(__name__)
    db_path = db_path or os.environ.get("DB_PATH", "monitor.db")
    interval = interval or int(os.environ.get("CHECK_INTERVAL", "60"))
    db.init_db(db_path)

    auth_user = os.environ.get("AUTH_USERNAME")
    auth_pass = os.environ.get("AUTH_PASSWORD")

    @app.before_request
    def require_login():
        if not auth_user or not auth_pass:
            return None  # auth disabled (local use, tests)
        if request.path == "/healthz":
            return None
        creds = request.authorization
        if (
            creds
            and hmac.compare_digest(creds.username or "", auth_user)
            and hmac.compare_digest(creds.password or "", auth_pass)
        ):
            return None
        return Response(
            "Login required", 401, {"WWW-Authenticate": 'Basic realm="Site Monitor"'}
        )

    @app.get("/healthz")
    def healthz():
        return "ok"

    if start_scheduler:
        MonitorThread(db_path, interval, checker).start()

    @app.get("/")
    def dashboard():
        return render_template("dashboard.html", interval=interval)

    @app.get("/api/sites")
    def api_list_sites():
        sites = db.list_sites(db_path)
        for site in sites:
            site.update(db.stats(db_path, site["id"]))
        return jsonify(sites)

    @app.post("/api/sites")
    def api_add_site():
        payload = request.get_json(silent=True) or {}
        name = str(payload.get("name", "")).strip()
        url = str(payload.get("url", "")).strip()
        if not name or len(name) > 100:
            return jsonify(error="'name' is required (max 100 characters)"), 400
        if not valid_url(url):
            return jsonify(error="'url' must start with http:// or https://"), 400
        try:
            site_id = db.add_site(db_path, name, url)
        except sqlite3.IntegrityError:
            return jsonify(error="This URL is already being monitored"), 409
        db.record_check(db_path, site_id, checker(url))  # first check immediately
        return jsonify(db.get_site(db_path, site_id)), 201

    @app.delete("/api/sites/<int:site_id>")
    def api_delete_site(site_id):
        if not db.delete_site(db_path, site_id):
            return jsonify(error="Site not found"), 404
        return "", 204

    @app.get("/api/sites/<int:site_id>/history")
    def api_history(site_id):
        if not db.get_site(db_path, site_id):
            return jsonify(error="Site not found"), 404
        limit = min(max(request.args.get("limit", 50, type=int), 1), 500)
        return jsonify(db.history(db_path, site_id, limit))

    @app.post("/api/check-now")
    def api_check_now():
        results = check_all(db_path, checker)
        return jsonify(checked=len(results))

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
