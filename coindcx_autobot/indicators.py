import numpy as np
import pandas as pd

try:
    import ta
    _TA_AVAILABLE = True
except ImportError:
    _TA_AVAILABLE = False


def _ema(values: np.ndarray, period: int) -> np.ndarray:
    """Exponential moving average (pure numpy fallback)."""
    out = np.full_like(values, np.nan, dtype=float)
    k = 2.0 / (period + 1)
    for i, v in enumerate(values):
        if np.isnan(v):
            continue
        if np.isnan(out[i - 1]) if i > 0 else True:
            out[i] = v
        else:
            out[i] = v * k + out[i - 1] * (1 - k)
    return out


def _rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
    delta = np.diff(closes)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    avg_gain = np.full(len(closes), np.nan)
    avg_loss = np.full(len(closes), np.nan)
    if len(gains) < period:
        return avg_gain
    avg_gain[period] = np.mean(gains[:period])
    avg_loss[period] = np.mean(losses[:period])
    for i in range(period + 1, len(closes)):
        avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gains[i - 1]) / period
        avg_loss[i] = (avg_loss[i - 1] * (period - 1) + losses[i - 1]) / period
    rs = np.where(avg_loss == 0, np.inf, avg_gain / avg_loss)
    rsi = 100 - (100 / (1 + rs))
    rsi[:period] = np.nan
    return rsi


def calculate_indicators(candles: list) -> dict | None:
    if not candles or len(candles) < 26:
        return None

    closes  = np.array([float(c["close"])  for c in candles], dtype=float)
    highs   = np.array([float(c["high"])   for c in candles], dtype=float)
    lows    = np.array([float(c["low"])    for c in candles], dtype=float)
    volumes = np.array([float(c["volume"]) for c in candles], dtype=float)

    # ── RSI ───────────────────────────────────────────────────────────────────
    if _TA_AVAILABLE:
        s = pd.Series(closes)
        rsi_vals = ta.momentum.RSIIndicator(s, window=14).rsi().values
    else:
        rsi_vals = _rsi(closes, 14)

    # ── MACD ──────────────────────────────────────────────────────────────────
    if _TA_AVAILABLE:
        s = pd.Series(closes)
        macd_obj  = ta.trend.MACD(s, window_slow=26, window_fast=12, window_sign=9)
        macd_line = macd_obj.macd().values
        sig_line  = macd_obj.macd_signal().values
        histogram = macd_obj.macd_diff().values
    else:
        ema12     = _ema(closes, 12)
        ema26     = _ema(closes, 26)
        macd_line = ema12 - ema26
        sig_line  = _ema(macd_line, 9)
        histogram = macd_line - sig_line

    # Bullish MACD crossover in last 5 candles
    macd_cross = False
    for i in range(-5, -1):
        try:
            if (not np.isnan(macd_line[i]) and not np.isnan(macd_line[i - 1]) and
                    not np.isnan(sig_line[i]) and not np.isnan(sig_line[i - 1])):
                if macd_line[i] > sig_line[i] and macd_line[i - 1] <= sig_line[i - 1]:
                    macd_cross = True
                    break
        except Exception:
            pass

    # ── EMAs ──────────────────────────────────────────────────────────────────
    if _TA_AVAILABLE:
        s     = pd.Series(closes)
        ema9  = ta.trend.EMAIndicator(s, window=9).ema_indicator().values
        ema20 = ta.trend.EMAIndicator(s, window=20).ema_indicator().values
        ema50 = ta.trend.EMAIndicator(s, window=50).ema_indicator().values
    else:
        ema9  = _ema(closes, 9)
        ema20 = _ema(closes, 20)
        ema50 = _ema(closes, 50)

    # ── Bollinger Bands ────────────────────────────────────────────────────────
    if _TA_AVAILABLE:
        s  = pd.Series(closes)
        bb = ta.volatility.BollingerBands(s, window=20, window_dev=2)
        bbu = bb.bollinger_hband().values
        bbl = bb.bollinger_lband().values
        bbm = bb.bollinger_mavg().values
    else:
        ma20  = np.array([np.mean(closes[max(0, i - 19):i + 1]) for i in range(len(closes))])
        std20 = np.array([np.std(closes[max(0, i - 19):i + 1])  for i in range(len(closes))])
        bbm = ma20;  bbu = ma20 + 2 * std20;  bbl = ma20 - 2 * std20

    bbw = (bbu[-1] - bbl[-1]) / bbm[-1] if bbm[-1] != 0 else 0

    # ── Volume ────────────────────────────────────────────────────────────────
    vol_avg   = float(np.mean(volumes[-20:])) if len(volumes) >= 20 else float(np.mean(volumes))
    vol_spike = volumes[-1] / vol_avg if vol_avg > 0 else 1.0

    # ── Structure ─────────────────────────────────────────────────────────────
    hh = highs[-1] > highs[-4]
    hl = lows[-1]  > lows[-4]

    def safe(arr, idx=-1, fallback=np.nan):
        try:
            v = float(arr[idx])
            return fallback if np.isnan(v) else v
        except Exception:
            return fallback

    return {
        "rsi":          safe(rsi_vals, -1, 50.0),
        "rsi_prev":     safe(rsi_vals, -4, 50.0),
        "macd_bullish": bool(macd_cross),
        "macd_hist":    safe(histogram, -1, 0.0),
        "above_ema20":  float(closes[-1]) > safe(ema20, -1, 0),
        "above_ema50":  float(closes[-1]) > safe(ema50, -1, 0),
        "ema9_cross20": safe(ema9, -1, 0) > safe(ema20, -1, 0),
        "vol_spike":    float(vol_spike),
        "bb_bounce":    float(closes[-1]) < safe(bbl, -1, 0) * 1.02 and safe(bbl, -1, 0) > 0,
        "bb_squeeze":   float(bbw) < 0.03,
        "structure":    "bullish" if (hh and hl) else "bearish",
        "close":        float(closes[-1]),
    }


def is_bullish(ind: dict | None) -> bool:
    if not ind:
        return False
    pts = 0
    if 40 <= ind["rsi"] <= 70:            pts += 1
    if ind["macd_bullish"]:               pts += 1
    if ind["above_ema20"]:                pts += 1
    if ind["structure"] == "bullish":     pts += 1
    return pts >= 3


def calculate_score(ind: dict | None, change_24h: float) -> int:
    if not ind:
        return 0
    s = 0
    if 40 <= ind["rsi"] <= 65:                        s += 20
    elif ind["rsi"] > 75:                             s -= 30
    if ind["macd_bullish"]:                           s += 15
    if ind["above_ema20"] and ind["above_ema50"]:     s += 15
    if ind["vol_spike"] >= 1.5:                       s += 10
    if ind["structure"] == "bullish":                 s += 10
    if ind["bb_bounce"]:                              s += 10
    if ind["ema9_cross20"]:                           s += 10
    if 5 <= change_24h <= 30:                         s += 5
    if ind["bb_squeeze"]:                             s += 5
    return max(0, s)
