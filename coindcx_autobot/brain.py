"""
TradingBrain: autonomous decision engine.
Loops: run_forever() (trade checks every 1s) + _do_scan() (background thread).
"""
import threading
import time
from datetime import datetime, date

import config
from config import (
    SCAN_INTERVAL_SEC, TRADE_CHECK_SEC, MAX_HOLD_HOURS,
    TRAIL_STOP_ACTIVATE_PCT, TRAIL_STOP_DISTANCE_PCT,
    MAX_OPEN_TRADES, MIN_CONFIDENCE, MIN_TF_AGREEMENT,
    MAX_RSI_FOR_ENTRY, TP1_SELL_PCT, TP2_SELL_PCT,
    PAPER_TRADING,
)
from logger       import log_activity
from scanner      import scan_all_markets
from signals      import get_signal_label, get_action_now
from risk_manager import auto_leverage, calculate_quantity
from portfolio    import portfolio
from trader       import (get_balance, get_usable_balance, place_market_order,
                           get_live_price, fetch_candles, market_to_pair,
                           USDT_TO_INR)
from indicators   import calculate_indicators


# ── Startup: auto-detect balance and set ALL risk params ──────────────────────

def startup_dynamic_config(silent: bool = False) -> bool:
    """Fetch real balance, set config.REAL_BALANCE + risk params.
    Returns True if balance is usable, False otherwise."""
    def p(msg):
        if not silent:
            print(msg)

    try:
        bals = get_balance()
        config.ALL_BALANCES = bals

        usdt = bals.get("USDT", {}).get("balance", 0.0)
        inr  = bals.get("INR",  {}).get("balance", 0.0)

        if usdt >= 1:
            config.TRADE_CURRENCY = "USDT"
            config.REAL_BALANCE   = usdt
            config.SCAN_PAIRS     = "USDT"
            p(f"   Trading with: {usdt:.4f} USDT")
        elif inr >= 100:
            config.TRADE_CURRENCY = "INR"
            config.REAL_BALANCE   = inr
            config.SCAN_PAIRS     = "INR"
            p(f"   Trading with: INR {inr:.2f}")
        else:
            if PAPER_TRADING:
                config.TRADE_CURRENCY = "INR"
                config.REAL_BALANCE   = config.PAPER_CAPITAL
                config.SCAN_PAIRS     = "BOTH"   # scan all markets in paper mode
                p(f"   Real balance too low — using paper capital: INR {config.PAPER_CAPITAL:.2f}")
            else:
                config.REAL_BALANCE = 0.0
                p("   Balance too low to trade!")
                return False

    except Exception as e:
        p(f"   Balance fetch failed: {e}")
        if PAPER_TRADING:
            config.TRADE_CURRENCY = "INR"
            config.REAL_BALANCE   = config.PAPER_CAPITAL
            config.SCAN_PAIRS     = "INR"
        else:
            config.REAL_BALANCE = 0.0
            return False

    # Set dynamic risk params from real balance
    _apply_risk_params()
    return config.REAL_BALANCE > 0


def _apply_risk_params():
    """Recalculate all risk limits from config.REAL_BALANCE."""
    bal = config.REAL_BALANCE
    cur = config.TRADE_CURRENCY
    inr_equiv = bal * USDT_TO_INR if cur == "USDT" else bal

    config.CAPITAL_PER_TRADE      = bal / config.MAX_OPEN_TRADES
    config.MAX_LOSS_PER_TRADE_INR = max(10.0, inr_equiv * config.RISK_PER_TRADE_PCT / 100)
    config.MAX_DAILY_LOSS_INR     = max(50.0, inr_equiv * config.DAILY_LOSS_PCT / 100)

    log_activity("system",
        f"⚙️ Risk: {cur} {bal:.4f} | trade={config.CAPITAL_PER_TRADE:.4f}"
        f" | loss/trade=₹{config.MAX_LOSS_PER_TRADE_INR:.0f}"
        f" | daily=₹{config.MAX_DAILY_LOSS_INR:.0f}", "blue")


def refresh_balance():
    """Periodic silent balance refresh — only runs in live mode."""
    if PAPER_TRADING:
        return   # paper mode uses fixed paper capital — no API call needed
    try:
        bals = get_balance()
        config.ALL_BALANCES = bals
        usdt = bals.get("USDT", {}).get("balance", 0.0)
        inr  = bals.get("INR",  {}).get("balance", 0.0)

        if config.TRADE_CURRENCY == "USDT" and usdt >= 1:
            config.REAL_BALANCE = usdt
            _apply_risk_params()
        elif config.TRADE_CURRENCY == "INR" and inr >= 100:
            config.REAL_BALANCE = inr
            _apply_risk_params()
    except Exception:
        pass


def _fmt_dur(seconds: float) -> str:
    if seconds < 60:   return f"{int(seconds)}s"
    if seconds < 3600: return f"{int(seconds/60)}m"
    return f"{seconds/3600:.1f}h"


class TradingBrain:
    def __init__(self):
        self.mode          = "ACTIVE"
        self.open_trades:  dict = {}
        self.signals:      list = []
        self.price_cache:  dict = {}
        self.daily_loss    = 0.0
        self.daily_profit  = 0.0
        self.last_scan     = 0.0
        self.scan_count    = 0
        self._daily_date   = date.today()
        self.lock          = threading.Lock()

    # ── Main loop ─────────────────────────────────────────────────────────────

    def run_forever(self):
        log_activity("system", "🤖 Brain started" +
                     (" [PAPER TRADING]" if PAPER_TRADING else " [LIVE]"), "green")
        while True:
            try:
                self._check_daily_reset()
                if self.mode == "ACTIVE":
                    self._safety_check()
                    if time.time() - self.last_scan >= SCAN_INTERVAL_SEC:
                        self.last_scan = time.time()
                        threading.Thread(target=self._do_scan,
                                         daemon=True).start()
                    self._monitor_trades()
                time.sleep(TRADE_CHECK_SEC)
            except Exception as e:
                log_activity("error", f"❌ Brain loop: {e}", "red")
                time.sleep(5)

    # ── Scan ──────────────────────────────────────────────────────────────────

    def _do_scan(self):
        try:
            signals = scan_all_markets()
            self.scan_count += 1

            for sig in signals:
                label = get_signal_label(
                    sig["score"], sig["change_24h"],
                    sig["confidence"], sig["tf_agreement"])
                sig["signal_label"] = label

                with self.lock:
                    in_trade = sig["symbol"] in self.open_trades
                sig["action"] = get_action_now(sig, in_trade)

                if label in ("STRONG BUY", "BUY") and not in_trade:
                    ok, reason = self._should_open(sig)
                    if ok:
                        self._open_trade(sig)
                    else:
                        log_activity("skip",
                                     f"⏭️ Skip {sig['symbol']}: {reason}", "yellow")

            with self.lock:
                self.signals = signals

        except Exception as e:
            log_activity("error", f"❌ Scan failed: {e}", "red")

    # ── Gate checks ───────────────────────────────────────────────────────────

    def _should_open(self, sig: dict) -> tuple[bool, str]:
        if self.mode != "ACTIVE":
            return False, "Bot paused"
        if config.MAX_DAILY_LOSS_INR > 0 and self.daily_loss >= config.MAX_DAILY_LOSS_INR:
            return False, f"Daily loss ₹{self.daily_loss:.0f} hit limit"
        with self.lock:
            if len(self.open_trades) >= MAX_OPEN_TRADES:
                return False, "Max trades open"
            if sig["symbol"] in self.open_trades:
                return False, "Already in trade"
        if sig["confidence"] < MIN_CONFIDENCE:
            return False, f"Confidence {sig['confidence']}% < {MIN_CONFIDENCE}%"
        if sig["tf_agreement"] < MIN_TF_AGREEMENT:
            return False, f"TF agree {sig['tf_agreement']}% < {MIN_TF_AGREEMENT}%"
        if sig["change_24h"] < 0:
            return False, "Negative 24h — golden rule 3"
        if sig["rsi"] > MAX_RSI_FOR_ENTRY:
            return False, f"RSI {sig['rsi']:.0f} > {MAX_RSI_FOR_ENTRY}"
        if config.REAL_BALANCE <= 0:
            return False, "No usable balance"
        return True, "All checks passed"

    # ── Open ──────────────────────────────────────────────────────────────────

    def _open_trade(self, sig: dict):
        bal, cur = get_usable_balance()
        inr_bal  = bal * USDT_TO_INR if cur == "USDT" else bal
        lev      = auto_leverage(sig)
        qty      = calculate_quantity(sig["entry"], sig["stop_loss"], lev)

        if qty <= 0:
            log_activity("skip", f"⏭️ Skip {sig['symbol']}: qty=0", "yellow")
            return

        log_activity("buy",
            f"🟢 AUTO-BUY: {sig['symbol']} @ ₹{sig['price']:.4f}", "green")
        log_activity("buy",
            f"   Qty:{qty:.6f} | Conf:{sig['confidence']}% | TF:{sig['tf_agreement']}%"
            f" | Lev:{lev}x | {cur} {bal:.4f}", "green")
        log_activity("buy",
            f"   SL:₹{sig['stop_loss']:.4f} | TP1:₹{sig['tp1']:.4f} | TP3:₹{sig['tp3']:.4f}", "blue")

        order = place_market_order("buy", sig["market"], qty, sig["price"])

        if order:
            with self.lock:
                self.open_trades[sig["symbol"]] = {
                    "symbol":         sig["symbol"],
                    "market":         sig["market"],
                    "entry":          sig["price"],
                    "current_price":  sig["price"],
                    "original_qty":   qty,
                    "qty_remaining":  qty,
                    "stop_loss":      sig["stop_loss"],
                    "tp1":            sig["tp1"],
                    "tp2":            sig["tp2"],
                    "tp3":            sig["tp3"],
                    "tp1_done":       False,
                    "tp2_done":       False,
                    "tp3_done":       False,
                    "trail_active":   False,
                    "leverage":       lev,
                    "entry_time":     time.time(),
                    "pnl_inr":        0.0,
                    "confidence":     sig["confidence"],
                    "tf_agreement":   sig["tf_agreement"],
                }

    # ── Monitor ───────────────────────────────────────────────────────────────

    def _monitor_trades(self):
        with self.lock:
            trades_snapshot = dict(self.open_trades)

        for sym, trade in trades_snapshot.items():
            try:
                price = get_live_price(trade["market"])
                if price <= 0:
                    continue

                trade["current_price"] = price
                pnl  = (price - trade["entry"]) * trade["qty_remaining"]
                trade["pnl_inr"] = round(pnl, 2)
                loss = max(0.0, -pnl)

                # ── GOLDEN RULE 1: hard dollar stop-loss ──────────────────────
                if config.MAX_LOSS_PER_TRADE_INR > 0 and loss >= config.MAX_LOSS_PER_TRADE_INR:
                    self._exit_trade(sym, trade, price, "SL HIT", "red")
                    continue

                # ── Price below stop-loss ─────────────────────────────────────
                if price <= trade["stop_loss"]:
                    self._exit_trade(sym, trade, price,
                                     "STOP LOSS" + (" TRAIL" if trade["trail_active"] else ""),
                                     "red")
                    continue

                # ── Trailing stop-loss ────────────────────────────────────────
                prof_pct = (price - trade["entry"]) / trade["entry"] * 100
                if prof_pct >= TRAIL_STOP_ACTIVATE_PCT:
                    new_sl = price * (1 - TRAIL_STOP_DISTANCE_PCT / 100)
                    if new_sl > trade["stop_loss"]:
                        trade["stop_loss"]    = new_sl
                        trade["trail_active"] = True
                        log_activity("trail",
                            f"🔄 Trail SL {sym} → ₹{new_sl:.4f}", "blue")

                # ── TP1 ───────────────────────────────────────────────────────
                if price >= trade["tp1"] and not trade["tp1_done"]:
                    sq = trade["original_qty"] * (TP1_SELL_PCT / 100)
                    self._partial_sell(sym, trade, sq, price, "TP1")
                    trade["tp1_done"]  = True
                    trade["stop_loss"] = trade["entry"] * 1.003
                    log_activity("tp", f"💰 TP1 HIT {sym} @ ₹{price:.4f}", "green")

                elif price >= trade["tp2"] and trade["tp1_done"] and not trade["tp2_done"]:
                    sq = trade["original_qty"] * (TP2_SELL_PCT / 100)
                    self._partial_sell(sym, trade, sq, price, "TP2")
                    trade["tp2_done"] = True
                    log_activity("tp", f"🎯 TP2 HIT {sym} @ ₹{price:.4f}", "green")

                elif price >= trade["tp3"] and trade["tp2_done"]:
                    self._exit_trade(sym, trade, price, "TP3 FULL TARGET", "green")
                    continue

                # ── Max hold time ─────────────────────────────────────────────
                hold_hrs = (time.time() - trade["entry_time"]) / 3600
                if hold_hrs >= MAX_HOLD_HOURS:
                    reason = "TIME EXIT PROFIT" if pnl > 0 else "TIME EXIT"
                    self._exit_trade(sym, trade, price, reason, "yellow")
                    continue

                # ── Momentum dead ─────────────────────────────────────────────
                if self._momentum_dead(sym, trade["market"]):
                    if price > trade["entry"] * 1.005:
                        self._exit_trade(sym, trade, price,
                                         "MOMENTUM DEAD (profit locked)", "yellow")
                        continue

                with self.lock:
                    if sym in self.open_trades:
                        self.open_trades[sym] = trade

            except Exception as e:
                log_activity("error", f"❌ Monitor {sym}: {e}", "red")

    # ── Partial sell ──────────────────────────────────────────────────────────

    def _partial_sell(self, sym: str, trade: dict,
                      qty: float, price: float, reason: str):
        qty = min(qty, trade["qty_remaining"])
        if qty <= 0:
            return
        place_market_order("sell", trade["market"], qty, price)
        profit = (price - trade["entry"]) * qty
        trade["qty_remaining"] = max(0.0, trade["qty_remaining"] - qty)
        if profit > 0:
            self.daily_profit += profit
        log_activity("sell",
            f"💵 Partial {reason} {sym}: ₹{profit:+.0f} (qty:{qty:.6f})", "green")

    # ── Full exit ─────────────────────────────────────────────────────────────

    def _exit_trade(self, sym: str, trade: dict,
                    price: float, reason: str, color: str):
        qty = trade.get("qty_remaining", 0)
        if qty > 0:
            place_market_order("sell", trade["market"], qty, price)

        pnl = (price - trade["entry"]) * trade["original_qty"]
        if pnl < 0:
            self.daily_loss += abs(pnl)
        else:
            self.daily_profit += pnl

        closed = {
            "symbol":   sym,
            "entry":    trade["entry"],
            "exit":     price,
            "qty":      trade["original_qty"],
            "pnl_inr":  round(pnl, 2),
            "pnl_pct":  round((price - trade["entry"]) / trade["entry"] * 100, 2),
            "reason":   reason,
            "duration": _fmt_dur(time.time() - trade["entry_time"]),
            "date":     date.today().isoformat(),
            "time":     datetime.now().strftime("%H:%M:%S"),
            "leverage": trade.get("leverage", 1),
        }
        portfolio.add_closed_trade(closed)

        with self.lock:
            self.open_trades.pop(sym, None)

        icon = "💰" if pnl >= 0 else "🔴"
        log_activity("close",
            f"{icon} CLOSED {sym} @ ₹{price:.4f} | P&L:₹{pnl:+.0f} | {reason}", color)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _momentum_dead(self, sym: str, market: str) -> bool:
        try:
            pair    = market_to_pair(market)
            candles = fetch_candles(pair, "5m", 20)
            if not candles:
                return False
            ind = calculate_indicators(candles)
            if not ind:
                return False
            return (ind["rsi"] < ind["rsi_prev"] - 8 and ind["macd_hist"] < 0)
        except Exception:
            return False

    def sell_everything(self, reason: str):
        with self.lock:
            trades = dict(self.open_trades)
        if not trades:
            log_activity("safety", f"🛑 No open trades ({reason})", "yellow")
            return
        log_activity("safety", f"🛑 CLOSING ALL — {reason}", "red")
        for sym, trade in trades.items():
            try:
                price = get_live_price(trade["market"])
                if price <= 0:
                    price = trade.get("current_price", trade["entry"])
                self._exit_trade(sym, trade, price, f"EMERGENCY: {reason}", "red")
            except Exception as e:
                log_activity("error", f"Error closing {sym}: {e}", "red")

    def _safety_check(self):
        if config.MAX_DAILY_LOSS_INR > 0 and self.daily_loss >= config.MAX_DAILY_LOSS_INR:
            log_activity("safety",
                f"⛔ DAILY LOSS ₹{self.daily_loss:.0f} HIT LIMIT ₹{config.MAX_DAILY_LOSS_INR:.0f}. Pausing.",
                "red")
            self.sell_everything("Daily loss limit hit")
            self.mode = "PAUSED"

    def _check_daily_reset(self):
        today = date.today()
        if today != self._daily_date:
            self.daily_loss   = 0.0
            self.daily_profit = 0.0
            self._daily_date  = today
            log_activity("system", f"📅 Daily stats reset for {today}", "blue")


# ── Singleton ─────────────────────────────────────────────────────────────────
brain = TradingBrain()
