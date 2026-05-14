"""
Signal Generation — point-based scoring system (0-100).

Each bullish condition adds a weighted amount to the signal score.
Multi-timeframe agreement is blended in by the scanner after the
primary score is computed.
"""

import numpy as np
import logging
from indicators import (
    macd_crossover, ema_crossover,
    higher_highs_higher_lows, price_near_lower_bb,
    bb_squeeze, timeframe_bullish_score,
)

logger = logging.getLogger(__name__)


# ── Score breakdown ───────────────────────────────────────────────────────────
#  Each key maps to (points, label shown in the dashboard)
CRITERIA_WEIGHTS = {
    "rsi_healthy":       (20, "RSI 40–65 (healthy zone)"),
    "macd_bull_cross":   (15, "MACD bullish crossover <5 candles"),
    "above_ema20_50":    (15, "Price above EMA20 & EMA50"),
    "volume_spike":      (10, "Volume >1.5× average"),
    "hh_hl_structure":   (10, "Higher-highs + higher-lows"),
    "bb_bounce":         (10, "Bouncing off lower Bollinger Band"),
    "ema9_cross_ema20":  (10, "EMA9 crossed above EMA20"),
    "early_move_24h":    (5,  "24h change 5–30% (early move)"),
    "bb_squeeze":        (5,  "BB squeeze — breakout pending"),
}
MAX_SCORE = sum(v[0] for v in CRITERIA_WEIGHTS.values())  # 100


def evaluate(df15m, ticker: dict, cfg=None) -> dict:
    """
    Evaluate all signal criteria on the 15m DataFrame and return a result dict.

    Returns
    -------
    {
      "raw_score"  : int 0-100,
      "met"        : dict of {criterion: bool},
      "details"    : dict of {criterion: label},
      "sell_flags" : dict of bearish warnings,
    }
    """
    met  = {k: False for k in CRITERIA_WEIGHTS}
    sell = {
        "rsi_overbought":    False,
        "already_pumped":    False,
        "macd_bear_cross":   False,
        "below_emas":        False,
        "vol_divergence":    False,
    }
    result = {"raw_score": 0, "met": met, "details": CRITERIA_WEIGHTS, "sell_flags": sell}

    if df15m is None or len(df15m) < 30:
        return result

    last = df15m.iloc[-1]

    # Helper safe-float reader
    def sf(key, default=0.0):
        try:
            return float(ticker.get(key) or default)
        except (ValueError, TypeError):
            return default

    chg24    = sf("change_24_hour")
    rsi_val  = float(last.get("rsi", 50))
    vol_r    = float(last.get("vol_ratio", 1.0))
    hist     = float(last.get("macd_hist", 0))

    # ── SELL / AVOID flags (checked first) ───────────────────────────────
    sell["rsi_overbought"] = rsi_val > 78
    sell["already_pumped"] = chg24 > 80
    sell["macd_bear_cross"] = macd_crossover(
        df15m["macd"], df15m["macd_sig"], lookback=5, bullish=False
    )
    above20 = bool(last.get("above_ema20", True))
    above50 = bool(last.get("above_ema50", True))
    sell["below_emas"] = not above20 and not above50

    # Volume divergence: price rising but volume shrinking over last 5 candles
    if len(df15m) >= 5:
        tail = df15m.tail(5)
        price_up = float(tail["close"].iloc[-1]) > float(tail["close"].iloc[0])
        vol_down = float(tail["volume"].iloc[-1]) < float(tail["volume"].iloc[0])
        sell["vol_divergence"] = price_up and vol_down

    # If hard SELL conditions are true, return low score immediately
    if sell["rsi_overbought"] or sell["already_pumped"]:
        result["sell_flags"] = sell
        return result

    # ── BUY scoring ───────────────────────────────────────────────────────

    # +20: RSI 40–65
    met["rsi_healthy"] = 40 <= rsi_val <= 65

    # +15: MACD bullish crossover in last 5 candles
    if "macd" in df15m.columns and "macd_sig" in df15m.columns:
        met["macd_bull_cross"] = macd_crossover(
            df15m["macd"], df15m["macd_sig"], lookback=5, bullish=True
        )

    # +15: Price above EMA20 AND EMA50
    met["above_ema20_50"] = above20 and above50

    # +10: Volume spike (> 1.5× average)
    met["volume_spike"] = vol_r >= 1.5

    # +10: Higher-highs + higher-lows structure
    if "high" in df15m.columns and "low" in df15m.columns:
        met["hh_hl_structure"] = higher_highs_higher_lows(
            df15m["high"], df15m["low"], window=5
        )

    # +10: Price bouncing from lower BB (within 1.5 % above lower band)
    if "bb_lower" in df15m.columns:
        met["bb_bounce"] = price_near_lower_bb(df15m["close"], df15m["bb_lower"], 0.015)

    # +10: EMA9 crossed above EMA20 in last 5 candles
    if "ema9" in df15m.columns and "ema20" in df15m.columns:
        met["ema9_cross_ema20"] = ema_crossover(df15m["ema9"], df15m["ema20"], lookback=5)

    # +5: 24h change between 5 and 30% (early-stage move, room left)
    met["early_move_24h"] = 5 <= chg24 <= 30

    # +5: BB squeeze — width < 2% (tight consolidation, breakout pending)
    if "bb_upper" in df15m.columns and "bb_lower" in df15m.columns and "bb_mid" in df15m.columns:
        met["bb_squeeze"] = bb_squeeze(
            df15m["bb_upper"], df15m["bb_lower"], df15m["bb_mid"], threshold=0.02
        )

    # Compute raw score
    raw = sum(CRITERIA_WEIGHTS[k][0] for k, v in met.items() if v)
    result["raw_score"]  = raw
    result["met"]        = met
    result["sell_flags"] = sell
    return result


def classify(raw_score: int, cfg=None) -> tuple[str, str]:
    """
    Map a raw score to (signal_label, action).
    Returns e.g. ("STRONG BUY", "BUY") or ("WATCH", "WATCH").
    """
    strong = getattr(cfg, "STRONG_BUY_SCORE", 70)
    buy    = getattr(cfg, "BUY_SCORE",        55)
    watch  = getattr(cfg, "WATCH_SCORE",      40)

    if raw_score >= strong:
        return "STRONG BUY", "BUY"
    if raw_score >= buy:
        return "BUY", "BUY"
    if raw_score >= watch:
        return "WATCH", "WATCH"
    return "AVOID", "AVOID"


def is_high_priority(raw_score: int, chg24: float, vol_ratio: float,
                     rsi_val: float, cfg=None) -> bool:
    """
    HIGH PRIORITY if:
    - Score >= HP_MIN_SCORE
    - Volume spike > HP_VOLUME_MULTIPLIER
    - 24h change < HP_MAX_24H_CHANGE (still room to run)
    OR RSI recovering from oversold
    """
    hp_score = getattr(cfg, "HP_MIN_SCORE",         70)
    hp_chg   = getattr(cfg, "HP_MAX_24H_CHANGE",    25)
    hp_vol   = getattr(cfg, "HP_VOLUME_MULTIPLIER", 2.0)

    score_ok  = raw_score >= hp_score
    vol_ok    = vol_ratio  >= hp_vol
    chg_ok    = chg24      <= hp_chg
    return score_ok and (vol_ok or chg_ok)


def build_signal(
    df15m,
    ticker: dict,
    coin_name: str,
    market_type: str,
    cfg=None,
    tf_dfs: dict = None,    # optional {tf: df} for multi-timeframe
) -> dict:
    """
    Full signal generation for one coin.

    Returns a comprehensive signal dict ready for the display layer.
    """
    result = {
        "coin":         coin_name,
        "market_type":  market_type,      # "USDT" or "INR"
        "signal":       "AVOID",
        "action":       "AVOID",
        "priority":     "NORMAL",
        "raw_score":    0,
        "confidence":   0,
        "tf_agreement": 0,
        "tf_analysis":  {},
        "current_price": 0.0,
        "change_24h":    0.0,
        "volume_24h":    0.0,
        "vol_ratio_15m": 1.0,
        "rsi_15m":       50.0,
        "met":           {},
        "sell_flags":    {},
        "trade_setup":   {},
    }

    # Safe ticker extraction
    def sf(key, default=0.0):
        try:
            return float(ticker.get(key) or default)
        except (ValueError, TypeError):
            return default

    result["current_price"] = sf("last_price")
    result["change_24h"]    = sf("change_24_hour")
    result["volume_24h"]    = sf("volume")

    if df15m is None or len(df15m) < 30:
        return result

    last = df15m.iloc[-1]
    result["rsi_15m"]       = float(last.get("rsi", 50))
    result["vol_ratio_15m"] = float(last.get("vol_ratio", 1.0))

    # ── Primary score on 15m ─────────────────────────────────────────────
    eval_result = evaluate(df15m, ticker, cfg)
    raw   = eval_result["raw_score"]
    label, action = classify(raw, cfg)

    result["raw_score"]  = raw
    result["signal"]     = label
    result["action"]     = action
    result["met"]        = eval_result["met"]
    result["sell_flags"] = eval_result["sell_flags"]

    # ── Multi-timeframe agreement ─────────────────────────────────────────
    tf_scores = {}
    if tf_dfs:
        for tf, df in tf_dfs.items():
            if df is not None and len(df) >= 20:
                score = timeframe_bullish_score(df)
                if score >= 60:
                    sig = "BULLISH"
                elif score <= 40:
                    sig = "BEARISH"
                else:
                    sig = "NEUTRAL"
                tf_scores[tf] = {"score": score, "signal": sig}
        result["tf_analysis"] = tf_scores

    bull_count = sum(1 for v in tf_scores.values() if v["signal"] == "BULLISH")
    total_tf   = len(tf_scores) if tf_scores else 1
    tf_agree   = int(bull_count / total_tf * 100)
    result["tf_agreement"] = tf_agree

    # Final confidence blends signal score and TF agreement
    confidence = int(raw * 0.6 + tf_agree * 0.4)
    result["confidence"] = min(100, confidence)

    # ── High priority flag ────────────────────────────────────────────────
    result["priority"] = "HIGH" if is_high_priority(
        raw, result["change_24h"], result["vol_ratio_15m"], result["rsi_15m"], cfg
    ) else "NORMAL"

    return result
