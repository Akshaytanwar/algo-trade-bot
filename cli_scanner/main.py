"""
CoinDCX Signal Scanner — Entry Point
Run with:  python main.py
           python -X utf8 main.py   (recommended on Windows)
"""

# ── UTF-8 setup — must be first ───────────────────────────────────────────────
import sys, os

os.environ.setdefault("PYTHONUTF8", "1")
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass

# ── Auto-install requirements ─────────────────────────────────────────────────
import subprocess

_PKGS = {
    "requests":  "requests>=2.28.0",
    "pandas":    "pandas>=1.5.0",
    "numpy":     "numpy>=1.23.0",
    "ta":        "ta>=0.10.2",
    "colorama":  "colorama>=0.4.6",
    "plotext":   "plotext>=5.2.8",
    "schedule":  "schedule>=1.2.0",
    "dotenv":    "python-dotenv>=1.0.0",
}

def _bootstrap():
    missing = [pkg for mod, pkg in _PKGS.items() if _missing(mod)]
    if missing:
        print(f"Installing: {', '.join(missing)} …")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q"] + missing)
        print("Done — restarting …\n")
        os.execv(sys.executable, [sys.executable] + sys.argv)

def _missing(mod: str) -> bool:
    try:
        __import__(mod)
        return False
    except ImportError:
        return True

_bootstrap()

# ── Imports (safe after bootstrap) ───────────────────────────────────────────
import json
import logging
import time
from datetime import datetime

import schedule
from colorama import Fore, Style, init as _cinit
_cinit(autoreset=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as cfg
from scanner import CoinDCXScanner
from display import Dashboard

# ── Logging (file only — keeps terminal clean) ────────────────────────────────
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    handlers=[logging.FileHandler("bot.log", encoding="utf-8")],
)

# ── Signal history ────────────────────────────────────────────────────────────
_history: list[dict] = []

def _load_history():
    global _history
    try:
        if os.path.exists(cfg.SIGNAL_HISTORY_FILE):
            with open(cfg.SIGNAL_HISTORY_FILE, "r", encoding="utf-8") as f:
                _history = json.load(f)
    except Exception:
        _history = []

def _save_history():
    try:
        with open(cfg.SIGNAL_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(_history[-cfg.MAX_HISTORY_SIGNALS:], f, indent=2, default=str)
    except Exception:
        pass

# ── Outcome tracking ──────────────────────────────────────────────────────────

def _check_outcomes(scanner: CoinDCXScanner, board: Dashboard):
    ticker = scanner.get_ticker()
    updated = False

    for entry in _history:
        if entry.get("outcome"):
            continue
        tk    = ticker.get(entry.get("market_name", ""), {})
        setup = entry.get("trade_setup", {})
        if not tk or not setup:
            continue
        try:
            price = float(tk.get("last_price") or 0)
            sl    = setup.get("sl", 0)
            tp1   = setup.get("tp1", float("inf"))
            tp2   = setup.get("tp2", float("inf"))
            tp3   = setup.get("tp3", float("inf"))
            coin  = entry.get("coin", "?")

            if price <= sl:
                entry.update(outcome="SL", exit_price=price, exit_time=datetime.now().isoformat())
                board.print_alert(f"STOP LOSS HIT: {coin} @ {price:.6g} | Loss: {setup.get('max_loss',0):.2f}", "SL")
                updated = True
            elif price >= tp3:
                entry.update(outcome="TP3", exit_price=price, exit_time=datetime.now().isoformat())
                board.print_alert(f"🎉 TP3 HIT: {coin} @ {price:.6g}", "TP")
                updated = True
            elif price >= tp2 and entry.get("max_tp_hit") not in ("TP3",):
                entry["max_tp_hit"] = "TP2"
                board.print_alert(f"TP2 HIT: {coin} @ {price:.6g}", "TP")
                updated = True
            elif price >= tp1 and entry.get("max_tp_hit") not in ("TP2","TP3"):
                entry["max_tp_hit"] = "TP1"
                board.print_alert(f"TP1 HIT: {coin} @ {price:.6g}", "TP")
                updated = True
        except (ValueError, TypeError):
            pass

    if updated:
        _save_history()

# ── Main scan cycle ───────────────────────────────────────────────────────────

def run_scan(scanner: CoinDCXScanner, board: Dashboard):
    print(f"\n{Fore.CYAN}  ⟳ Scan at {datetime.now().strftime('%H:%M:%S')} …{Style.RESET_ALL}")

    try:
        results = scanner.scan(cfg)
    except KeyboardInterrupt:
        raise
    except Exception as e:
        logging.error("Scan error: %s", e, exc_info=True)
        print(f"{Fore.RED}  Scan error: {e}{Style.RESET_ALL}")
        return

    if not results:
        print(f"{Fore.YELLOW}  No results — check network / API / filters.{Style.RESET_ALL}")
        return

    # Track outcomes for open signals
    _check_outcomes(scanner, board)

    # Track new BUY signals
    open_coins = {h["coin"] for h in _history if not h.get("outcome")}
    new_buys   = [
        s for s in results
        if s["action"] == "BUY"
        and s["confidence"] >= cfg.MIN_CONFIDENCE_SCORE
        and s["coin"] not in open_coins
    ]
    for sig in new_buys:
        _history.append({
            "coin":        sig["coin"],
            "market_name": sig.get("market_name", ""),
            "signal_time": datetime.now().isoformat(),
            "entry_price": sig.get("current_price"),
            "confidence":  sig.get("confidence"),
            "trade_setup": sig.get("trade_setup", {}),
            "outcome":     None,
            "max_tp_hit":  None,
        })
        board.print_alert(
            f"NEW SIGNAL: {sig['signal']} {sig['coin']} @ {sig['current_price']:.6g} "
            f"| Conf: {sig['confidence']}% | SL: {sig.get('trade_setup',{}).get('sl',0):.6g}",
            "BUY",
        )
    _save_history()

    # Volume spike alerts (neutral coins not already in buy list)
    for sig in results:
        if sig.get("vol_ratio_15m", 1) >= 2.5 and sig["action"] not in ("BUY",) and sig["change_24h"] < cfg.MAX_24H_CHANGE:
            board.print_alert(f"VOLUME SPIKE: {sig['coin']} ({sig['vol_ratio_15m']:.1f}x avg)", "VOLUME")

    # Filter for display (include avoids for the AVOID section)
    display = [
        s for s in results
        if s.get("confidence", 0) >= cfg.MIN_CONFIDENCE_SCORE
        or s["action"] == "AVOID"
    ]

    next_secs = cfg.SCAN_INTERVAL_MINUTES * 60
    board.render(display, _history, next_secs)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    print(f"\n{Fore.CYAN}{'═' * 62}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}  CoinDCX Signal Scanner  —  Starting{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'═' * 62}{Style.RESET_ALL}")
    print(f"  USDT markets  : {'✓' if cfg.SCAN_USDT_MARKETS else '✗'}")
    print(f"  INR  markets  : {'✓' if cfg.SCAN_INR_MARKETS  else '✗'}")
    print(f"  Min vol USDT  : {cfg.MIN_VOLUME_USDT:,}")
    print(f"  Min vol INR   : {cfg.MIN_VOLUME_INR:,}")
    print(f"  Change filter : {cfg.MIN_24H_CHANGE}% – {cfg.MAX_24H_CHANGE}%")
    print(f"  Confidence    : ≥{cfg.MIN_CONFIDENCE_SCORE}%")
    print(f"  Investment    : {cfg.INVESTMENT_AMOUNT} (USDT/INR)")
    print()

    _load_history()
    scanner = CoinDCXScanner(cfg)
    board   = Dashboard(cfg)

    board.print_loading("Connecting to CoinDCX …")
    run_scan(scanner, board)

    schedule.every(cfg.SCAN_INTERVAL_MINUTES).minutes.do(run_scan, scanner, board)
    print(f"\n{Fore.CYAN}  Auto-refresh every {cfg.SCAN_INTERVAL_MINUTES} min.  Ctrl+C to stop.{Style.RESET_ALL}\n")

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}  Stopped. Saving history … bye!{Style.RESET_ALL}\n")
        _save_history()
        sys.exit(0)


if __name__ == "__main__":
    main()
