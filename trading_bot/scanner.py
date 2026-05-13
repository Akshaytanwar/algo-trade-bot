"""
CoinDCX Scanner — fetches all USDT + INR market data and drives the
full analysis pipeline.

Two-phase design:
  Phase 1 — ticker-only pre-filter  (fast, one API call)
  Phase 2 — candle fetch + analysis (slower, one call per coin per TF)

The 'pair' field from markets_details is the authoritative key for candle
API calls. CoinDCX uses exchange-specific prefixes:
  "I-"  = INR market
  "B-"  = Binance-connected USDT
  "KC-" = KuCoin-connected USDT
  "H-"  = HitBTC-connected USDT
We never need to construct this — it's already in the markets_details response.
"""

import time
import logging
from typing import Optional

import requests
import pandas as pd
import numpy as np

from indicators import calculate_all_indicators
from signals    import build_signal
from calculator import full_setup

logger = logging.getLogger(__name__)


# ── Rate limiter ──────────────────────────────────────────────────────────────

class _RateLimiter:
    def __init__(self, rps: int = 6):
        self._interval = 1.0 / rps
        self._last     = 0.0

    def wait(self):
        gap = self._interval - (time.monotonic() - self._last)
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()


# ── Scanner ───────────────────────────────────────────────────────────────────

class CoinDCXScanner:
    """
    Scans both USDT and INR markets on CoinDCX.
    Call `scan()` to run the full pipeline; it returns a list of signal dicts.
    """

    _BASE   = "https://api.coindcx.com"
    _PUBLIC = "https://public.coindcx.com"

    def __init__(self, cfg=None):
        self._cfg     = cfg
        rps           = getattr(cfg, "MAX_RPS", 6)
        self._rl      = _RateLimiter(rps)
        self._timeout = getattr(cfg, "REQUEST_TIMEOUT", 10)
        self._retries = getattr(cfg, "RETRY_ATTEMPTS", 3)

        self._sess = requests.Session()
        self._sess.headers.update({"User-Agent": "CoinDCXBot/3.0"})

        # Process-lifetime caches
        self._markets_cache:  Optional[list] = None
        self._ticker_cache:   dict = {}
        self._ticker_ts:      float = 0.0

    # ── HTTP helper ───────────────────────────────────────────────────────

    def _get(self, url: str, params: dict = None) -> Optional[object]:
        for attempt in range(self._retries):
            try:
                self._rl.wait()
                r = self._sess.get(url, params=params, timeout=self._timeout)
                r.raise_for_status()
                return r.json()
            except requests.HTTPError as e:
                code = e.response.status_code if e.response else "?"
                logger.warning("HTTP %s for %s (try %d)", code, url, attempt + 1)
                if code == 429:
                    time.sleep(10)      # back off on rate-limit
                elif attempt < self._retries - 1:
                    time.sleep(2 ** attempt)
            except (requests.ConnectionError, requests.Timeout):
                logger.warning("Network error %s (try %d)", url, attempt + 1)
                if attempt < self._retries - 1:
                    time.sleep(2)
            except Exception as e:
                logger.error("Unexpected: %s  url=%s", e, url)
                if attempt < self._retries - 1:
                    time.sleep(2)
        return None

    # ── Market catalog ────────────────────────────────────────────────────

    def get_markets(self, cfg=None) -> list:
        """
        Return all active markets matching the configured market types.
        Each item has extra keys: 'quote', 'coin', 'candle_pair'.
        """
        if self._markets_cache is not None:
            return self._markets_cache

        cfg = cfg or self._cfg
        scan_usdt = getattr(cfg, "SCAN_USDT_MARKETS", True)
        scan_inr  = getattr(cfg, "SCAN_INR_MARKETS",  True)

        raw = self._get(f"{self._BASE}/exchange/v1/markets_details")
        if not raw:
            logger.error("markets_details fetch failed")
            return []

        markets = []
        usdt_n = inr_n = 0
        for m in raw:
            if str(m.get("status", "")).lower() != "active":
                continue
            base = str(m.get("base_currency_short_name", "")).upper()
            coin = str(m.get("target_currency_short_name", "")).upper()
            pair = m.get("pair", "")

            if not pair:
                # Construct fallback using ecode
                ecode = m.get("ecode", "")
                pair  = f"{ecode}-{coin}_{base}" if ecode else ""

            if not pair:
                continue

            if base == "USDT" and scan_usdt:
                m["quote"]       = "USDT"
                m["coin"]        = coin
                m["candle_pair"] = pair
                markets.append(m)
                usdt_n += 1
            elif base == "INR" and scan_inr:
                m["quote"]       = "INR"
                m["coin"]        = coin
                m["candle_pair"] = pair
                markets.append(m)
                inr_n += 1

        print(f"  Markets loaded: {usdt_n} USDT, {inr_n} INR")
        self._markets_cache = markets
        return markets

    # ── Ticker ────────────────────────────────────────────────────────────

    def get_ticker(self) -> dict:
        """
        Fetch ticker for all markets. Cached for 30 s.
        Returns dict keyed by coindcx_name (e.g. "BTCUSDT", "BTCINR").
        """
        if time.monotonic() - self._ticker_ts < 30 and self._ticker_cache:
            return self._ticker_cache
        data = self._get(f"{self._BASE}/exchange/ticker")
        if not data:
            logger.error("ticker fetch failed")
            return {}
        by_name = {item.get("market", ""): item for item in data}
        self._ticker_cache = by_name
        self._ticker_ts    = time.monotonic()
        return by_name

    # ── Candles ───────────────────────────────────────────────────────────

    def get_candles(
        self, candle_pair: str, interval: str, limit: int = 100
    ) -> Optional[pd.DataFrame]:
        """
        Fetch OHLCV candles for a single pair+interval.
        candle_pair comes directly from the 'pair' field in markets_details.
        Returns a sorted DataFrame or None on failure / thin data.
        """
        data = self._get(
            f"{self._PUBLIC}/market_data/candles",
            params={"pair": candle_pair, "interval": interval, "limit": limit},
        )

        if not data or not isinstance(data, list) or len(data) < 15:
            return None

        try:
            df = pd.DataFrame(data)
            # Normalise column names (API sometimes uses single-letter keys)
            renames = {
                "o": "open", "h": "high", "l": "low",
                "c": "close", "v": "volume",
                "t": "time", "ts": "time", "timestamp": "time",
            }
            df = df.rename(columns={k: v for k, v in renames.items() if k in df.columns})

            required = {"open", "high", "low", "close", "volume", "time"}
            if not required.issubset(df.columns):
                return None

            for col in required:
                df[col] = pd.to_numeric(df[col], errors="coerce")

            df["datetime"] = pd.to_datetime(df["time"], unit="ms", errors="coerce")
            df = df.dropna(subset=["open", "high", "low", "close"]).sort_values("time").reset_index(drop=True)
            return df if len(df) >= 20 else None

        except Exception as e:
            logger.error("Candle parse error for %s: %s", candle_pair, e)
            return None

    # ── Phase 1: pre-filter ───────────────────────────────────────────────

    def _prefilter(self, markets: list, ticker: dict, cfg) -> list:
        """
        Quick ticker-only pass. Returns list of
        (market_dict, ticker_dict, vol_24h, chg_24h).
        """
        min_vol_usdt = getattr(cfg, "MIN_VOLUME_USDT", 50_000)
        min_vol_inr  = getattr(cfg, "MIN_VOLUME_INR",  500_000)
        min_chg      = getattr(cfg, "MIN_24H_CHANGE",  3)
        max_chg      = getattr(cfg, "MAX_24H_CHANGE",  80)

        candidates = []
        for m in markets:
            name = m.get("coindcx_name", "")
            tk   = ticker.get(name, {})
            if not tk:
                continue
            try:
                price   = float(tk.get("last_price") or 0)
                vol     = float(tk.get("volume")     or 0)   # already in quote currency
                chg     = float(tk.get("change_24_hour") or 0)
            except (ValueError, TypeError):
                continue

            if price <= 0:
                continue

            # Volume threshold depends on quote currency
            min_vol = min_vol_usdt if m["quote"] == "USDT" else min_vol_inr
            if vol < min_vol:
                continue

            # Only coins with meaningful price movement (could be bearish too)
            if abs(chg) < min_chg:
                continue

            candidates.append((m, tk, vol, chg))

        return candidates

    # ── Main scan ─────────────────────────────────────────────────────────

    def scan(self, cfg=None) -> list:
        """
        Full scan pipeline. Returns a sorted list of signal dicts.
        """
        cfg = cfg or self._cfg
        primary_tf  = getattr(cfg, "CANDLE_INTERVAL_PRIMARY", "15m")
        candle_lim  = getattr(cfg, "CANDLE_LIMIT",             100)
        multi_tf_n  = getattr(cfg, "MULTI_TF_TOP_N",           5)
        multi_tfs   = getattr(cfg, "MULTI_TF_INTERVALS",       ["5m", "15m", "1h"])
        investment  = getattr(cfg, "INVESTMENT_AMOUNT",         1000)
        max_risk    = getattr(cfg, "MAX_RISK_PERCENT",          3.0)
        tp1m        = getattr(cfg, "TP1_MULT",                  1.5)
        tp2m        = getattr(cfg, "TP2_MULT",                  2.5)
        tp3m        = getattr(cfg, "TP3_MULT",                  4.0)

        # ── Fetch catalog + ticker ────────────────────────────────────────
        markets = self.get_markets(cfg)
        if not markets:
            print("  [ERROR] No markets returned. Check network connection.")
            return []

        ticker = self.get_ticker()
        if not ticker:
            print("  [ERROR] No ticker data. Check network connection.")
            return []

        # ── Phase 1: pre-filter ───────────────────────────────────────────
        candidates = self._prefilter(markets, ticker, cfg)
        total = len(candidates)
        if total == 0:
            print("  [WARN] Pre-filter returned 0 candidates.")
            print(f"         Check MIN_24H_CHANGE ({getattr(cfg,'MIN_24H_CHANGE',3)}%), "
                  f"MIN_VOLUME_USDT ({getattr(cfg,'MIN_VOLUME_USDT',50000)}), "
                  f"MIN_VOLUME_INR ({getattr(cfg,'MIN_VOLUME_INR',500000)})")
            return []

        print(f"\n  Phase 1 — {total} candidates after ticker filter")
        print(f"  Phase 2 — fetching {primary_tf} candles ...\n")

        # ── Phase 2: primary candle fetch + score ─────────────────────────
        scored: list[tuple[int, dict]] = []
        skipped = 0

        for idx, (m, tk, vol, chg) in enumerate(candidates):
            cpair     = m["candle_pair"]
            coin_name = f"{m['coin']}/{m['quote']}"

            if (idx + 1) % 10 == 0 or idx == 0:
                print(f"  [{idx+1:3}/{total}] {coin_name:<18} ...", end="\r")

            df = self.get_candles(cpair, primary_tf, candle_lim)
            if df is None:
                skipped += 1
                continue

            df = calculate_all_indicators(df, cfg)

            sig = build_signal(df, tk, coin_name, m["quote"], cfg)
            sig["candle_pair"] = cpair
            sig["market_name"] = m.get("coindcx_name", "")
            sig["dfs"]         = {primary_tf: df}   # stored for chart + multi-TF

            scored.append((sig["raw_score"], sig))

        # Sort by raw score descending
        scored.sort(key=lambda x: -x[0])
        print(f"\n  Phase 2 complete — analysed {len(scored)}, skipped {skipped}\n")

        if not scored:
            print("  [WARN] 0 coins analysed. Possible causes:")
            print("         - All candle fetches failed (network?)")
            print("         - All candles returned < 20 data points")
            return []

        # ── Phase 3: multi-TF for top N ──────────────────────────────────
        if multi_tf_n > 0 and len(scored) > 0:
            top_n = min(multi_tf_n, len(scored))
            print(f"  Phase 3 — multi-TF analysis for top {top_n} coins ...")

            for rank, (_, sig) in enumerate(scored[:top_n]):
                cpair = sig["candle_pair"]
                tf_dfs: dict[str, pd.DataFrame | None] = {}

                for tf in multi_tfs:
                    tf_dfs[tf] = self.get_candles(cpair, tf, candle_lim)
                    if tf_dfs[tf] is not None:
                        tf_dfs[tf] = calculate_all_indicators(tf_dfs[tf], cfg)

                # Re-run signal with full multi-TF context
                # (avoid bool(DataFrame) ambiguity with explicit None check)
                tk   = ticker.get(sig["market_name"], {})
                df15 = tf_dfs.get(primary_tf)
                if df15 is None:
                    df15 = sig["dfs"].get(primary_tf)
                new_sig = build_signal(df15, tk, sig["coin"], sig["market_type"], cfg, tf_dfs)

                # Keep metadata we already have
                new_sig["candle_pair"] = cpair
                new_sig["market_name"] = sig["market_name"]
                new_sig["dfs"]         = tf_dfs

                # Update trade setup with fresh data
                if new_sig["action"] in ("BUY",) and df15 is not None and len(df15) >= 10:
                    recent_lows = df15["low"].tail(10).tolist()
                    new_sig["trade_setup"] = full_setup(
                        new_sig["current_price"], recent_lows,
                        investment, max_risk, tp1m, tp2m, tp3m,
                    )

                scored[rank] = (new_sig["raw_score"], new_sig)

        # ── Trade setup for BUY signals outside top-N ────────────────────
        for i, (_, sig) in enumerate(scored):
            if sig.get("trade_setup") or sig["action"] not in ("BUY",):
                continue
            df = sig["dfs"].get(primary_tf)
            if df is not None and len(df) >= 10:
                recent_lows = df["low"].tail(10).tolist()
                sig["trade_setup"] = full_setup(
                    sig["current_price"], [], investment, max_risk, tp1m, tp2m, tp3m,
                )

        # Final sort: BUY first, then by confidence
        order = {"STRONG BUY": 0, "BUY": 1, "WATCH": 2, "AVOID": 3}
        results = [sig for _, sig in scored]
        results.sort(key=lambda s: (order.get(s["signal"], 9), -s["confidence"]))
        return results
