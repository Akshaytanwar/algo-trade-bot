# ── CoinDCX AutoBot Configuration ────────────────────────────────────────────
from dotenv import load_dotenv
import os

load_dotenv()

# ── API (from .env — never hardcode here) ─────────────────────────────────────
API_KEY       = os.getenv("COINDCX_API_KEY", "")
API_SECRET    = os.getenv("COINDCX_API_SECRET", "")
PAPER_TRADING = os.getenv("PAPER_TRADING", "true").lower() == "true"
PAPER_CAPITAL = float(os.getenv("PAPER_CAPITAL", "5000"))  # paper mode fallback

# ── Risk (percentage-based — applied to real balance) ─────────────────────────
MAX_OPEN_TRADES    = 3
RISK_PER_TRADE_PCT = 5    # % of balance risked per trade
DAILY_LOSS_PCT     = 15   # % of balance as daily stop

# ── Signal Quality ────────────────────────────────────────────────────────────
MIN_CONFIDENCE    = 55    # min confidence to enter a trade
MIN_TF_AGREEMENT  = 50    # min timeframe agreement %
MIN_24H_CHANGE    = 1     # coin must be up at least 1% in 24h
MAX_24H_CHANGE    = 55
MIN_VOLUME_INR    = 300_000   # 24h volume in INR equivalent
MAX_RSI_FOR_ENTRY = 70

# ── Profit Targets ────────────────────────────────────────────────────────────
TP1_RATIO    = 1.5
TP2_RATIO    = 2.5
TP3_RATIO    = 4.0
TP1_SELL_PCT = 40
TP2_SELL_PCT = 35
TP3_SELL_PCT = 25

# ── Trailing Stop ─────────────────────────────────────────────────────────────
TRAIL_STOP_ACTIVATE_PCT = 2.0
TRAIL_STOP_DISTANCE_PCT = 1.5

# ── Leverage ──────────────────────────────────────────────────────────────────
ENABLE_LEVERAGE = False
MAX_LEVERAGE    = 3

# ── Timing ────────────────────────────────────────────────────────────────────
SCAN_INTERVAL_SEC   = 300
PRICE_REFRESH_SEC   = 1
TRADE_CHECK_SEC     = 1
MAX_HOLD_HOURS      = 6
BALANCE_REFRESH_SEC = 60   # refresh real balance every 60s

# ── Flask ─────────────────────────────────────────────────────────────────────
FLASK_PORT = 5000
FLASK_HOST = "0.0.0.0"

# ── Runtime (set by startup_dynamic_config — DO NOT edit manually) ────────────
REAL_BALANCE         = 0.0    # actual usable balance for trading
TRADE_CURRENCY       = "INR"  # "INR" or "USDT"
SCAN_PAIRS           = "INR"  # which markets to scan
CAPITAL_PER_TRADE    = 0.0    # REAL_BALANCE / MAX_OPEN_TRADES
MAX_LOSS_PER_TRADE_INR = 0.0  # REAL_BALANCE * RISK_PER_TRADE_PCT / 100
MAX_DAILY_LOSS_INR   = 0.0    # REAL_BALANCE * DAILY_LOSS_PCT / 100
ALL_BALANCES: dict   = {}     # raw balances from exchange (display only)
