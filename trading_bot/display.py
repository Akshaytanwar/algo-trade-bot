"""
Terminal Dashboard — rich colour output (colorama) + ASCII charts (plotext).
Designed for Windows + Mac + Linux.
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Optional

# ── UTF-8 + colorama init — must happen before any print ─────────────────────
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

import pandas as pd
import numpy as np

try:
    import plotext as plt
    _HAS_PLOTEXT = True
except ImportError:
    _HAS_PLOTEXT = False

from colorama import Fore, Style, init as _cinit
_cinit(autoreset=True)

# ── Colour aliases ────────────────────────────────────────────────────────────
G   = Fore.GREEN;   R  = Fore.RED;    Y  = Fore.YELLOW
B   = Fore.BLUE;    C  = Fore.CYAN;   M  = Fore.MAGENTA
W   = Fore.WHITE;   DIM = Style.DIM;  BRT = Style.BRIGHT
RST = Style.RESET_ALL


class Dashboard:
    """Renders the complete CoinDCX trading dashboard to the terminal."""

    def __init__(self, cfg=None):
        self.cfg = cfg

    # ── Formatting helpers ────────────────────────────────────────────────

    @staticmethod
    def _price(p: float, quote: str = "") -> str:
        """Format price with appropriate decimal places."""
        if p == 0:
            return "0.00"
        if p >= 1_000:
            fmt = f"{p:,.2f}"
        elif p >= 1:
            fmt = f"{p:.4f}"
        elif p >= 0.01:
            fmt = f"{p:.6f}"
        else:
            fmt = f"{p:.8f}"
        return f"{fmt} {quote}".strip() if quote else fmt

    @staticmethod
    def _pct(val: float) -> str:
        sign = "+" if val >= 0 else ""
        return f"{sign}{val:.2f}%"

    @staticmethod
    def _pct_col(val: float) -> str:
        col = G if val >= 0 else R
        sign = "+" if val >= 0 else ""
        return f"{col}{BRT}{sign}{val:.2f}%{RST}"

    @staticmethod
    def _sig_col(sig: str) -> str:
        return {
            "STRONG BUY": G + BRT,
            "BUY":        G,
            "WATCH":      Y,
            "AVOID":      R,
        }.get(sig, Y)

    @staticmethod
    def _sig_icon(sig: str) -> str:
        return {
            "STRONG BUY": "🟢🟢",
            "BUY":        "🟢 ",
            "WATCH":      "🟡 ",
            "AVOID":      "🔴 ",
        }.get(sig, "⚪ ")

    @staticmethod
    def _conf_col(c: int) -> str:
        if c >= 75: return G + BRT
        if c >= 60: return G
        if c >= 45: return Y
        return R

    @staticmethod
    def _tf_icon(sig: str) -> str:
        return {"BULLISH": "🟢", "NEUTRAL": "🟡", "BEARISH": "🔴"}.get(sig, "⚪")

    @staticmethod
    def clear():
        os.system("cls" if os.name == "nt" else "clear")

    # ── Header ────────────────────────────────────────────────────────────

    def print_header(self, stats: dict, next_secs: int = 300):
        now   = datetime.now()
        nxt   = now + timedelta(seconds=next_secs)
        total = stats.get("total", 0)
        sigs  = stats.get("signals", 0)
        strong = stats.get("strong", 0)
        mkts  = stats.get("markets", "")

        w = 62
        bar = f"{C}{'═' * w}{RST}"
        print(bar)
        title = "  CoinDCX Signal Scanner  |  USDT + INR Markets  "
        side = (w - len(title)) // 2
        print(f"{C}{'═' * side}{BRT}{W}{title}{RST}{C}{'═' * (w - side - len(title))}{RST}")
        print(bar)
        print(
            f"  {DIM}Scan:{RST} {W}{now.strftime('%H:%M:%S')}{RST}  "
            f"{DIM}Next:{RST} {W}{nxt.strftime('%H:%M:%S')}{RST}  "
            f"{DIM}({next_secs // 60}m remaining){RST}"
        )
        print(
            f"  {DIM}Scanned:{RST} {W}{total}{RST}  "
            f"{DIM}Signals:{RST} {G}{sigs}{RST}  "
            f"{DIM}Strong:{RST} {G}{BRT}{strong}{RST}"
        )
        print(bar)

    # ── Opportunities table ───────────────────────────────────────────────

    def print_table(self, signals: list, top_n: int = 15) -> tuple[list, list]:
        """
        Print top-N ranked table.
        Returns (buy_signals, avoid_signals).
        """
        buy_sigs   = [s for s in signals if s["action"] == "BUY"]
        avoid_sigs = [s for s in signals if s["action"] == "AVOID"]
        other_sigs = [s for s in signals if s["action"] not in ("BUY", "AVOID")]
        display    = (buy_sigs + other_sigs)[:top_n]

        w = 62
        print(f"\n{B}{BRT}  ⭐ TOP OPPORTUNITIES{RST}")
        sep = "  " + "─" * (w - 2)
        print(sep)
        hdr = (f"{'#':>2}  {'COIN':<14} {'MKT':>4}  {'PRICE':>13}  "
               f"{'24H%':>7}  {'SIGNAL':<12} {'CONF':>5}")
        print(f"  {W}{BRT}{hdr}{RST}")
        print(sep)

        if not display:
            print(f"  {Y}  No signals match current filters.{RST}")

        for rank, sig in enumerate(display, 1):
            coin   = sig["coin"][:14]
            mkt    = sig["market_type"]
            price  = self._price(sig["current_price"])
            chg    = sig["change_24h"]
            signal = sig["signal"]
            conf   = sig["confidence"]
            hp     = sig.get("priority") == "HIGH"

            icon   = self._sig_icon(signal)
            star   = f"{Y}★{RST} " if hp else "  "
            cc     = G if chg >= 0 else R
            chgs   = f"+{chg:.1f}%" if chg >= 0 else f"{chg:.1f}%"
            sc     = self._sig_col(signal)
            confc  = self._conf_col(conf)

            print(
                f"  {star}{rank:2}  "
                f"{W}{BRT}{coin:<14}{RST}  "
                f"{DIM}{mkt:>4}{RST}  "
                f"{W}{price:>13}{RST}  "
                f"{cc}{chgs:>7}{RST}  "
                f"{icon}{sc}{signal:<10}{RST}  "
                f"{confc}{conf:>3}%{RST}"
            )
        print(sep)
        return buy_sigs, avoid_sigs

    # ── Detailed signal view ──────────────────────────────────────────────

    def print_detail(self, sig: dict):
        if not sig:
            return

        setup   = sig.get("trade_setup", {})
        tf_anal = sig.get("tf_analysis", {})
        met     = sig.get("met", {})
        sells   = sig.get("sell_flags", {})
        from signals import CRITERIA_WEIGHTS

        coin    = sig["coin"]
        signal  = sig["signal"]
        conf    = sig["confidence"]
        score   = sig["raw_score"]
        tf_agr  = sig.get("tf_agreement", 0)
        quote   = sig["market_type"]
        price   = sig["current_price"]
        chg     = sig["change_24h"]
        vol     = sig["volume_24h"]
        vol_r   = sig.get("vol_ratio_15m", 1.0)
        rsi_v   = sig.get("rsi_15m", 50.0)

        print(f"\n{C}{'━' * 62}{RST}")
        print(
            f"  {self._sig_icon(signal)} {W}{BRT}{coin}{RST}  —  "
            f"{self._sig_col(signal)}{BRT}{signal}{RST}  |  "
            f"Confidence: {self._conf_col(conf)}{BRT}{conf}%{RST}"
        )
        print(f"{C}{'━' * 62}{RST}")

        print(f"\n  Current Price : {W}{BRT}{self._price(price, quote)}{RST}")
        print(f"  24h Change    : {self._pct_col(chg)}")
        vol_tag = f"  {G}({vol_r:.1f}x avg) 🔥{RST}" if vol_r >= 2 else f"  ({vol_r:.1f}x avg)"
        print(f"  24h Volume    : {W}{vol:,.0f} {quote}{RST}{vol_tag}")

        # ── Trade setup ───────────────────────────────────────────────────
        if setup:
            ez_lo = self._price(setup["entry_zone_low"])
            ez_hi = self._price(setup["entry_zone_high"])
            sl    = self._price(setup["sl"])
            rp    = setup["risk_pct"]
            tp1   = self._price(setup["tp1"])
            tp2   = self._price(setup["tp2"])
            tp3   = self._price(setup["tp3"])
            tp1p  = setup["tp1_pct"]; rr1 = setup["rr1"]
            tp2p  = setup["tp2_pct"]; rr2 = setup["rr2"]
            tp3p  = setup["tp3_pct"]; rr3 = setup["rr3"]
            qty   = setup["qty"]; inv = setup["investment"]
            ml    = setup["max_loss"]
            pr1   = setup["profit_tp1"]; pr2 = setup["profit_tp2"]; pr3 = setup["profit_tp3"]

            print(f"\n  {W}{BRT}{'─'*28} Trade Setup {'─'*10}{RST}")
            print(f"  ENTRY ZONE    : {Y}{ez_lo} – {ez_hi}{RST}")
            print(f"  STOP LOSS     : {R}{BRT}{sl}  ({rp:.1f}%)  🛑{RST}")
            print(f"  TP1           : {G}{tp1}  (+{tp1p:.1f}%)  🎯{RST}")
            print(f"  TP2           : {G}{BRT}{tp2}  (+{tp2p:.1f}%)  🎯🎯{RST}")
            print(f"  TP3           : {G}{BRT}{tp3}  (+{tp3p:.1f}%)  🎯🎯🎯{RST}")

            coin_base = coin.split("/")[0]
            qty_s = f"{qty:.0f}" if qty >= 10 else f"{qty:.4f}"
            print(f"\n  {W}{BRT}  For {quote} {inv:,.0f} investment:{RST}")
            print(f"  Quantity      : {W}{qty_s} {coin_base}{RST}")
            print(f"  Max Loss      : {R}−{quote} {ml:.2f}{RST}")
            print(f"  Profit @ TP1  : {G}+{quote} {pr1:.2f}{RST}")
            print(f"  Profit @ TP2  : {G}+{quote} {pr2:.2f}{RST}")
            print(f"  Profit @ TP3  : {G}{BRT}+{quote} {pr3:.2f}{RST}")
            print(f"  Best R:R      : {W}1 : {rr3:.1f} (TP3){RST}")

        # ── Timeframe analysis ────────────────────────────────────────────
        if tf_anal:
            bull_count = sum(1 for v in tf_anal.values() if v["signal"] == "BULLISH")
            total_tf   = len(tf_anal)
            agree_pct  = int(bull_count / total_tf * 100) if total_tf else 0

            print(f"\n  {W}{BRT}  Timeframe Analysis:{RST}")
            for tf in ("5m", "15m", "1h"):
                if tf not in tf_anal:
                    continue
                info = tf_anal[tf]
                tsig = info["signal"]
                tc   = G if tsig == "BULLISH" else (R if tsig == "BEARISH" else Y)
                primary_tag = f"  {Y}⭐ Primary{RST}" if tf == "15m" else ""
                print(f"  {tf:>4} → {self._tf_icon(tsig)} {tc}{tsig:<8}{RST}{primary_tag}")

            agree_col = G if agree_pct >= 66 else (Y if agree_pct >= 33 else R)
            agree_lbl = "All timeframes aligned!" if agree_pct == 100 else f"{agree_pct}% agreement"
            print(f"  Agreement: {agree_col}{agree_lbl}{RST}")

        # ── Indicator summary ─────────────────────────────────────────────
        print(f"\n  {W}{BRT}  Indicators:{RST}")
        rsi_col = (G if 40 <= rsi_v <= 65 else (Y if rsi_v < 40 else R))
        rsi_tag = "Healthy" if 40 <= rsi_v <= 65 else ("Oversold" if rsi_v < 35 else "Overbought")
        print(f"  RSI(14)  : {rsi_col}{rsi_v:.1f}  {rsi_tag}{RST}")

        # Print which criteria were met
        for key, (pts, label) in CRITERIA_WEIGHTS.items():
            if met.get(key):
                print(f"  {G}✅ +{pts:2}  {label}{RST}")

        # Print sell warnings
        for k, v in sells.items():
            if v:
                label = k.replace("_", " ").title()
                print(f"  {R}⚠️  {label}{RST}")

    # ── Price + volume chart ──────────────────────────────────────────────

    def print_chart(self, df: Optional[pd.DataFrame], coin_name: str, candles: int = 50):
        print(f"\n{C}{'─' * 62}{RST}")
        print(f"{B}{BRT}  Mini Chart  —  {coin_name}  (15m last {candles} candles){RST}")
        print(f"{C}{'─' * 62}{RST}")

        if not _HAS_PLOTEXT:
            print(f"  {Y}Install plotext:  pip install plotext{RST}")
            return
        if df is None or len(df) < 10:
            print(f"  {Y}Insufficient data for chart.{RST}")
            return

        try:
            tail = df.tail(candles)
            xs   = list(range(len(tail)))
            cs   = tail["close"].tolist()

            plt.clf()
            plt.plot_size(60, 12)
            plt.title(f"{coin_name}")
            plt.plot(xs, cs, color="green", label="Price")
            if "ema20" in tail.columns:
                plt.plot(xs, tail["ema20"].tolist(), color="yellow", label="EMA20")
            if "ema50" in tail.columns:
                plt.plot(xs, tail["ema50"].tolist(), color="red", label="EMA50")
            plt.xlabel("← Older   Newer →")
            plt.show()

            # Volume
            plt.clf()
            plt.plot_size(60, 7)
            plt.title(f"{coin_name} — Volume")
            avg = tail["volume"].mean()
            cols = ["green" if v >= avg else "blue" for v in tail["volume"]]
            plt.bar(xs, tail["volume"].tolist(), color=cols)
            plt.show()

        except Exception as e:
            print(f"  {R}Chart error: {e}{RST}")

    # ── Avoid list ────────────────────────────────────────────────────────

    def print_avoid_list(self, avoid_sigs: list):
        if not avoid_sigs:
            return
        print(f"\n{R}{BRT}  🔴 AVOID THESE COINS:{RST}")
        for sig in avoid_sigs[:6]:
            coin  = sig["coin"]
            price = self._price(sig["current_price"])
            chg   = sig["change_24h"]
            chgs  = self._pct(chg)
            sells = sig.get("sell_flags", {})

            reasons = []
            if sells.get("rsi_overbought"):    reasons.append("RSI overbought")
            if sells.get("already_pumped"):    reasons.append(f"Already +{chg:.0f}% — too late")
            if sells.get("macd_bear_cross"):   reasons.append("MACD bearish")
            if sells.get("vol_divergence"):    reasons.append("Volume divergence")
            if sells.get("below_emas"):        reasons.append("Below EMAs")

            reason = " | ".join(reasons) if reasons else "Multiple bearish signals"
            print(f"  {R}✗ {W}{BRT}{coin:<16}{RST}  {price}  {chgs}  {R}{reason}{RST}")

    # ── Win rate ──────────────────────────────────────────────────────────

    def print_win_rate(self, history: list):
        closed = [h for h in history if h.get("outcome") in ("TP1","TP2","TP3","SL","EXPIRED")]
        if not closed:
            if history:
                print(f"\n  {DIM}Tracking {len(history)} open signal(s) — no closed trades yet.{RST}")
            return

        wins   = [h for h in closed if h.get("outcome") in ("TP1","TP2","TP3")]
        losses = [h for h in closed if h.get("outcome") == "SL"]
        wr     = len(wins) / len(closed) * 100 if closed else 0

        print(f"\n{C}{'─' * 62}{RST}")
        print(f"{B}{BRT}  Signal History & Win Rate{RST}")
        print(f"{C}{'─' * 62}{RST}")
        wc = G if wr >= 50 else R
        print(
            f"  Total: {len(history)}  Closed: {len(closed)}  "
            f"Wins: {G}{len(wins)}{RST}  Losses: {R}{len(losses)}{RST}  "
            f"Win Rate: {wc}{BRT}{wr:.1f}%{RST}"
        )
        for h in history[-5:]:
            if h.get("outcome"):
                oc  = h["outcome"]
                col = G if oc in ("TP1","TP2","TP3") else R
                print(f"  {col}{oc:6}{RST}  {h.get('coin','?'):<16}  "
                      f"entry {self._price(h.get('entry_price', 0))}")

    # ── Loading screen ────────────────────────────────────────────────────

    def print_loading(self, msg: str = "Scanning markets…"):
        self.clear()
        w = 62
        bar = f"{C}{'═' * w}{RST}"
        print(f"\n{bar}")
        t = "  CoinDCX Signal Scanner  "
        print(f"{C}{'═' * ((w-len(t))//2)}{BRT}{W}{t}{RST}{C}{'═' * ((w-len(t)+1)//2)}{RST}")
        print(bar)
        print(f"\n  {Y}⟳  {msg}{RST}")
        print(f"  {DIM}Scanning USDT + INR pairs — 30-120 s on first run.{RST}\n")

    # ── Alert banner ──────────────────────────────────────────────────────

    def print_alert(self, message: str, kind: str = "INFO"):
        col = {
            "BUY": G + BRT, "SL": R + BRT,
            "TP":  G,        "VOLUME": Y, "INFO": C,
        }.get(kind, C)
        icon = "🚨 " if kind in ("BUY","SL") else "📢 "
        print(f"\n  {col}{icon}{message}{RST}")

    # ── Master render ─────────────────────────────────────────────────────

    def render(self, signals: list, history: list = None, next_secs: int = 300):
        self.clear()

        # Stats for header
        buy_sigs    = [s for s in signals if s["action"] == "BUY"]
        strong_sigs = [s for s in signals if s["signal"] == "STRONG BUY"]
        stats = {
            "total":   len(signals),
            "signals": len(buy_sigs),
            "strong":  len(strong_sigs),
        }
        self.print_header(stats, next_secs)

        if not signals:
            print(f"\n  {Y}No signals found. Try lowering MIN_CONFIDENCE_SCORE in config.py{RST}")
            return

        top_n      = getattr(self.cfg, "TOP_COINS_TO_SHOW", 15)
        buy_s, avoid_s = self.print_table(signals, top_n)

        # Detailed view for top BUY or best available
        top = buy_s[0] if buy_s else (signals[0] if signals else None)
        if top:
            self.print_detail(top)
            chart_df = top.get("dfs", {})
            # Prefer 15m; fall back to any available (explicit None check — avoid bool(df))
            df_chart = chart_df.get("15m")
            if df_chart is None:
                df_chart = next(iter(chart_df.values()), None)
            candles  = getattr(self.cfg, "CHART_CANDLES", 50)
            self.print_chart(df_chart, top["coin"], candles)

        self.print_avoid_list(avoid_s[:6])

        if history:
            self.print_win_rate(history)

        interval = getattr(self.cfg, "SCAN_INTERVAL_MINUTES", 5)
        print(f"\n{C}{'═' * 62}{RST}")
        print(f"  {DIM}Auto-refresh every {interval} min  |  Ctrl+C to exit{RST}")
        print(f"{C}{'═' * 62}{RST}\n")
