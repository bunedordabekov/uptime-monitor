"""Uptime Monitor REST API (Flask)."""
import logging
import os
from urllib.parse import urlparse

from flask import Flask, jsonify, request

from app import db
from app.checker import check_url, save_check

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("uptime.api")


def validate_target(data):
    """Енгізілген деректерді тексереді, қате мәтінін немесе None қайтарады."""
    if not isinstance(data, dict):
        return "JSON body required"
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    if not name or len(name) > 100:
        return "name is required (1-100 chars)"
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return "url must start with http:// or https://"
    if len(url) > 500:
        return "url is too long"
    return None


def uptime_percent(checks):
    """Тексерулер тізімі бойынша қолжетімділік пайызы."""
    if not checks:
        return None
    up = sum(1 for c in checks if c["is_up"])
    return round(up * 100.0 / len(checks), 2)


def avg_latency(checks):
    values = [c["latency_ms"] for c in checks if c["latency_ms"] is not None]
    return round(sum(values) / len(values), 1) if values else None


def create_app():
    app = Flask(__name__)
    db.init_db()

    @app.get("/health")
    def health():
        try:
            db.ping()
            return jsonify(status="ok", db="up"), 200
        except Exception as exc:  # noqa: BLE001
            log.error("health check failed: %s", exc)
            return jsonify(status="error", db="down"), 503

    @app.get("/targets")
    def list_targets():
        return jsonify(db.query("SELECT id, name, url FROM targets ORDER BY id"))

    @app.post("/targets")
    def create_target():
        data = request.get_json(silent=True)
        error = validate_target(data)
        if error:
            return jsonify(error=error), 400
        url = data["url"].strip()
        if db.query("SELECT id FROM targets WHERE url = %s", (url,), fetch="one"):
            return jsonify(error="target with this url already exists"), 409
        new_id = db.insert("INSERT INTO targets (name, url) VALUES (%s, %s)",
                           (data["name"].strip(), url))
        log.info("target created id=%s url=%s", new_id, url)
        return jsonify(id=new_id, name=data["name"].strip(), url=url), 201

    @app.get("/targets/<int:target_id>")
    def get_target(target_id):
        row = db.query("SELECT id, name, url FROM targets WHERE id = %s",
                       (target_id,), fetch="one")
        if not row:
            return jsonify(error="not found"), 404
        return jsonify(row)

    @app.delete("/targets/<int:target_id>")
    def delete_target(target_id):
        deleted = db.query("DELETE FROM targets WHERE id = %s", (target_id,), fetch=None)
        if not deleted:
            return jsonify(error="not found"), 404
        log.info("target deleted id=%s", target_id)
        return "", 204

    @app.post("/targets/<int:target_id>/check")
    def check_now(target_id):
        row = db.query("SELECT id, url FROM targets WHERE id = %s",
                       (target_id,), fetch="one")
        if not row:
            return jsonify(error="not found"), 404
        result = check_url(row["url"], float(os.getenv("REQUEST_TIMEOUT", "5")))
        save_check(target_id, result)
        return jsonify(target_id=target_id, **result)

    @app.get("/targets/<int:target_id>/checks")
    def list_checks(target_id):
        limit = min(request.args.get("limit", 20, type=int), 500)
        rows = db.query(
            "SELECT status_code, latency_ms, is_up, error, checked_at FROM checks "
            "WHERE target_id = %s ORDER BY id DESC LIMIT %s", (target_id, limit))
        for r in rows:
            r["is_up"] = bool(r["is_up"])
            r["checked_at"] = str(r["checked_at"])
        return jsonify(rows)

    @app.get("/stats")
    def stats():
        result = []
        for t in db.query("SELECT id, name, url FROM targets ORDER BY id"):
            checks = db.query("SELECT is_up, latency_ms FROM checks WHERE target_id = %s",
                              (t["id"],))
            result.append({
                "id": t["id"], "name": t["name"], "url": t["url"],
                "checks": len(checks),
                "uptime_percent": uptime_percent(checks),
                "avg_latency_ms": avg_latency(checks),
            })
        return jsonify(result)

    return app


app = create_app() if os.getenv("UPTIME_SKIP_AUTOAPP") != "1" else None
