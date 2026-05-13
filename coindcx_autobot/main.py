"""
Flask web server + background threads.
Entry point: python -X utf8 main.py
"""
import os
import threading
import time
import webbrowser

from flask import Flask, jsonify, render_template, request

import config
from config    import API_KEY, FLASK_PORT, FLASK_HOST, PRICE_REFRESH_SEC, PAPER_TRADING, BALANCE_REFRESH_SEC
from logger    import log_activity, get_logs
from brain     import brain, startup_dynamic_config, refresh_balance, _apply_risk_params
from portfolio import portfolio
from trader    import fresh_ticker, USDT_TO_INR

app = Flask(__name__)

# ── Background: price cache updater ──────────────────────────────────────────

def _price_updater():
    while True:
        try:
            tick  = fresh_ticker()
            cache = {}
            for k, v in tick.items():
                price = float(v.get("last_price", 0) or 0)
                if k.endswith("USDT"):
                    price *= USDT_TO_INR
                cache[k] = price
            brain.price_cache = cache
        except Exception:
            pass
        time.sleep(PRICE_REFRESH_SEC)


# ── Background: balance refresher (every 60s) ────────────────────────────────

def _balance_refresher():
    while True:
        time.sleep(BALANCE_REFRESH_SEC)
        try:
            refresh_balance()
        except Exception:
            pass


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/prices")
def api_prices():
    return jsonify(brain.price_cache)


@app.route("/api/signals")
def api_signals():
    with brain.lock:
        sigs = list(brain.signals)
    clean = [{k: v for k, v in s.items() if k != "candles"} for s in sigs]
    return jsonify({
        "signals":    clean,
        "count":      len(clean),
        "scan_time":  brain.last_scan,
        "scan_count": brain.scan_count,
    })


@app.route("/api/portfolio")
def api_portfolio():
    trades = []
    with brain.lock:
        for sym, t in brain.open_trades.items():
            price = brain.price_cache.get(t["market"], t["entry"])
            pnl   = (price - t["entry"]) * t["qty_remaining"]
            trades.append({
                **t,
                "pnl_inr":       round(pnl, 2),
                "current_price": price,
            })

    next_scan_epoch = int((brain.last_scan + 300) * 1000)

    return jsonify({
        "capital":          config.REAL_BALANCE,
        "capital_currency": config.TRADE_CURRENCY,
        "today_profit":     round(brain.daily_profit, 2),
        "today_loss":       round(brain.daily_loss, 2),
        "today_net":        round(brain.daily_profit - brain.daily_loss, 2),
        "max_daily_loss":   config.MAX_DAILY_LOSS_INR,
        "open_trades":      trades,
        "open_count":       len(trades),
        "mode":             brain.mode,
        "paper_trading":    PAPER_TRADING,
        "next_scan_epoch":  next_scan_epoch,
        "scan_count":       brain.scan_count,
    })


@app.route("/api/trades")
def api_trades():
    return jsonify({
        "trades": list(reversed(portfolio.closed_trades[-100:]))
    })


@app.route("/api/activity")
def api_activity():
    return jsonify({"logs": get_logs(100)})


@app.route("/api/account")
def api_account():
    cur = config.TRADE_CURRENCY
    bal = config.REAL_BALANCE
    mlt = config.MAX_LOSS_PER_TRADE_INR
    mdl = config.MAX_DAILY_LOSS_INR
    # Convert INR-stored limits back to native currency for display
    if cur == "USDT":
        mlt_native = round(mlt / USDT_TO_INR, 4)
        mdl_native = round(mdl / USDT_TO_INR, 4)
    else:
        mlt_native = mlt
        mdl_native = mdl

    return jsonify({
        "balances":           config.ALL_BALANCES,
        "real_balance":       bal,
        "currency":           cur,
        "capital_per_trade":  config.CAPITAL_PER_TRADE,
        "max_loss_per_trade": mlt_native,
        "daily_stop":         mdl_native,
        "risk_per_trade_pct": config.RISK_PER_TRADE_PCT,
        "daily_loss_pct":     config.DAILY_LOSS_PCT,
        "scan_pairs":         config.SCAN_PAIRS,
        "paper_trading":      PAPER_TRADING,
    })


@app.route("/api/analytics")
def api_analytics():
    period = request.args.get("period", "1d")
    return jsonify(portfolio.get_analytics(period))


@app.route("/api/pause", methods=["POST"])
def api_pause():
    brain.mode = "PAUSED"
    log_activity("system", "⏸️ Bot paused by user", "yellow")
    return jsonify({"status": "paused"})


@app.route("/api/resume", methods=["POST"])
def api_resume():
    brain.mode = "ACTIVE"
    brain.daily_loss = 0.0
    log_activity("system", "▶️ Bot resumed by user", "green")
    return jsonify({"status": "active"})


@app.route("/api/emergency", methods=["POST"])
def api_emergency():
    brain.sell_everything("Emergency stop by user")
    brain.mode = "PAUSED"
    log_activity("system", "🛑 EMERGENCY STOP executed", "red")
    return jsonify({"status": "stopped"})


@app.route("/api/force_scan", methods=["POST"])
def api_force_scan():
    brain.last_scan = 0.0
    log_activity("system", "🔁 Manual scan triggered", "blue")
    return jsonify({"status": "triggered"})


@app.route("/api/settings", methods=["POST"])
def api_settings():
    data = request.json or {}
    updated = []
    recalc = False

    if "max_trades" in data:
        config.MAX_OPEN_TRADES = int(data["max_trades"])
        updated.append("MAX_OPEN_TRADES")
        recalc = True
    if "min_conf" in data:
        config.MIN_CONFIDENCE = int(data["min_conf"])
        updated.append("MIN_CONFIDENCE")
    if "risk_pct" in data:
        config.RISK_PER_TRADE_PCT = float(data["risk_pct"])
        updated.append("RISK_PER_TRADE_PCT")
        recalc = True
    if "daily_pct" in data:
        config.DAILY_LOSS_PCT = float(data["daily_pct"])
        updated.append("DAILY_LOSS_PCT")
        recalc = True

    if recalc and config.REAL_BALANCE > 0:
        _apply_risk_params()

    log_activity("system", f"⚙️ Settings updated: {', '.join(updated)}", "blue")
    return jsonify({"status": "saved", "updated": updated})


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)

    W = 44
    print("=" * W)
    print("  CoinDCX AutoBot v2.0")
    print("=" * W)

    if not API_KEY and not PAPER_TRADING:
        print("❌  No API keys found in .env!")
        raise SystemExit(1)

    print("🔌 Connecting to CoinDCX...")
    startup_dynamic_config(silent=True)

    # ── Print real balances ───────────────────────────────────────────────────
    bals = config.ALL_BALANCES
    if bals:
        print("✅ API Connected!")
        print("💼 Real Balances:")
        for cur, info in sorted(bals.items()):
            total = info.get("total", info.get("balance", 0))
            if total > 0.0001:
                print(f"   {cur:<6}: {total:.4f}")
    else:
        print("✅ API Connected (no balance data)")

    # ── Print auto-configured trading params ─────────────────────────────────
    cur = config.TRADE_CURRENCY
    bal = config.REAL_BALANCE
    cpt = config.CAPITAL_PER_TRADE          # native currency
    mlt = config.MAX_LOSS_PER_TRADE_INR     # stored in INR
    mdl = config.MAX_DAILY_LOSS_INR         # stored in INR

    if cur == "USDT":
        cpt_d = cpt
        mlt_d = round(mlt / USDT_TO_INR, 4)
        mdl_d = round(mdl / USDT_TO_INR, 4)
    else:
        cpt_d = cpt
        mlt_d = mlt
        mdl_d = mdl

    print("⚙️ Auto-configured:")
    print(f"   Trading:        {config.SCAN_PAIRS} pairs")
    print(f"   Balance:        {bal:.4f} {cur}")
    print(f"   Per trade:      {cpt_d:.4f} {cur}")
    print(f"   Max loss/trade: {mlt_d:.2f} {cur} ({config.RISK_PER_TRADE_PCT}%)")
    print(f"   Daily stop:     {mdl_d:.2f} {cur} ({config.DAILY_LOSS_PCT}%)")

    if PAPER_TRADING:
        print("📄 PAPER TRADING MODE (no real orders)")
        print("   Set PAPER_TRADING=false in .env to go live")
    else:
        print("🔴 LIVE TRADING MODE — real orders will be placed!")

    # ── Init portfolio starting capital ───────────────────────────────────────
    portfolio.update_starting_capital()

    log_activity("system",
        f"💰 Balance: {cur} {bal:.4f} | Mode: {'PAPER' if PAPER_TRADING else 'LIVE'}", "green")
    log_activity("system",
        f"⚙️ Risk/trade: {config.RISK_PER_TRADE_PCT}% | Daily stop: {config.DAILY_LOSS_PCT}%", "blue")

    # ── Start background threads ──────────────────────────────────────────────
    threading.Thread(target=brain.run_forever,  daemon=True).start()
    threading.Thread(target=_price_updater,     daemon=True).start()
    threading.Thread(target=_balance_refresher, daemon=True).start()

    # Open browser after short delay
    threading.Timer(1.5, lambda: webbrowser.open(
        f"http://localhost:{FLASK_PORT}")).start()

    print(f"🌐 http://localhost:{FLASK_PORT}")
    print("=" * W)

    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False, use_reloader=False)
