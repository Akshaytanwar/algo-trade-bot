# ── CoinDCX Web Dashboard — Configuration ────────────────────────────────────

SCAN_INTERVAL_MINUTES = 2   # full candle+signal scan every 2 minutes
MIN_VOLUME_USDT     = 50_000
MIN_VOLUME_INR      = 500_000
MIN_24H_CHANGE      = 3        # minimum % move (abs) to consider
MAX_24H_CHANGE      = 80       # ignore coins that already pumped > this
MIN_CONFIDENCE_SCORE = 55
INVESTMENT_AMOUNT   = 100      # USDT (or INR) for position-sizing display
MAX_RISK_PERCENT    = 3.0
TOP_COINS_TO_SHOW   = 20

# Flask
FLASK_PORT = 5000
FLASK_HOST = "0.0.0.0"

# CoinDCX API
BASE_URL    = "https://api.coindcx.com"
PUBLIC_URL  = "https://public.coindcx.com"
MAX_RPS     = 6          # requests per second (CoinDCX limit = 10, stay safe)
REQUEST_TIMEOUT  = 10
RETRY_ATTEMPTS   = 3

# Indicator periods
RSI_PERIOD  = 14
EMA_PERIODS = [9, 20, 50, 200]
MACD_FAST   = 12
MACD_SLOW   = 26
MACD_SIGNAL = 9
BB_PERIOD   = 20
BB_STD_DEV  = 2.0

# Signal thresholds
STRONG_BUY_SCORE = 70
BUY_SCORE        = 55
WATCH_SCORE      = 40

# Multi-timeframe (run for top-N candidates only — keeps scan fast)
MULTI_TF_TOP_N     = 5
MULTI_TF_INTERVALS = ["5m", "15m", "1h"]

# Take-profit R:R multiples
TP1_MULT = 1.5
TP2_MULT = 2.5
TP3_MULT = 4.0

# Chart candles returned to the frontend
CHART_CANDLES = 60
