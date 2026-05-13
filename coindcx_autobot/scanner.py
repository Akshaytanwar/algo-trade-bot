"""
Market scanner: scans markets based on config.SCAN_PAIRS (INR or USDT or BOTH).
Prices stored as INR-equivalent. Stop loss calculated from ATR + swing low.
"""
import time

import config
from config import MIN_24H_CHANGE, MAX_24H_CHANGE, MIN_VOLUME_INR, TP1_RATIO, TP2_RATIO, TP3_RATIO
from logger import log_activity
from trader import fetch_markets, fetch_ticker, fetch_candles, USDT_TO_INR
from indicators import calculate_indicators, is_bullish, calculate_score


def scan_all_markets() -> list:
    scan_pairs = getattr(config, "SCAN_PAIRS", "INR")
    log_activity("scan", f"🔍 Scanning {scan_pairs} markets...", "blue")

    raw_markets = fetch_markets()
    if not raw_markets:
        log_activity("error", "❌ Could not fetch markets", "red")
        return []

    # Filter by configured scan pairs
    valid_quotes = {"INR", "USDT"} if scan_pairs == "BOTH" else {scan_pairs}
    active_markets = [
        m for m in raw_markets
        if str(m.get("base_currency_short_name", "")).upper() in valid_quotes
        and m.get("status", "").lower() == "active"
    ]

    counts = {q: sum(1 for m in active_markets
                     if str(m.get("base_currency_short_name","")).upper() == q)
              for q in valid_quotes}
    log_activity("scan", f"📊 {counts} active markets", "blue")

    ticker = fetch_ticker()
    if not ticker:
        log_activity("error", "❌ Could not fetch ticker", "red")
        return []

    # ── Pre-filter ────────────────────────────────────────────────────────────
    seen_coins: dict = {}
    for m in active_markets:
        name  = m.get("coindcx_name", "")
        pair  = m.get("pair", "")
        quote = str(m.get("base_currency_short_name", "")).upper()
        coin  = str(m.get("target_currency_short_name", "")).upper()
        if not name or not pair or not coin:
            continue

        tick = ticker.get(name, {})
        if not tick:
            continue

        try:
            price  = float(tick.get("last_price", 0) or 0)
            vol_b  = float(tick.get("volume", 0) or 0)
            change = float(tick.get("change_24_hour", 0) or 0)
        except Exception:
            continue

        if price <= 0:
            continue

        mult      = USDT_TO_INR if quote == "USDT" else 1.0
        price_inr = price * mult
        vol_inr   = vol_b * price_inr

        if vol_inr < MIN_VOLUME_INR:
            continue
        if change < MIN_24H_CHANGE or change > MAX_24H_CHANGE:
            continue

        candidate = {
            "symbol":    name,
            "pair_id":   pair,
            "market":    name,
            "coin":      coin,
            "quote":     quote,
            "change":    change,
            "volume":    vol_inr,
            "price":     price_inr,   # always INR-equivalent
            "price_raw": price,
            "mult":      mult,
        }

        # Prefer INR version; break ties by volume
        if coin not in seen_coins:
            seen_coins[coin] = candidate
        elif quote == "INR" and seen_coins[coin]["quote"] == "USDT":
            seen_coins[coin] = candidate
        elif seen_coins[coin]["quote"] == quote and vol_inr > seen_coins[coin]["volume"]:
            seen_coins[coin] = candidate

    candidates = list(seen_coins.values())
    log_activity("scan", f"✅ Pre-filtered: {len(candidates)} candidates", "blue")

    # ── Deep analysis ─────────────────────────────────────────────────────────
    signals = []
    for i, c in enumerate(candidates):
        log_activity("scan",
                     f"[{i+1}/{len(candidates)}] {c['coin']} ({c['quote']})", "white")
        try:
            sig = _deep_analyze(c)
            if sig and sig["score"] >= 30:
                signals.append(sig)
        except Exception as e:
            log_activity("error", f"❌ {c['symbol']}: {e}", "red")
        time.sleep(0.15)

    signals.sort(key=lambda x: x["confidence"], reverse=True)
    log_activity("scan", f"🎯 Scan done: {len(signals)} signals", "green")
    return signals


def _calculate_atr_sl(candles: list, entry_price: float) -> float:
    """ATR + swing-low based dynamic stop loss."""
    if not candles:
        return entry_price * 0.97

    lows_10  = [c["low"]  for c in candles[-10:]]
    highs_20 = [c["high"] for c in candles[-20:]]
    lows_20  = [c["low"]  for c in candles[-20:]]

    # Swing low SL (just below recent low)
    swing_sl = min(lows_10) * 0.998 if lows_10 else entry_price * 0.97

    # ATR = average of (high - low) over last 20 candles
    if len(highs_20) == len(lows_20) and highs_20:
        atr    = sum(h - l for h, l in zip(highs_20, lows_20)) / len(highs_20)
        atr_sl = entry_price - (atr * 2.0)
    else:
        atr_sl = entry_price * 0.97

    # Use the tighter (higher) stop
    sl = max(swing_sl, atr_sl)

    # Hard cap: never more than 5% below entry
    sl = max(sl, entry_price * 0.95)
    return round(sl, 6)


def _deep_analyze(candidate: dict) -> dict | None:
    pair = candidate["pair_id"]
    mult = candidate.get("mult", 1.0)

    c15m = fetch_candles(pair, "15m", 100)
    c5m  = fetch_candles(pair, "5m",  50)
    c1h  = fetch_candles(pair, "1h",  50)

    if not c15m or len(c15m) < 30:
        return None

    # Scale OHLC to INR for USDT pairs
    def scale(candles, m):
        if m == 1.0:
            return candles
        return [{**c, "open": c["open"]*m, "high": c["high"]*m,
                 "low": c["low"]*m, "close": c["close"]*m} for c in candles]

    c15m_s = scale(c15m, mult)
    c5m_s  = scale(c5m,  mult) if c5m  else None
    c1h_s  = scale(c1h,  mult) if c1h  else None

    ind15 = calculate_indicators(c15m_s)
    ind5  = calculate_indicators(c5m_s) if c5m_s else None
    ind1h = calculate_indicators(c1h_s) if c1h_s else None

    if not ind15:
        return None

    score = calculate_score(ind15, candidate["change"])

    bull_count = sum(1 for ind in [ind5, ind15, ind1h] if ind and is_bullish(ind))
    tf_agree   = round(bull_count / 3 * 100, 0)
    confidence = round(score * 0.6 + tf_agree * 0.4, 1)

    price = candidate["price"]   # already INR-equivalent
    entry = price * 1.001

    # Dynamic ATR-based stop loss
    sl   = _calculate_atr_sl(c15m_s, entry)
    risk = max(entry - sl, entry * 0.001)

    return {
        "symbol":       candidate["symbol"],
        "coin":         candidate["coin"],
        "market":       candidate["market"],
        "quote":        candidate["quote"],
        "price":        price,
        "entry":        round(entry, 6),
        "stop_loss":    sl,
        "tp1":          round(entry + risk * TP1_RATIO, 6),
        "tp2":          round(entry + risk * TP2_RATIO, 6),
        "tp3":          round(entry + risk * TP3_RATIO, 6),
        "score":        score,
        "confidence":   confidence,
        "tf_agreement": tf_agree,
        "rsi":          ind15["rsi"],
        "macd_bullish": ind15["macd_bullish"],
        "vol_spike":    ind15["vol_spike"],
        "change_24h":   candidate["change"],
        "volume_inr":   candidate["volume"],
        "tf_5m":        "bullish" if ind5  and is_bullish(ind5)  else "bearish",
        "tf_15m":       "bullish" if ind15 and is_bullish(ind15) else "bearish",
        "tf_1h":        "bullish" if ind1h and is_bullish(ind1h) else "bearish",
    }
