"""HTTP-ресурстарды мерзімді тексеретін фондық сервис (checker)."""
import logging
import os
import signal
import time

import requests

from app import db

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("uptime.checker")

_running = True


def check_url(url, timeout=5.0):
    """Бір URL-ды тексереді: жауап коды, кідіріс (мс), қолжетімділік."""
    start = time.perf_counter()
    try:
        resp = requests.get(url, timeout=timeout, allow_redirects=True)
        latency = round((time.perf_counter() - start) * 1000, 1)
        return {
            "status_code": resp.status_code,
            "latency_ms": latency,
            "is_up": resp.status_code < 400,
            "error": None,
        }
    except requests.RequestException as exc:
        return {
            "status_code": None,
            "latency_ms": None,
            "is_up": False,
            "error": type(exc).__name__,
        }


def save_check(target_id, result):
    return db.insert(
        "INSERT INTO checks (target_id, status_code, latency_ms, is_up, error) "
        "VALUES (%s, %s, %s, %s, %s)",
        (target_id, result["status_code"], result["latency_ms"],
         result["is_up"], result["error"]),
    )


def run_once(timeout=5.0):
    """Барлық ресурсты бір рет тексеріп, нәтижені ДҚ-ға жазады."""
    targets = db.query("SELECT id, name, url FROM targets ORDER BY id")
    for t in targets:
        result = check_url(t["url"], timeout)
        save_check(t["id"], result)
        if result["is_up"]:
            log.info("UP   %s %s code=%s latency=%sms", t["name"], t["url"],
                     result["status_code"], result["latency_ms"])
        else:
            log.warning("DOWN %s %s code=%s error=%s", t["name"], t["url"],
                        result["status_code"], result["error"])
    return len(targets)


def _stop(signum, _frame):
    global _running
    log.info("signal %s received, stopping checker", signum)
    _running = False


def main():
    interval = int(os.getenv("CHECK_INTERVAL", "30"))
    timeout = float(os.getenv("REQUEST_TIMEOUT", "5"))
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    db.init_db()
    log.info("checker started: interval=%ss timeout=%ss", interval, timeout)
    while _running:
        try:
            n = run_once(timeout)
            log.info("cycle finished: %d targets checked", n)
        except Exception as exc:  # noqa: BLE001
            log.error("cycle failed: %s", exc)
        for _ in range(interval):
            if not _running:
                break
            time.sleep(1)


if __name__ == "__main__":
    main()
