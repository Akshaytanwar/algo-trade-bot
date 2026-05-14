# ============================================================
# CoinDCX Signal Scanner — Configuration
# Edit anything here to tune the bot's behaviour
# ============================================================

# ── Scan settings ────────────────────────────────────────────
SCAN_INTERVAL_MINUTES = 5

# Market selection (set both True to scan both markets)
SCAN_USDT_MARKETS = True
SCAN_INR_MARKETS  = True

# Minimum 24h traded volume (in the quote currency)
MIN_VOLUME_USDT = 50_000        # USDT
MIN_VOLUME_INR  = 500_000       # INR

# 24h price-change window to consider a coin (%)
MIN_24H_CHANGE = 3
MAX_24H_CHANGE = 80

# Only show signals at or above this confidence %
MIN_CONFIDENCE_SCORE = 55

# Default investment amount for position-sizing printout
INVESTMENT_AMOUNT = 1000        # units: USDT (or INR for INR signals)

# Hard SL cap from entry (%)
MAX_RISK_PERCENT = 3.0

# Rows shown in the opportunities table
TOP_COINS_TO_SHOW = 15

# ── API ───────────────────────────────────────────────────────
BASE_URL    = "https://api.coindcx.com"
PUBLIC_URL  = "https://public.coindcx.com"
MAX_RPS     = 6            # requests per second (CoinDCX limit = 10)
REQUEST_TIMEOUT  = 10      # seconds per request
RETRY_ATTEMPTS   = 3

# ── Candle settings ───────────────────────────────────────────
CANDLE_INTERVAL_PRIMARY = "15m"   # primary timeframe
CANDLE_LIMIT = 100                # candles fetched per timeframe

# Multi-timeframe analysis for the top N candidates
MULTI_TF_TOP_N = 5
MULTI_TF_INTERVALS = ["5m", "15m", "1h"]   # order matters for display

# ── Indicator periods ─────────────────────────────────────────
RSI_PERIOD = 14
EMA_PERIODS = [9, 20, 50, 200]   # all four are computed
MACD_FAST   = 12
MACD_SLOW   = 26
MACD_SIGNAL = 9
BB_PERIOD   = 20
BB_STD_DEV  = 2.0

# ── Signal scoring thresholds ─────────────────────────────────
STRONG_BUY_SCORE = 70    # STRONG BUY
BUY_SCORE        = 55    # BUY
WATCH_SCORE      = 40    # WATCH
# below WATCH_SCORE → AVOID

# HIGH PRIORITY criteria
HP_MIN_SCORE         = 70
HP_MAX_24H_CHANGE    = 25     # still room to run
HP_VOLUME_MULTIPLIER = 2.0    # volume spike threshold for HP flag

# ── Take-profit multipliers ───────────────────────────────────
TP1_MULT = 1.5
TP2_MULT = 2.5
TP3_MULT = 4.0

# ── Display ───────────────────────────────────────────────────
CHART_CANDLES = 50
CHART_HEIGHT  = 12

# ── Signal history ────────────────────────────────────────────
SIGNAL_HISTORY_FILE   = "signal_history.json"
MAX_HISTORY_SIGNALS   = 100
