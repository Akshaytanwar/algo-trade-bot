"""
CoinDCX Web Dashboard — Flask backend.
Run:  python main.py
Opens http://localhost:5000 automatically.
"""

# ── Auto-install dependencies ─────────────────────────────────────────────────
import sys, os, subprocess

_PKGS = {"flask":"flask>=2.3.0","requests":"requests>=2.28.0",
         "pandas":"pandas>=1.5.0","numpy":"numpy>=1.23.0",
         "ta":"ta>=0.10.2","dotenv":"python-dotenv>=1.0.0"}

def _need(mod):
    try: __import__(mod); return False
    except ImportError: return True

missing = [pkg for mod,pkg in _PKGS.items() if _need(mod)]
if missing:
    print(f"Installing: {', '.join(missing)}")
    subprocess.check_call([sys.executable,"-m","pip","install","-q"]+missing)
    print("Restart required after install."); sys.exit(0)

# ── Normal imports ────────────────────────────────────────────────────────────
import json, threading, time, logging, webbrowser
from datetime import datetime
from flask import Flask, jsonify, render_template, request

import config as cfg
from scanner import Scanner

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

# ── Global state (thread-safe) ────────────────────────────────────────────────
_lock    = threading.Lock()
_state   = {
    "status":     "scanning",   # "scanning" | "ok" | "error"
    "data":       None,
    "last_scan":  None,
    "progress":   {"current": 0, "total": 0, "coin": ""},
    "error":      None,
}

# ── Flask app ─────────────────────────────────────────────────────────────────
app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["JSON_SORT_KEYS"] = False

scanner = Scanner(cfg)

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    with _lock:
        s = _state.copy()
    return jsonify({
        "status":    s["status"],
        "last_scan": s["last_scan"],
        "progress":  s["progress"],
        "error":     s["error"],
    })


@app.route("/api/data")
def api_data():
    """Return cached scan results immediately (no new scan)."""
    with _lock:
        data   = _state["data"]
        status = _state["status"]
    if data is None:
        return jsonify({"status": status, "coins": [], "total_scanned": 0,
                        "signals_found": 0, "strong_signals": 0,
                        "avoid_list": [], "scan_time": "--:--:--",
                        "next_scan": "--:--:--"})
    return jsonify(data)


@app.route("/api/scan")
def api_scan():
    """Trigger a new background scan; return current cached data immediately."""
    _kick_scan()
    return api_data()


@app.route("/api/prices")
def api_prices():
    """Live ticker prices — fast, no candle data. Called every second by frontend."""
    with _lock:
        data = _state["data"]
    if not data:
        return jsonify({"prices": {}, "ts": int(time.time() * 1000)})

    wanted = {f"{c['symbol']}{c['market']}" for c in data.get("coins", [])}

    try:
        tick = scanner.fresh_ticker()
    except Exception:
        tick = {}

    prices = {}
    for key, t in tick.items():
        if key in wanted:
            try:
                prices[key] = {
                    "p": float(t.get("last_price") or 0),
                    "c": float(t.get("change_24_hour") or 0),
                }
            except Exception:
                pass

    return jsonify({"prices": prices, "ts": int(time.time() * 1000)})


@app.route("/api/force_scan")
def api_force_scan():
    """
    Run a fresh scan synchronously and return results.
    Used by the frontend 'Refresh Now' button.
    Can take 60-120 s — frontend should show spinner.
    """
    _do_scan()
    return api_data()


# ── Background scanner ────────────────────────────────────────────────────────

_scan_thread: threading.Thread = None
_scan_pending = threading.Event()


def _kick_scan():
    """Signal the background thread to start a scan soon."""
    _scan_pending.set()


def _do_scan():
    """Run one scan cycle (called from background thread or force_scan route)."""
    def progress(cur, tot, name):
        with _lock:
            _state["progress"] = {"current": cur, "total": tot, "coin": name}

    with _lock:
        _state["status"]   = "scanning"
        _state["error"]    = None

    log.info("Scan started …")
    try:
        result = scanner.scan(cfg, progress_cb=progress)
        with _lock:
            _state["data"]      = result
            _state["status"]    = "ok"
            _state["last_scan"] = datetime.now().strftime("%H:%M:%S")
            _state["progress"]  = {"current": 0, "total": 0, "coin": ""}
        log.info("Scan done — %d coins, %d signals",
                 result.get("total_scanned",0), result.get("signals_found",0))
    except Exception as e:
        log.error("Scan error: %s", e, exc_info=True)
        with _lock:
            _state["status"] = "error"
            _state["error"]  = str(e)


def _background_loop():
    interval = getattr(cfg, "SCAN_INTERVAL_MINUTES", 5) * 60
    while True:
        _scan_pending.wait(timeout=interval)  # sleep until kicked or timeout
        _scan_pending.clear()
        _do_scan()


# ── Startup ───────────────────────────────────────────────────────────────────

def main():
    global _scan_thread

    print("\n" + "="*55)
    print("  CoinDCX Web Signal Scanner")
    print("="*55)
    print(f"  Markets  : USDT + INR")
    print(f"  Min vol  : USDT {cfg.MIN_VOLUME_USDT:,}  |  INR {cfg.MIN_VOLUME_INR:,}")
    print(f"  Change   : {cfg.MIN_24H_CHANGE}% – {cfg.MAX_24H_CHANGE}%")
    print(f"  Dashboard: http://localhost:{cfg.FLASK_PORT}")
    print("="*55)
    routes = sorted(str(r) for r in app.url_map.iter_rules())
    print("  Routes   : " + ", ".join(routes))
    print("="*55 + "\n")

    # Start background scanner
    _scan_thread = threading.Thread(target=_background_loop, daemon=True)
    _scan_thread.start()

    # Kick off first scan immediately
    _kick_scan()

    # Open browser after a short delay (let Flask start first)
    def _open_browser():
        time.sleep(1.5)
        webbrowser.open(f"http://localhost:{cfg.FLASK_PORT}")

    threading.Thread(target=_open_browser, daemon=True).start()

    # Run Flask (blocking)
    app.run(
        host  = cfg.FLASK_HOST,
        port  = cfg.FLASK_PORT,
        debug = False,
        use_reloader = False,
    )


if __name__ == "__main__":
    main()
