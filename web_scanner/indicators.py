"""
Technical Indicators — pure pandas/numpy, no external ta library required.
"""
import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta     = close.diff()
    gain      = delta.clip(lower=0)
    loss      = (-delta).clip(lower=0)
    avg_gain  = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss  = loss.ewm(alpha=1/period, adjust=False).mean()
    rs        = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def ema(close: pd.Series, period: int) -> pd.Series:
    return close.ewm(span=period, adjust=False).mean()


def sma(close: pd.Series, period: int) -> pd.Series:
    return close.rolling(window=period).mean()


def macd(close, fast=12, slow=26, sig=9):
    m     = ema(close, fast) - ema(close, slow)
    s     = ema(m, sig)
    return m, s, m - s          # macd_line, signal_line, histogram


def bollinger(close, period=20, std_dev=2.0):
    mid = sma(close, period)
    std = close.rolling(window=period).std()
    return mid + std_dev*std, mid, mid - std_dev*std   # upper, mid, lower


def vol_ratio(volume: pd.Series, period: int = 20) -> pd.Series:
    avg = volume.rolling(window=period).mean()
    return (volume / avg.replace(0, np.nan)).fillna(1.0)


# ── Pattern helpers ───────────────────────────────────────────────────────────

def macd_cross(ml, sl, lookback=5, bull=True):
    if len(ml) < lookback + 1:
        return False
    m = ml.iloc[-(lookback+1):].values
    s = sl.iloc[-(lookback+1):].values
    for i in range(1, len(m)):
        if bull  and m[i-1] <= s[i-1] and m[i] > s[i]: return True
        if not bull and m[i-1] >= s[i-1] and m[i] < s[i]: return True
    return False


def ema_cross(fast: pd.Series, slow: pd.Series, lookback=5) -> bool:
    if len(fast) < lookback + 1:
        return False
    f = fast.iloc[-(lookback+1):].values
    s = slow.iloc[-(lookback+1):].values
    for i in range(1, len(f)):
        if f[i-1] <= s[i-1] and f[i] > s[i]: return True
    return False


def hh_hl(high: pd.Series, low: pd.Series, window=5) -> bool:
    if len(high) < window*2:
        return False
    return (high.iloc[-window:].max() > high.iloc[-(window*2):-window].max() and
            low.iloc[-window:].min()  > low.iloc[-(window*2):-window].min())


# ── Master enrichment ─────────────────────────────────────────────────────────

def enrich(df: pd.DataFrame, cfg=None) -> pd.DataFrame:
    """Add all indicator columns to `df`. Returns enriched copy."""
    if df is None or len(df) < 26:
        return df
    try:
        df = df.copy()
        c, v = df["close"], df["volume"]

        df["rsi"]   = rsi(c, getattr(cfg, "RSI_PERIOD", 14))
        for p in getattr(cfg, "EMA_PERIODS", [9, 20, 50, 200]):
            if len(df) >= p:
                df[f"ema{p}"] = ema(c, p)

        df["macd_l"], df["macd_s"], df["macd_h"] = macd(c)
        df["bb_up"],  df["bb_mid"], df["bb_lo"]  = bollinger(c)
        df["bb_wid"] = (df["bb_up"] - df["bb_lo"]) / df["bb_mid"].replace(0, np.nan)
        df["vr"]     = vol_ratio(v, 20)

        df["a20"]  = c > df.get("ema20",  c)
        df["a50"]  = c > df.get("ema50",  c)

    except Exception as e:
        logger.error("enrich error: %s", e)
    return df


def tf_score(df: pd.DataFrame) -> int:
    """0-100 bullish score for one timeframe (for multi-TF agreement)."""
    if df is None or len(df) < 20:
        return 50
    last = df.iloc[-1]
    pts = tot = 0
    r = float(last.get("rsi", 50))
    if not np.isnan(r):
        tot += 2
        pts += 2 if 40 <= r <= 65 else (1 if r < 40 else 0)
    tot += 2
    pts += 2 if last.get("a20") and last.get("a50") else (1 if last.get("a20") else 0)
    h = float(last.get("macd_h", 0))
    if not np.isnan(h):
        tot += 1; pts += (1 if h > 0 else 0)
    vr = float(last.get("vr", 1))
    if not np.isnan(vr):
        tot += 1; pts += (1 if vr >= 1.2 else 0)
    return int(pts/tot*100) if tot else 50
