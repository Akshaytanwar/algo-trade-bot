"""
Signal scoring, classification, and action logic.

Score breakdown (0-100):
  +20 RSI 40-65
  +15 MACD bullish crossover (last 5 candles)
  +15 Price above EMA20 AND EMA50
  +10 Volume > 1.5x average
  +10 Higher-highs + higher-lows structure
  +10 Price near lower BB (bounce setup)
  +10 EMA9 crossed above EMA20 (last 5 candles)
  +5  24h change 5-30%  (early move, room to run)
  +5  BB squeeze < 2%   (breakout pending)
"""
import numpy as np
from indicators import macd_cross, ema_cross, hh_hl


CRITERIA = {
    "rsi_ok":    20,
    "macd_bull": 15,
    "above_emas":15,
    "vol_spike": 10,
    "hh_hl":     10,
    "bb_bounce": 10,
    "ema9_cross":10,
    "early_move": 5,
    "bb_squeeze": 5,
}
MAX_SCORE = sum(CRITERIA.values())   # 100


# ── Scoring ───────────────────────────────────────────────────────────────────

def score(df15m, ticker: dict) -> tuple[int, dict]:
    """Returns (raw_score 0-100, met_dict)."""
    met = {k: False for k in CRITERIA}
    if df15m is None or len(df15m) < 30:
        return 0, met

    last = df15m.iloc[-1]

    def sf(k):
        try:  return float(ticker.get(k) or 0)
        except: return 0.0

    chg = sf("change_24_hour")
    r   = float(last.get("rsi",  50))
    vr  = float(last.get("vr",   1.0))
    a20 = bool(last.get("a20", False))
    a50 = bool(last.get("a50", False))

    met["rsi_ok"]    = 40 <= r <= 65
    if "macd_l" in df15m.columns:
        met["macd_bull"] = macd_cross(df15m["macd_l"], df15m["macd_s"], 5, True)
    met["above_emas"] = a20 and a50
    met["vol_spike"]  = vr >= 1.5
    if "high" in df15m.columns:
        met["hh_hl"] = hh_hl(df15m["high"], df15m["low"], 5)
    if "bb_lo" in df15m.columns:
        c  = float(last["close"])
        lb = float(last.get("bb_lo", 0))
        met["bb_bounce"] = lb > 0 and 0 <= (c - lb) / lb <= 0.015
    if "ema9" in df15m.columns and "ema20" in df15m.columns:
        met["ema9_cross"] = ema_cross(df15m["ema9"], df15m["ema20"], 5)
    met["early_move"] = 5 <= chg <= 30
    if "bb_wid" in df15m.columns:
        met["bb_squeeze"] = float(last.get("bb_wid", 1)) < 0.02

    raw = sum(CRITERIA[k] for k, v in met.items() if v)
    return raw, met


def short_score(df15m, ticker: dict) -> tuple[int, dict]:
    """Score short opportunity (0-100). Higher = stronger short signal."""
    smet = {k: False for k in
            ["strong_neg", "rsi_high", "macd_bear", "below_emas", "vol_spike"]}
    if df15m is None or len(df15m) < 20:
        return 0, smet

    last = df15m.iloc[-1]
    try:
        chg = float(ticker.get("change_24_hour") or 0)
        rsi = float(last.get("rsi",  50))
        vr  = float(last.get("vr",   1.0))

        smet["strong_neg"]  = chg < -5
        smet["rsi_high"]    = rsi > 60
        if "macd_l" in df15m.columns:
            smet["macd_bear"] = macd_cross(df15m["macd_l"], df15m["macd_s"], 5, False)
        smet["below_emas"]  = (not bool(last.get("a20", True)) and
                               not bool(last.get("a50", True)))
        smet["vol_spike"]   = vr >= 1.5
    except Exception:
        pass

    weights = {"strong_neg": 25, "rsi_high": 20, "macd_bear": 25,
               "below_emas": 20, "vol_spike": 10}
    raw = sum(weights[k] for k, v in smet.items() if v)
    return raw, smet


# ── Classification ────────────────────────────────────────────────────────────

def classify(raw: int) -> str:
    """Simple classification for pre-sorting (Phase 2). No context checks."""
    if raw >= 70: return "STRONG BUY"
    if raw >= 55: return "BUY"
    if raw >= 40: return "WATCH"
    return "AVOID"


def classify_full(raw: int, chg24: float, conf: int, tf_agree: int,
                  rsi: float, sh_raw: int) -> str:
    """
    Full classification used in final output.
    Applies all rules from Fix 1 / Fix 7.
    """
    # Pumped already → no entry
    if chg24 > 60:
        return "AVOID"

    # Negative day → check for short opportunity
    if chg24 < -3:
        if sh_raw >= 50:
            return "SHORT"
        return "AVOID"

    # Require TF agreement AND confidence for BUY signals
    if raw >= 70 and conf >= 75 and tf_agree >= 66 and chg24 >= 0:
        return "STRONG BUY"
    if raw >= 55 and conf >= 65 and tf_agree >= 66 and chg24 >= 0:
        return "BUY"
    if raw >= 40:
        return "WATCH"
    return "AVOID"


# ── Action now ────────────────────────────────────────────────────────────────

def action_now(label: str, conf: int, tf_agree: int,
               met: dict, rsi: float, vr: float,
               chg24: float, sf_flags: dict) -> str:
    """
    Immediate action recommendation for the action column.
    Returns: BUY NOW | HOLD | SELL NOW | SHORT NOW | WAIT | AVOID
    """
    # SELL NOW — exit / don't enter
    if (rsi > 75 or
            sf_flags.get("rsi_ob") or
            sf_flags.get("macd_bear") or
            sf_flags.get("vol_div") or
            chg24 > 50):
        return "SELL NOW"

    if label == "SHORT":
        return "SHORT NOW"

    if label in ("STRONG BUY", "BUY"):
        # BUY NOW: fresh entry conditions
        if conf >= 70 and tf_agree >= 66 and rsi < 65 and met.get("macd_bull"):
            return "BUY NOW"
        # HOLD: already in trade (RSI climbed, still healthy)
        if 60 <= rsi <= 75:
            return "HOLD"
        return "BUY NOW"   # conf/tf may be lower but signal is valid

    if label == "WATCH":
        return "WAIT"

    return "AVOID"


# ── Sell flags ────────────────────────────────────────────────────────────────

def sell_flags(df15m, ticker: dict) -> dict:
    flags = dict(rsi_ob=False, pumped=False, macd_bear=False,
                 below_emas=False, vol_div=False)
    if df15m is None or len(df15m) < 20:
        return flags
    last = df15m.iloc[-1]
    try:
        flags["rsi_ob"]     = float(last.get("rsi", 50)) > 75
        flags["pumped"]     = float(ticker.get("change_24_hour") or 0) > 60
        if "macd_l" in df15m.columns:
            flags["macd_bear"]  = macd_cross(df15m["macd_l"], df15m["macd_s"], 5, False)
        flags["below_emas"] = (not bool(last.get("a20", True)) and
                               not bool(last.get("a50", True)))
        if len(df15m) >= 5:
            t = df15m.tail(5)
            flags["vol_div"] = (float(t["close"].iloc[-1]) > float(t["close"].iloc[0]) and
                                float(t["volume"].iloc[-1]) < float(t["volume"].iloc[0]))
    except Exception:
        pass
    return flags


# ── Why / What-to-do ──────────────────────────────────────────────────────────

def why_signals(met: dict, rsi: float, vr: float, tf_agree: int,
                chg24: float, label: str) -> list:
    """Build human-readable reason list for the detail modal."""
    reasons = []

    # RSI
    if rsi >= 70:
        reasons.append({"ok": False,
                        "text": f"RSI = {rsi:.0f} (overbought — risk of reversal)"})
    elif rsi <= 35:
        reasons.append({"ok": True,
                        "text": f"RSI = {rsi:.0f} (oversold — potential bounce)"})
    else:
        reasons.append({"ok": True,
                        "text": f"RSI = {rsi:.0f} (healthy — room to grow)"})

    # MACD
    if met.get("macd_bull"):
        reasons.append({"ok": True,  "text": "MACD just turned bullish"})
    else:
        reasons.append({"ok": False, "text": "MACD not yet bullish"})

    # Volume
    if vr >= 2.0:
        reasons.append({"ok": True,
                        "text": f"Volume {vr:.1f}x above average (strong interest)"})
    elif vr >= 1.5:
        reasons.append({"ok": True,
                        "text": f"Volume {vr:.1f}x above average"})
    else:
        reasons.append({"ok": False,
                        "text": f"Volume low ({vr:.1f}x average)"})

    # EMA position
    if met.get("above_emas"):
        reasons.append({"ok": True,  "text": "Price above EMA20 & EMA50 (uptrend)"})
    else:
        reasons.append({"ok": False, "text": "Price below key moving averages"})

    # TF agreement
    if tf_agree >= 66:
        reasons.append({"ok": True,
                        "text": f"{tf_agree}% timeframes agree (strong alignment)"})
    elif tf_agree >= 33:
        reasons.append({"ok": None,
                        "text": f"Only {tf_agree}% timeframes agree (weak)"})
    else:
        reasons.append({"ok": False,
                        "text": f"Only {tf_agree}% timeframes agree (very weak)"})

    # 24h change
    if 5 <= chg24 <= 30:
        reasons.append({"ok": True,
                        "text": f"+{chg24:.1f}% today (early move, room to run)"})
    elif chg24 > 30:
        reasons.append({"ok": False,
                        "text": f"+{chg24:.1f}% today (already pumped, risky entry)"})
    elif chg24 < -3:
        reasons.append({"ok": False,
                        "text": f"{chg24:.1f}% today (downtrend — short candidate)"})

    # Structure
    if met.get("hh_hl"):
        reasons.append({"ok": True,  "text": "Higher highs & lows (healthy uptrend)"})
    if met.get("bb_bounce"):
        reasons.append({"ok": True,  "text": "Price near lower Bollinger Band (bounce zone)"})
    if met.get("bb_squeeze"):
        reasons.append({"ok": True,  "text": "Bollinger Bands squeezed (breakout imminent)"})

    return reasons


def what_to_do(label: str, setup: dict, is_short: bool = False) -> dict:
    """Structured trade plan for the detail modal."""
    if is_short:
        return {
            "is_short":   True,
            "entry_low":  setup.get("entry_low",  0),
            "entry_high": setup.get("entry_high", 0),
            "sl":         setup.get("sl",         0),
            "tp1":        setup.get("tp1",        0),
            "tp2":        setup.get("tp2",        0),
            "tp3":        setup.get("tp3",        0),
            "warning":    "⚠️ Shorting on CoinDCX requires a Margin / Futures account.",
        }
    return {
        "is_short":   False,
        "entry_low":  setup.get("entry_low",  0),
        "entry_high": setup.get("entry_high", 0),
        "sl":         setup.get("sl",         0),
        "tp1":        setup.get("tp1",        0),
        "tp2":        setup.get("tp2",        0),
        "tp3":        setup.get("tp3",        0),
        "warning":    "",
    }


# ── Full signal builder ───────────────────────────────────────────────────────

def build(df15m, ticker: dict, coin: str, market: str,
          tf_dfs: dict = None, cfg=None) -> dict:
    """Full signal dict ready for JSON serialisation."""
    from indicators import tf_score
    from calculator import full_setup, short_setup

    def sf(k, d=0.0):
        try:  return float(ticker.get(k) or d)
        except: return d

    price  = sf("last_price")
    chg24  = sf("change_24_hour")
    vol24  = sf("volume")

    raw, met    = score(df15m, ticker)
    sf_flags    = sell_flags(df15m, ticker)

    # Multi-TF
    tf_res = {}
    if tf_dfs:
        for tf, df in tf_dfs.items():
            s = tf_score(df) if df is not None else 50
            tf_res[tf] = "bullish" if s >= 60 else ("bearish" if s <= 40 else "neutral")

    bull_tf  = sum(1 for v in tf_res.values() if v == "bullish")
    tf_agree = int(bull_tf / len(tf_res) * 100) if tf_res else 0

    # Confidence blending
    conf = min(100, int(raw * 0.6 + tf_agree * 0.4))

    # Short scoring
    sh_raw, sh_met = short_score(df15m, ticker)

    # RSI / VR for action logic
    last  = df15m.iloc[-1] if df15m is not None and len(df15m) else {}
    rsi_v = float(last.get("rsi", 50)) if hasattr(last, "get") else 50.0
    vr_v  = float(last.get("vr",  1.0)) if hasattr(last, "get") else 1.0

    # Full classification (Fix 1 / Fix 7)
    label = classify_full(raw, chg24, conf, tf_agree, rsi_v, sh_raw)

    is_short = label == "SHORT"
    action   = "BUY" if label in ("STRONG BUY", "BUY") else label

    # Action now (Fix 2 / Fix 4)
    act_now = action_now(label, conf, tf_agree, met, rsi_v, vr_v, chg24, sf_flags)

    # Trade setup
    entry = price * 1.001
    setup = {}
    if df15m is not None and len(df15m) >= 10:
        if is_short:
            highs = df15m["high"].tail(10).tolist()
            setup = short_setup(
                entry, highs,
                getattr(cfg, "INVESTMENT_AMOUNT", 100),
                getattr(cfg, "MAX_RISK_PERCENT", 3.0),
                getattr(cfg, "TP1_MULT", 1.5),
                getattr(cfg, "TP2_MULT", 2.5),
                getattr(cfg, "TP3_MULT", 4.0),
            )
        else:
            lows = df15m["low"].tail(10).tolist()
            setup = full_setup(
                entry, lows,
                getattr(cfg, "INVESTMENT_AMOUNT", 100),
                getattr(cfg, "MAX_RISK_PERCENT", 3.0),
                getattr(cfg, "TP1_MULT", 1.5),
                getattr(cfg, "TP2_MULT", 2.5),
                getattr(cfg, "TP3_MULT", 4.0),
            )

    macd_ok  = bool(met.get("macd_bull", False))
    priority = (raw >= getattr(cfg, "STRONG_BUY_SCORE", 70) and
                chg24 <= 25 and vr_v >= 1.5 and not is_short)

    # Why / What to do (Fix 5)
    why   = why_signals(met, rsi_v, vr_v, tf_agree, chg24, label)
    trade = what_to_do(label, setup, is_short)

    return dict(
        symbol        = coin.split("/")[0],
        market        = market,
        price         = price,
        change_24h    = chg24,
        volume_24h    = vol24,
        signal        = label,
        action        = action,
        action_now    = act_now,
        is_short      = is_short,
        confidence    = conf,
        score         = raw,
        short_score   = sh_raw,
        priority      = priority,
        rsi           = rsi_v,
        macd_signal   = "bullish" if macd_ok else "bearish",
        above_ema20   = bool(met.get("above_emas")),
        above_ema50   = bool(met.get("above_emas")),
        volume_spike  = bool(met.get("vol_spike")),
        sell_flags    = sf_flags,
        met           = met,
        sh_met        = sh_met,
        tf_5m         = tf_res.get("5m",  "neutral"),
        tf_15m        = tf_res.get("15m", "neutral"),
        tf_1h         = tf_res.get("1h",  "neutral"),
        tf_agreement  = tf_agree,
        # Trade setup
        entry_low     = setup.get("entry_low",  price),
        entry_high    = setup.get("entry_high", price),
        stop_loss     = setup.get("sl",         price * (1.03 if is_short else 0.97)),
        tp1           = setup.get("tp1",        price * (0.95 if is_short else 1.05)),
        tp2           = setup.get("tp2",        price * (0.90 if is_short else 1.10)),
        tp3           = setup.get("tp3",        price * (0.85 if is_short else 1.15)),
        risk_reward   = round(setup.get("rr3", 4.0), 1),
        investment    = setup.get("investment", 100),
        quantity      = round(setup.get("qty", 0), 4),
        max_loss      = round(-abs(setup.get("max_loss", 0)), 2),
        profit_tp1    = round(setup.get("profit_tp1", 0), 2),
        profit_tp2    = round(setup.get("profit_tp2", 0), 2),
        profit_tp3    = round(setup.get("profit_tp3", 0), 2),
        why_signals   = why,
        trade_plan    = trade,
    )
