# 🤖 AlgoTradeBot Auto — Autonomous AI Trading Engine

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)
[![Mode](https://img.shields.io/badge/Trading-Paper%20%7C%20Live-gold?style=flat)](.env.example)

> **A production-grade autonomous cryptocurrency trading engine** that scans 400+ markets, generates AI-driven confidence signals using multi-timeframe technical analysis, auto-sizes positions, manages risk dynamically, and trades without human intervention — all from a real-time web dashboard.

**Paper Trading enabled by default. Zero real risk until you flip one flag.**

Part of the [AlgoTradeBot Suite](../README.md) · **v3 of 3 — Full Autonomous Engine**

---

## ✨ Features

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
| 🔄 **Balance Auto-Detect** | On startup detects balance, sets all risk params dynamically |
| 📄 **Paper + Live Modes** | Full simulation or real orders via one `.env` flag |
| 📡 **Real-Time Dashboard** | Prices refresh every 1s, portfolio every 3s, activity every 1.5s |
| 🔐 **Secure Config** | API keys in `.env` only — never in source code |

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Core Language** | Python 3.11+ | Trading engine, API, backend logic |
| **Web Framework** | Flask 3.x | REST API server + HTML dashboard |
| **Technical Analysis** | `ta` library + NumPy fallback | RSI, MACD, EMA9/20/50, Bollinger Bands |
| **Data Processing** | NumPy, Pandas | Candle array operations, indicator math |
| **HTTP Client** | Requests (session-pooled) | Public + private REST API calls |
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
│  ┌──────▼───────────────────▼────────────────────────────────┐   │
│  │                    REST API (11 Endpoints)                  │   │
│  │  /prices  /signals  /portfolio  /account  /analytics       │   │
│  │  /trades  /settings  /pause  /resume  /emergency  /scan    │   │
│  └────────────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────────────┐
         ▼               ▼                       ▼
  ┌─────────────┐ ┌─────────────┐        ┌──────────────┐
  │  brain.py   │ │  trader.py  │        │ portfolio.py │
  │ TradingBrain│ │ Exchange API│        │ Trade History│
  └──────┬──────┘ └─────────────┘        └──────────────┘
    ┌────┴────┐
    ▼         ▼
┌────────┐ ┌────────────────────────┐
│scanner │ │ risk_manager / signals │
│  .py   │ │ indicators.py          │
└────────┘ └────────────────────────┘
```

---

## 🧠 Trading Logic Flow

```
Every 5 minutes — Market Scan:
  1. Fetch all 400+ active markets
  2. Pre-filter: volume ≥ ₹3L, 24h change 1–55%
  3. Deep-analyze each: fetch 15m + 5m + 1h candles
     ├─ Score setup (0–100): RSI, MACD, EMA, BB, volume
     ├─ TF Agreement: bullish count across 3 timeframes
     └─ Confidence = score × 0.6 + TF_agree × 0.4

Signal Labels:
  STRONG BUY → score ≥ 65, confidence ≥ 70%, TF ≥ 66%
  BUY        → score ≥ 45, confidence ≥ 55%, TF ≥ 50%
  WATCH      → score ≥ 30
  AVOID      → below threshold or negative 24h

Entry Gate:
  ✓ Bot ACTIVE, daily loss below limit, open trades < max
  ✓ Confidence ≥ 55%, TF ≥ 50%, 24h positive, RSI ≤ 70

Position Sizing:
  qty = (balance × risk_pct%) ÷ sl_distance
  capped at balance / max_open_trades / entry

Auto Leverage:
  3x → conf ≥ 88%, TF = 100%, RSI ≤ 55, vol_spike ≥ 2.0
  2x → conf ≥ 80%, TF ≥ 66%, RSI ≤ 62, vol_spike ≥ 1.5
  1x → all other cases

Every 1 second — Position Monitor:
  ├─ Price ≤ ATR stop-loss       → EXIT (STOP LOSS)
  ├─ Loss ≥ max per-trade limit  → EXIT (EMERGENCY)
  ├─ Price ≥ TP1 → sell 40%, raise SL to breakeven
  ├─ Price ≥ TP2 → sell 35% more
  ├─ Price ≥ TP3 → exit remaining 25% (FULL TARGET)
  ├─ Profit ≥ 2% → activate trailing SL (1.5% trail)
  ├─ Hold > 6h   → TIME EXIT
  └─ Momentum dead (RSI↓ + MACD < 0) → exit if profitable
```

---

## 📁 Project Structure

```
coindcx_autobot/
├── main.py              # Flask server, routes, threads, startup
├── brain.py             # Core trading engine — scan/open/monitor/exit
├── scanner.py           # Market scanner — pre-filter + deep multi-TF analysis
├── signals.py           # Signal labeling — STRONG BUY / BUY / WATCH / AVOID
├── indicators.py        # RSI, MACD, EMA, Bollinger Bands, volume analysis
├── risk_manager.py      # Position sizing + auto leverage (1x/2x/3x)
├── trader.py            # Exchange API wrapper — orders, balances, candles
├── portfolio.py         # Closed trade persistence + analytics
├── config.py            # All settings loaded from .env
├── logger.py            # In-memory activity log (500 entries)
├── static/
│   ├── app.js           # Dashboard JS — real-time polling, charts, controls
│   └── style.css        # Dark-theme CSS
├── templates/
│   └── index.html       # Dashboard HTML
├── data/                # Auto-created — portfolio.json stored here
├── .env.example         # Safe config template
├── requirements.txt
└── start.bat            # Windows one-click launcher
```

---

## 🚀 Quick Start

### 1. Install
```bash
pip install -r requirements.txt
```

### 2. Configure
```bash
cp .env.example .env
# Edit .env — add API key + set PAPER_TRADING=true to start safe
```

### 3. Run
```bash
python -X utf8 main.py
# Windows: double-click start.bat
```

### 4. Dashboard
```
http://localhost:5000
```

---

## ⚙️ Configuration Reference

### Risk Settings

| Parameter | Default | Description |
|-----------|---------|-------------|
| `PAPER_TRADING` | `true` | `false` = place real orders |
| `PAPER_CAPITAL` | `2000` | Simulated balance (INR) in paper mode |
| `MAX_OPEN_TRADES` | `3` | Max concurrent positions |
| `RISK_PER_TRADE_PCT` | `5` | % of balance risked per trade |
| `DAILY_LOSS_PCT` | `15` | Daily stop-loss % — bot pauses at this |

### Signal Quality

| Parameter | Default | Description |
|-----------|---------|-------------|
| `MIN_CONFIDENCE` | `55` | Min confidence % to open trade |
| `MIN_TF_AGREEMENT` | `50` | Min timeframe agreement % |
| `MIN_24H_CHANGE` | `1` | Coin must be up at least 1% in 24h |
| `MAX_RSI_FOR_ENTRY` | `70` | Reject overbought entries |

### Profit Targets

| Parameter | Default | Description |
|-----------|---------|-------------|
| `TP1_RATIO` | `1.5` | TP1 at entry + risk × 1.5 (sell 40%) |
| `TP2_RATIO` | `2.5` | TP2 at entry + risk × 2.5 (sell 35%) |
| `TP3_RATIO` | `4.0` | TP3 at entry + risk × 4.0 (sell 25%) |
| `TRAIL_STOP_ACTIVATE_PCT` | `2.0` | Activate trailing SL at +2% |
| `TRAIL_STOP_DISTANCE_PCT` | `1.5` | Trail 1.5% below peak |

---

## 📊 Dashboard Tabs

| Tab | Description |
|-----|-------------|
| **Portfolio** | Live open trades, P&L, daily stats, risk guard progress |
| **Signals** | All scanned coins ranked by confidence with TF badges |
| **History** | Closed trades with P&L, reason (TP3/STOP LOSS/TIME EXIT) |
| **Analytics** | Win rate, return %, daily P&L chart by period |
| **Account** | Real balances, risk params, paper/live status |
| **Settings** | Live-edit risk % — saves without restart |

---

## 🔐 Security

- API keys in `.env` only — **never committed**
- Paper mode places **zero real orders** regardless of API keys
- HMAC-SHA256 signed requests with millisecond timestamp

---

## ⚠️ Disclaimer

For educational purposes only. Crypto trading involves significant risk. Always test in paper mode first. Authors accept no liability for financial losses.

---

## 📄 License

[MIT License](../LICENSE)
