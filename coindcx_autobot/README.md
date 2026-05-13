# 🤖 CoinDCX AutoBot — Autonomous AI Crypto Trading System

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)
[![Mode](https://img.shields.io/badge/Trading-Paper%20%7C%20Live-gold?style=flat)](.env.example)
[![Exchange](https://img.shields.io/badge/Exchange-CoinDCX-blue?style=flat)](https://coindcx.com)

> **A production-grade autonomous cryptocurrency trading system** that scans 400+ markets, generates AI-driven confidence signals using multi-timeframe technical analysis, auto-sizes positions, manages risk dynamically, and trades without human intervention — all from a real-time web dashboard.

**Paper Trading enabled by default. Zero real risk until you flip one flag.**

---

## 📸 Dashboard

| Open Trades | Signal Scanner | Analytics |
|:-----------:|:--------------:|:---------:|
| Live P&L with trailing SL | 60+ ranked signals | Win rate, return %, P&L chart |

Real-time dark-themed dashboard at `http://localhost:5000`

---

## ✨ Key Features

| Feature | Detail |
|---------|--------|
| 🔍 **Market Scanner** | Scans 400+ INR + USDT pairs every 5 min, pre-filters by volume & momentum |
| 📊 **Multi-Timeframe Analysis** | Confluence of 5m / 15m / 1h indicators before entry |
| 🎯 **Signal Scoring** | Composite score: RSI + MACD + EMA + Bollinger Bands + Volume Spike |
| 📐 **Dynamic Position Sizing** | Risk % of real balance ÷ SL distance — no hardcoded amounts |
| 🛡️ **ATR Stop Loss** | Swing low + ATR × 2, hard-capped at 5% below entry |
| 🎰 **3-Stage Take Profit** | TP1 (40%), TP2 (35%), TP3 (25%) partial exits |
| 📈 **Trailing Stop Loss** | Activates at +2% profit, trails 1.5% below peak |
| ⚡ **Auto Leverage** | 1x / 2x / 3x decided per signal (confidence + RSI + volume) |
| ⚖️ **Daily Loss Guard** | Bot pauses itself when daily drawdown limit is hit |
| 🔄 **Balance Auto-Detect** | On startup detects USDT/INR balance, sets all risk params dynamically |
| 📄 **Paper + Live Modes** | Full simulation or real CoinDCX orders via one `.env` flag |
| 📡 **Real-Time Dashboard** | Prices refresh every 1s, portfolio every 3s, activity every 1.5s |
| 🔐 **Secure Config** | API keys in `.env` only — never in source code |

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Core Language** | Python 3.11+ | Trading engine, API, backend logic |
| **Web Framework** | Flask 3.x | REST API server + HTML dashboard serving |
| **Technical Analysis** | `ta` library + NumPy fallback | RSI, MACD, EMA9/20/50, Bollinger Bands |
| **Data Processing** | NumPy, Pandas | Candle array operations, indicator math |
| **HTTP Client** | Requests (session-pooled) | CoinDCX public + private REST API calls |
| **Exchange** | CoinDCX REST API v1 | Market data, orders, balances |
| **Auth** | HMAC-SHA256 signed requests | Private API authentication |
| **Frontend** | Vanilla JS (ES6+) | Real-time polling, DOM updates, controls |
| **Charting** | Chart.js | Daily P&L bar chart |
| **Styling** | Custom CSS (dark theme) | GitHub-inspired dark palette |
| **Config** | python-dotenv | Secure `.env`-based configuration |
| **Concurrency** | Python `threading` | Parallel scan + price + balance threads |
| **Persistence** | JSON file | Trade history + portfolio analytics |

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        main.py (Flask App)                       │
│  ┌──────────────┐  ┌──────────────────┐  ┌───────────────────┐  │
│  │ brain thread  │  │  price_updater   │  │ balance_refresher │  │
│  │  (1s loop)    │  │  (1s polling)    │  │   (60s, live)     │  │
│  └──────┬───────┘  └────────┬─────────┘  └───────────────────┘  │
│         │                   │                                     │
│  ┌──────▼───────────────────▼─────────────────────────────────┐  │
│  │                    REST API Routes                           │  │
│  │  /api/prices  /api/signals  /api/portfolio  /api/account   │  │
│  │  /api/trades  /api/analytics  /api/settings  /api/pause    │  │
│  └──────────────────────────────────────────────────────────── │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────────────┐
         ▼               ▼                       ▼
  ┌─────────────┐ ┌─────────────┐        ┌──────────────┐
  │  brain.py   │ │  trader.py  │        │ portfolio.py │
  │ TradingBrain│ │ CoinDCX API │        │ Trade History│
  └──────┬──────┘ └──────┬──────┘        └──────────────┘
         │               │
    ┌────┴────┐    ┌──────┴──────┐
    ▼         ▼    ▼             ▼
┌────────┐ ┌────────────┐ ┌──────────────┐
│scanner │ │risk_manager│ │ indicators.py│
│  .py   │ │    .py     │ │   signals.py │
└────────┘ └────────────┘ └──────────────┘

Frontend: Browser → http://localhost:5000
  app.js polls REST API → updates prices (1s), portfolio (3s), signals (15s)
```

---

## 🧠 How the AI Trading Logic Works

```
Every 5 minutes: Market Scan
─────────────────────────────
1. Fetch all 400+ active INR/USDT markets from CoinDCX
2. Pre-filter: volume ≥ ₹3L, 24h change 1–55%, status = active
3. For each candidate, fetch 15m (100 candles) + 5m (50) + 1h (50):
   ├─ Calculate: RSI-14, MACD(12,26,9), EMA9/20/50, Bollinger Bands(20,2)
   ├─ Score setup (0–100): +20 RSI 40–65, +15 MACD cross, +15 above EMA20+50,
   │                        +10 vol spike, +10 bullish structure, +10 BB bounce
   ├─ TF Agreement: how many of 3 timeframes are bullish (0/33/67/100%)
   └─ Confidence = score × 0.6 + TF_agreement × 0.4

Signal Classification:
  STRONG BUY → score ≥ 65 AND confidence ≥ 70% AND TF ≥ 66%
  BUY        → score ≥ 45 AND confidence ≥ 55% AND TF ≥ 50%
  WATCH      → score ≥ 30
  AVOID      → below threshold or 24h change negative

Entry Gate (_should_open):
  ✓ Bot mode = ACTIVE
  ✓ Daily loss < daily stop limit
  ✓ Open trades < MAX_OPEN_TRADES (3)
  ✓ Confidence ≥ MIN_CONFIDENCE (55%)
  ✓ TF agreement ≥ MIN_TF_AGREEMENT (50%)
  ✓ 24h change ≥ 0 (Golden Rule: never buy red)
  ✓ RSI ≤ MAX_RSI_FOR_ENTRY (70)
  ✓ REAL_BALANCE > 0

Position Sizing:
  risk_amount = REAL_BALANCE × RISK_PCT / 100
  sl_distance = entry - stop_loss
  qty = risk_amount / sl_distance
  qty = min(qty, REAL_BALANCE / MAX_OPEN_TRADES / entry)  # cap

Auto Leverage:
  3x → confidence ≥ 88% AND TF = 100% AND RSI ≤ 55 AND vol_spike ≥ 2.0
  2x → confidence ≥ 80% AND TF ≥ 66% AND RSI ≤ 62 AND vol_spike ≥ 1.5
  1x → everything else

Every 1 second: Position Monitor
─────────────────────────────────
  ├─ Price ≤ ATR stop loss → EXIT (STOP LOSS)
  ├─ Loss ≥ MAX_LOSS_PER_TRADE → EXIT (EMERGENCY)
  ├─ Price ≥ TP1 → SELL 40%, raise SL to breakeven + 0.3%
  ├─ Price ≥ TP2 → SELL 35%, continue holding
  ├─ Price ≥ TP3 → SELL remaining 25% (FULL TARGET)
  ├─ Profit ≥ 2% → activate trailing stop (trails 1.5% below peak)
  ├─ Hold > 6 hours → EXIT (TIME LIMIT)
  └─ Momentum dead (RSI dropping + MACD < 0) → EXIT if in profit
```

---

## 📁 Project Structure

```
coindcx_autobot/
├── main.py              # Flask server, API routes, background threads, startup
├── brain.py             # Core trading engine — scan, open, monitor, exit
├── scanner.py           # Market scanner — pre-filter + deep multi-TF analysis
├── signals.py           # Signal labeling — STRONG BUY / BUY / WATCH / AVOID
├── indicators.py        # Technical indicators — RSI, MACD, EMA, Bollinger Bands
├── risk_manager.py      # Position sizing + auto leverage (1x/2x/3x)
├── trader.py            # CoinDCX API wrapper — orders, balances, candles
├── portfolio.py         # Closed trade persistence + win rate / analytics
├── config.py            # All settings loaded from .env
├── logger.py            # In-memory activity log (500 entries, color-tagged)
│
├── static/
│   ├── app.js           # Dashboard JS — real-time polling, charts, controls
│   └── style.css        # Dark-theme CSS (GitHub-inspired palette)
├── templates/
│   └── index.html       # Dashboard HTML — trades, signals, analytics tabs
│
├── data/
│   └── portfolio.json   # Auto-created — persisted trade history
│
├── .env                 # ← YOUR SECRETS (never committed)
├── .env.example         # Safe template — copy to .env
├── .gitignore           # Excludes .env, __pycache__, data/*.json
├── requirements.txt     # Python dependencies
├── start.bat            # Windows one-click launcher
└── README.md            # This file
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11 or higher
- CoinDCX account with API access
- Windows / macOS / Linux

### 1. Clone

```bash
git clone https://github.com/YOUR_USERNAME/coindcx-autobot.git
cd coindcx-autobot
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
COINDCX_API_KEY=your_api_key_here
COINDCX_API_SECRET=your_api_secret_here
PAPER_TRADING=true      # Start safe — no real orders
PAPER_CAPITAL=5000      # Simulated capital in INR
```

> **Get API keys**: [CoinDCX → Settings → API](https://coindcx.com/settings/api)
> **Required permissions**: ✅ Read + ✅ Trade — ❌ NO withdrawal needed

### 4. Run

```bash
# Windows (double-click or)
start.bat

# Any OS
python -X utf8 main.py
```

### 5. Open Dashboard

```
http://localhost:5000
```

The bot auto-opens your browser. The dashboard shows live trades, signals, and bot activity.

---

## ⚙️ Configuration Reference

Edit settings in `config.py` or via the **Settings** tab in the dashboard.

### Risk Settings

| Parameter | Default | Description |
|-----------|---------|-------------|
| `PAPER_TRADING` | `true` | `false` = place real orders on CoinDCX |
| `PAPER_CAPITAL` | `2000` | Simulated balance (INR) in paper mode |
| `MAX_OPEN_TRADES` | `3` | Max concurrent positions |
| `RISK_PER_TRADE_PCT` | `5` | % of balance risked per trade (dynamic SL sizing) |
| `DAILY_LOSS_PCT` | `15` | Daily stop-loss as % of balance — bot pauses at this |

### Signal Quality

| Parameter | Default | Description |
|-----------|---------|-------------|
| `MIN_CONFIDENCE` | `55` | Min confidence % to open a trade |
| `MIN_TF_AGREEMENT` | `50` | Min timeframe agreement % (5m+15m+1h) |
| `MIN_24H_CHANGE` | `1` | Coin must be up at least 1% in 24h |
| `MAX_24H_CHANGE` | `55` | Avoid extreme pump-and-dump candidates |
| `MIN_VOLUME_INR` | `300,000` | 24h minimum volume (INR equivalent) |
| `MAX_RSI_FOR_ENTRY` | `70` | Reject overbought entries |

### Profit Targets

| Parameter | Default | Description |
|-----------|---------|-------------|
| `TP1_RATIO` | `1.5` | TP1 at entry + risk × 1.5 (sell 40%) |
| `TP2_RATIO` | `2.5` | TP2 at entry + risk × 2.5 (sell 35%) |
| `TP3_RATIO` | `4.0` | TP3 at entry + risk × 4.0 (sell 25%) |
| `TRAIL_STOP_ACTIVATE_PCT` | `2.0` | Activate trailing SL once +2% profit |
| `TRAIL_STOP_DISTANCE_PCT` | `1.5` | Trail 1.5% below price peak |

### Timing

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SCAN_INTERVAL_SEC` | `300` | Full market re-scan every 5 minutes |
| `PRICE_REFRESH_SEC` | `1` | Live price cache refresh rate |
| `MAX_HOLD_HOURS` | `6` | Force-exit trades held beyond 6 hours |
| `BALANCE_REFRESH_SEC` | `60` | Real balance refresh (live mode only) |

---

## 📊 Dashboard Guide

| Tab | What You See |
|-----|-------------|
| **Portfolio** | Open trades table with live P&L, entry/now/SL, TP progress dots, daily stats |
| **Signals** | All scanned markets ranked by confidence with TF badges and BUY/WATCH/AVOID label |
| **History** | Closed trades: entry, exit, P&L ₹, P&L %, reason (TP3/STOP LOSS/TIME EXIT) |
| **Analytics** | Win rate, avg win/loss, net return %, daily P&L bar chart by period |
| **Account** | Real balances from exchange, auto-configured risk params, paper/live status |
| **Settings** | Live-edit max trades, min confidence, risk %, daily stop — saves without restart |

### Bot Controls

| Button | Action |
|--------|--------|
| ⏸ Pause | Stops opening new trades, keeps monitoring open ones |
| ▶ Resume | Resumes trading, resets daily loss counter |
| 🔁 Force Scan | Triggers immediate market scan |
| 🛑 Emergency Stop | Instantly closes ALL open positions at market |

---

## 🔐 Security

- API keys live in `.env` **only** — not in any Python file
- `.env` is in `.gitignore` — **never pushed to GitHub**
- No withdrawal permissions required or used
- Paper trading mode places **zero real orders** regardless of API keys
- HMAC-SHA256 request signing with millisecond timestamp (replay-attack resistant)

---

## 📦 Requirements

```
flask
requests
numpy
pandas
ta
python-dotenv
```

Install all with:
```bash
pip install -r requirements.txt
```

---

## 🗺 Roadmap

- [ ] WebSocket feed for true tick-by-tick price updates
- [ ] Telegram / Discord trade alerts
- [ ] Backtesting engine with historical data replay
- [ ] Docker containerization + cloud deployment guide
- [ ] Multi-exchange support (Binance, Bybit)
- [ ] ML-based signal confidence model

---

## ⚠️ Disclaimer

This software is for **educational and research purposes only**. Cryptocurrency trading carries significant financial risk. Past performance does not guarantee future results. The authors accept no liability for financial losses. Always test thoroughly in **paper trading mode** before using real funds.

---

## 📄 License

[MIT License](LICENSE) — free to use, fork, and build on.

---

*Built with ❤️ using Python, Flask, and CoinDCX API*
