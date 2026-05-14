"""
CoinDCX Scanner for the web dashboard.

Key facts about CoinDCX API (verified against live endpoints):
  - markets_details 'pair' field = the correct candle API key
    (e.g. "I-BTC_INR", "KC-BTC_USDT", "B-ETH_USDT" — prefix varies by exchange)
  - base_currency_short_name = QUOTE currency (INR or USDT)
  - target_currency_short_name = the actual coin (BTC, ETH, etc.)
  - ticker 'volume' = 24h volume already in quote currency
"""

import time
import logging
from typing import Optional
import numpy as np
import requests
import pandas as pd

from indicators import enrich, tf_score
from signals    import build, classify, score
from calculator import full_setup

logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self, rps=6):
        self._gap  = 1.0 / rps
        self._last = 0.0
    def wait(self):
        g = self._gap - (time.monotonic() - self._last)
        if g > 0: time.sleep(g)
        self._last = time.monotonic()


class Scanner:
    BASE   = "https://api.coindcx.com"
    PUBLIC = "https://public.coindcx.com"

    def __init__(self, cfg=None):
        self.cfg      = cfg
        self._rl      = RateLimiter(getattr(cfg, "MAX_RPS", 6))
        self._timeout = getattr(cfg, "REQUEST_TIMEOUT", 10)
        self._retries = getattr(cfg, "RETRY_ATTEMPTS", 3)
        self._sess    = requests.Session()
        self._sess.headers["User-Agent"] = "CoinDCXWeb/1.0"
        # caches
        self._markets: Optional[list] = None
        self._ticker:  dict  = {}
        self._ticker_ts: float = 0.0

    def _get(self, url, params=None):
        for att in range(self._retries):
            try:
                self._rl.wait()
                r = self._sess.get(url, params=params, timeout=self._timeout)
                r.raise_for_status()
                return r.json()
            except requests.HTTPError as e:
                code = e.response.status_code if e.response else 0
                if code == 429: time.sleep(10)
                elif att < self._retries-1: time.sleep(2**att)
            except Exception:
                if att < self._retries-1: time.sleep(2)
        return None

    def markets(self, cfg=None):
        if self._markets: return self._markets
        cfg = cfg or self.cfg
        raw = self._get(f"{self.BASE}/exchange/v1/markets_details")
        if not raw: return []
        out = []
        for m in raw:
            if m.get("status") != "active": continue
            base = str(m.get("base_currency_short_name","")).upper()
            coin = str(m.get("target_currency_short_name","")).upper()
            pair = m.get("pair","")
            if not pair:
                ec   = m.get("ecode","")
                pair = f"{ec}-{coin}_{base}" if ec else ""
            if not pair: continue
            if base in ("USDT","INR"):
                m["_quote"] = base; m["_coin"] = coin; m["_pair"] = pair
                out.append(m)
        self._markets = out
        usdt = sum(1 for m in out if m["_quote"]=="USDT")
        inr  = sum(1 for m in out if m["_quote"]=="INR")
        logger.info("Markets: %d USDT, %d INR", usdt, inr)
        return out

    def ticker(self):
        if time.monotonic() - self._ticker_ts < 30 and self._ticker:
            return self._ticker
        data = self._get(f"{self.BASE}/exchange/ticker")
        if not data: return {}
        self._ticker    = {d.get("market",""): d for d in data}
        self._ticker_ts = time.monotonic()
        return self._ticker

    def fresh_ticker(self):
        """Ticker with 1-second cache — for live price polling endpoint."""
        if time.monotonic() - self._ticker_ts < 1 and self._ticker:
            return self._ticker
        try:
            r = self._sess.get(f"{self.BASE}/exchange/ticker", timeout=3)
            r.raise_for_status()
            data = r.json()
            self._ticker    = {d.get("market", ""): d for d in data}
            self._ticker_ts = time.monotonic()
        except Exception:
            pass
        return self._ticker or {}

    def candles(self, pair: str, interval: str, limit=100) -> Optional[pd.DataFrame]:
        data = self._get(f"{self.PUBLIC}/market_data/candles",
                         params={"pair": pair, "interval": interval, "limit": limit})
        if not data or not isinstance(data, list) or len(data) < 15:
            return None
        try:
            df = pd.DataFrame(data)
            rn = {"o":"open","h":"high","l":"low","c":"close","v":"volume",
                  "t":"time","ts":"time","timestamp":"time"}
            df = df.rename(columns={k:v for k,v in rn.items() if k in df.columns})
            if not {"open","high","low","close","volume","time"}.issubset(df.columns):
                return None
            for col in ["open","high","low","close","volume","time"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df["datetime"] = pd.to_datetime(df["time"], unit="ms", errors="coerce")
            df = df.dropna(subset=["open","high","low","close"]).sort_values("time").reset_index(drop=True)
            return df if len(df) >= 20 else None
        except Exception as e:
            logger.error("candle parse %s: %s", pair, e)
            return None

    # ── Candle data for the chart (JSON-serialisable) ────────────────────
    def _chart_data(self, df: pd.DataFrame, n=60) -> dict:
        """Extract last N candles into lists for Chart.js."""
        if df is None: return {}
        tail = df.tail(n)
        def _clean(s):
            return [None if (v is None or (isinstance(v, float) and np.isnan(v))) else round(float(v), 8)
                    for v in s]
        out = dict(
            timestamps = [int(t) for t in tail["time"].tolist()],
            opens      = _clean(tail["open"]),
            highs      = _clean(tail["high"]),
            lows       = _clean(tail["low"]),
            closes     = _clean(tail["close"]),
            volumes    = _clean(tail["volume"]),
        )
        for col in ["ema9","ema20","ema50"]:
            if col in tail.columns:
                out[col] = _clean(tail[col])
        return out

    # ── Full scan pipeline ────────────────────────────────────────────────
    def scan(self, cfg=None, progress_cb=None) -> dict:
        """
        Run the full scan and return a result dict ready for the API.
        progress_cb(current, total, coin_name) called for progress updates.
        """
        cfg = cfg or self.cfg
        min_vu  = getattr(cfg, "MIN_VOLUME_USDT",      50_000)
        min_vi  = getattr(cfg, "MIN_VOLUME_INR",       500_000)
        min_chg = getattr(cfg, "MIN_24H_CHANGE",        3)
        max_chg = getattr(cfg, "MAX_24H_CHANGE",        80)
        multi_n = getattr(cfg, "MULTI_TF_TOP_N",        5)
        multi_tf= getattr(cfg, "MULTI_TF_INTERVALS",    ["5m","15m","1h"])
        lim     = getattr(cfg, "CHART_CANDLES",         60)
        invest  = getattr(cfg, "INVESTMENT_AMOUNT",     100)

        all_mkts = self.markets(cfg)
        tk       = self.ticker()
        if not all_mkts or not tk:
            return {"error": "API unavailable"}

        # Phase 1 — pre-filter with ticker only
        candidates = []
        for m in all_mkts:
            name = m.get("coindcx_name","")
            t    = tk.get(name,{})
            if not t: continue
            try:
                price = float(t.get("last_price") or 0)
                vol   = float(t.get("volume")     or 0)
                chg   = float(t.get("change_24_hour") or 0)
            except: continue
            if price <= 0: continue
            mv = min_vu if m["_quote"]=="USDT" else min_vi
            if vol < mv: continue
            if abs(chg) < min_chg: continue
            candidates.append((m, t, vol, chg))

        total = len(candidates)
        if progress_cb: progress_cb(0, total, "Starting…")

        # Phase 2 — candle fetch + primary score
        scored = []
        skipped = 0
        for idx, (m, t, vol, chg) in enumerate(candidates):
            coin_name = f"{m['_coin']}/{m['_quote']}"
            if progress_cb: progress_cb(idx+1, total, coin_name)

            df = self.candles(m["_pair"], "15m", max(lim, 100))
            if df is None:
                skipped += 1; continue

            df = enrich(df, cfg)
            raw, met = score(df, t)
            label    = classify(raw)

            entry    = float(t.get("last_price", 0)) * 1.001
            lows     = df["low"].tail(10).tolist()
            setup    = full_setup(entry, lows, invest,
                                  getattr(cfg,"MAX_RISK_PERCENT",3),
                                  getattr(cfg,"TP1_MULT",1.5),
                                  getattr(cfg,"TP2_MULT",2.5),
                                  getattr(cfg,"TP3_MULT",4.0))

            scored.append((raw, {
                "_m":     m, "_t": t, "_df": df,
                "_setup": setup, "_met": met,
                "coin":   coin_name, "raw": raw, "label": label,
            }))

        scored.sort(key=lambda x: -x[0])

        # Phase 3 — multi-TF for top N
        for i, (_, s) in enumerate(scored[:multi_n]):
            m, t = s["_m"], s["_t"]
            tf_dfs = {}
            for tf in multi_tf:
                d = self.candles(m["_pair"], tf, lim)
                tf_dfs[tf] = enrich(d, cfg) if d is not None else None

            sig_full = build(s["_df"], t, s["coin"], m["_quote"],
                             tf_dfs=tf_dfs, cfg=cfg)
            chart_df = tf_dfs.get("15m")
            if chart_df is None:
                chart_df = s["_df"]
            sig_full["chart"] = self._chart_data(chart_df, lim)
            sig_full["rank"]  = i + 1
            scored[i] = (s["raw"], {"_FINAL": sig_full})

        # Phase 4 — build simple signals for the rest
        for i, (_, s) in enumerate(scored):
            if "_FINAL" in s: continue
            sig_full = build(s["_df"], s["_t"], s["coin"], s["_m"]["_quote"], cfg=cfg)
            sig_full["chart"] = self._chart_data(s["_df"], lim)
            sig_full["rank"]  = i + 1
            scored[i] = (s["raw"], {"_FINAL": sig_full})

        coins     = [s["_FINAL"] for _, s in scored]
        buy_sigs  = [c for c in coins if c["action"]=="BUY"]
        strong    = [c for c in coins if c["signal"]=="STRONG BUY"]
        avoids    = [c for c in coins if c["action"]=="AVOID"]

        avoid_list = []
        for c in avoids[:8]:
            reasons = []
            sf = c.get("sell_flags",{})
            if sf.get("rsi_ob"):    reasons.append("RSI overbought")
            if sf.get("pumped"):    reasons.append(f"Already +{c['change_24h']:.0f}%")
            if sf.get("macd_bear"): reasons.append("MACD bearish")
            if sf.get("vol_div"):   reasons.append("Volume divergence")
            if sf.get("below_emas"):reasons.append("Below EMA20 & EMA50")
            avoid_list.append({"symbol": c["symbol"]+"/"+c["market"],
                                "reason": " | ".join(reasons) or "Multiple bearish signals"})

        # Rank all non-AVOID coins (includes SHORT)
        display = [c for c in coins if c["action"] != "AVOID"]
        for i, c in enumerate(display): c["rank"] = i + 1

        # Extract short opportunities for the collapsible section
        short_coins = [c for c in display if c.get("is_short")]

        from datetime import datetime, timedelta
        now = datetime.now()
        nxt = now + timedelta(minutes=getattr(cfg,"SCAN_INTERVAL_MINUTES",5))
        return {
            "status":          "ok",
            "scan_time":       now.strftime("%H:%M:%S"),
            "next_scan":       nxt.strftime("%H:%M:%S"),
            "next_scan_epoch": int(nxt.timestamp() * 1000),
            "total_scanned":   len(scored),
            "total_candidates":total,
            "signals_found":   len(buy_sigs),
            "strong_signals":  len(strong),
            "short_count":     len(short_coins),
            "coins":           display,
            "avoid_list":      avoid_list,
            "short_coins":     short_coins,
        }
