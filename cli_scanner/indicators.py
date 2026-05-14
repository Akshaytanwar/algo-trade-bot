"""
Technical Indicators — pure pandas/numpy, no external ta library needed.

All public functions accept a DataFrame with OHLCV columns and a cfg module
(optional). They return an enriched copy of the DataFrame.
"""

import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)


# ── Primitive indicators ──────────────────────────────────────────────────────

def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI using exponential smoothing (standard convention)."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def ema(close: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return close.ewm(span=period, adjust=False).mean()


def sma(close: pd.Series, period: int) -> pd.Series:
    """Simple Moving Average."""
    return close.rolling(window=period).mean()


def macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal_period: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Returns (macd_line, signal_line, histogram)."""
    fast_ema = ema(close, fast)
    slow_ema = ema(close, slow)
    macd_line   = fast_ema - slow_ema
    signal_line = ema(macd_line, signal_period)
    histogram   = macd_line - signal_line
    return macd_line, signal_line, histogram


def bollinger_bands(
    close: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Returns (upper, middle, lower)."""
    mid = sma(close, period)
    std = close.rolling(window=period).std()
    return mid + std_dev * std, mid, mid - std_dev * std


def volume_ratio(volume: pd.Series, period: int = 20) -> pd.Series:
    """Current volume divided by rolling mean — >1 means above average."""
    avg = volume.rolling(window=period).mean()
    return (volume / avg.replace(0, np.nan)).fillna(1.0)


# ── Pattern helpers ───────────────────────────────────────────────────────────

def macd_crossover(
    macd_line: pd.Series,
    signal_line: pd.Series,
    lookback: int = 5,
    bullish: bool = True,
) -> bool:
    """True if a MACD crossover happened within the last `lookback` candles."""
    if len(macd_line) < lookback + 1:
        return False
    m = macd_line.iloc[-(lookback + 1) :].values
    s = signal_line.iloc[-(lookback + 1) :].values
    for i in range(1, len(m)):
        prev_diff = m[i - 1] - s[i - 1]
        curr_diff = m[i] - s[i]
        if bullish and prev_diff <= 0 < curr_diff:
            return True
        if not bullish and prev_diff >= 0 > curr_diff:
            return True
    return False


def ema_crossover(fast: pd.Series, slow: pd.Series, lookback: int = 5) -> bool:
    """True if fast EMA crossed above slow EMA within the last `lookback` candles."""
    if len(fast) < lookback + 1:
        return False
    f = fast.iloc[-(lookback + 1) :].values
    s = slow.iloc[-(lookback + 1) :].values
    for i in range(1, len(f)):
        if f[i - 1] <= s[i - 1] and f[i] > s[i]:
            return True
    return False


def higher_highs_higher_lows(
    high: pd.Series, low: pd.Series, window: int = 5
) -> bool:
    """True if the last `window` candles show HH+HL vs the prior `window`."""
    if len(high) < window * 2:
        return False
    recent_h = high.iloc[-window:].max()
    prev_h   = high.iloc[-(window * 2):-window].max()
    recent_l = low.iloc[-window:].min()
    prev_l   = low.iloc[-(window * 2):-window].min()
    return recent_h > prev_h and recent_l > prev_l


def price_near_lower_bb(close: pd.Series, lower: pd.Series, threshold: float = 0.015) -> bool:
    """True if current close is within `threshold` fraction above the lower BB."""
    if len(close) < 1 or close.iloc[-1] == 0:
        return False
    c = float(close.iloc[-1])
    lb = float(lower.iloc[-1])
    if lb == 0 or np.isnan(lb):
        return False
    return 0 <= (c - lb) / lb <= threshold


def bb_squeeze(upper: pd.Series, lower: pd.Series, middle: pd.Series, threshold: float = 0.02) -> bool:
    """True when BB width is below `threshold` (tight range → breakout pending)."""
    if len(middle) < 1 or float(middle.iloc[-1]) == 0:
        return False
    width = (float(upper.iloc[-1]) - float(lower.iloc[-1])) / float(middle.iloc[-1])
    return width < threshold


# ── Composite: enrich a OHLCV DataFrame with all indicators ──────────────────

def calculate_all_indicators(df: pd.DataFrame, cfg=None) -> pd.DataFrame:
    """
    Adds RSI, EMAs, MACD, Bollinger Bands, and volume metrics to `df`.
    Returns an enriched copy. Returns `df` unchanged if it is too short.
    """
    if df is None or len(df) < 30:
        return df

    rsi_p  = getattr(cfg, "RSI_PERIOD", 14)
    mf     = getattr(cfg, "MACD_FAST", 12)
    ms     = getattr(cfg, "MACD_SLOW", 26)
    msig   = getattr(cfg, "MACD_SIGNAL", 9)
    bb_p   = getattr(cfg, "BB_PERIOD", 20)
    bb_std = getattr(cfg, "BB_STD_DEV", 2.0)

    try:
        df = df.copy()
        c = df["close"]
        v = df["volume"]

        # RSI
        df["rsi"] = rsi(c, rsi_p)

        # EMAs (9, 20, 50, 200)
        for p in getattr(cfg, "EMA_PERIODS", [9, 20, 50, 200]):
            if len(df) >= p:
                df[f"ema{p}"] = ema(c, p)

        # MACD
        df["macd"], df["macd_sig"], df["macd_hist"] = macd(c, mf, ms, msig)

        # Bollinger Bands
        df["bb_upper"], df["bb_mid"], df["bb_lower"] = bollinger_bands(c, bb_p, bb_std)
        df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_mid"].replace(0, np.nan)

        # Volume
        df["vol_ratio"] = volume_ratio(v, 20)

        # Boolean flags (convenient for signals.py)
        # Safe boolean flags — only set if the EMA column was computed
        df["above_ema20"]  = c > df["ema20"]  if "ema20"  in df.columns else False
        df["above_ema50"]  = c > df["ema50"]  if "ema50"  in df.columns else False
        df["above_ema200"] = c > df["ema200"] if "ema200" in df.columns else False

    except Exception as exc:
        logger.error("Indicator error: %s", exc)

    return df


# ── Single-timeframe bullish score (0-100) ────────────────────────────────────

def timeframe_bullish_score(df: pd.DataFrame) -> int:
    """
    Returns a 0-100 bullish score for one timeframe DataFrame.
    Used for multi-timeframe agreement calculation.
    """
    if df is None or len(df) < 20:
        return 50  # neutral

    last = df.iloc[-1]
    pts = total = 0

    # RSI
    rsi_v = last.get("rsi", np.nan)
    if not np.isnan(rsi_v):
        total += 2
        if 40 <= rsi_v <= 65:
            pts += 2
        elif rsi_v < 40:
            pts += 1

    # EMA trend
    total += 2
    above20 = bool(last.get("above_ema20", False))
    above50 = bool(last.get("above_ema50", False))
    if above20 and above50:
        pts += 2
    elif above20:
        pts += 1

    # MACD histogram positive
    hist = last.get("macd_hist", np.nan)
    if not np.isnan(hist):
        total += 1
        if float(hist) > 0:
            pts += 1

    # Volume above average
    vr = last.get("vol_ratio", np.nan)
    if not np.isnan(vr):
        total += 1
        if float(vr) >= 1.2:
            pts += 1

    if total == 0:
        return 50
    return int(pts / total * 100)
