# 🤖 CoinDCX AI Trading Suite

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask)](https://flask.palletsprojects.com)
[![Exchange](https://img.shields.io/badge/Exchange-CoinDCX-blue?style=flat)](https://coindcx.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Production%20Ready-brightgreen?style=flat)]()

> **A complete, production-grade AI-powered cryptocurrency trading system** built on the CoinDCX exchange. Three modular components — from a terminal scanner to a fully autonomous trading engine — sharing the same multi-timeframe signal intelligence.

---

## 🏗 Suite Overview

This repository contains **three independent but architecturally related** trading tools, each evolved from the last:

| Component | Type | Description |
|-----------|------|-------------|
| [`trading_bot/`](./trading_bot) | 🖥️ CLI Scanner | Terminal-based signal scanner with ASCII charts and trade outcome tracking |
| [`coindcx_bot/`](./coindcx_bot) | 🌐 Web Scanner | Real-time Flask dashboard for signal discovery — no auto-trading |
| [`coindcx_autobot/`](./coindcx_autobot) | 🤖 Autonomous Bot | **Full autonomous trading engine** — scans, buys, monitors, and sells automatically |

---

## 🧠 Shared AI Signal Engine

All three components share the same core signal intelligence:

```
Market Data (CoinDCX REST API)
         │
         ▼
┌─────────────────────────────────────────────┐
│           Signal Scoring Engine (0–100)      │
│  RSI-14 healthy (40–65)          → +20 pts   │
│  MACD bullish crossover          → +15 pts   │
│  Price above EMA20 + EMA50       → +15 pts   │
│  Volume spike (≥1.5× avg)        → +10 pts   │
│  Higher-highs + higher-lows      → +10 pts   │
│  Bollinger Band bounce           → +10 pts   │
│  EMA9 cross EMA20                → +10 pts   │
│  24h change 5–30%                →  +5 pts   │
│  Bollinger Band squeeze          →  +5 pts   │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
    Multi-Timeframe Agreement (5m + 15m + 1h)
    Confidence = Score × 0.6 + TF_Agree × 0.4
                   │
                   ▼
    STRONG BUY / BUY / WATCH / AVOID
```

---

## 📁 Repository Structure

```
trade_bot/
├── trading_bot/          # v1 — Terminal scanner (CLI, ASCII charts, JSON history)
├── coindcx_bot/          # v2 — Web scanner (Flask dashboard, no auto-trade)
├── coindcx_autobot/      # v3 — Full autonomous bot (buy/sell/monitor automatically)
├── .gitignore            # Covers all 3 projects
└── README.md             # This file
```

---

## 🚀 Quick Start

Choose the component that fits your use case:

### v1 — Terminal Scanner
```bash
cd trading_bot
pip install -r requirements.txt
python main.py
```

### v2 — Web Dashboard Scanner
```bash
cd coindcx_bot
pip install -r requirements.txt
# Add API key to .env (optional — scanner works without it)
python main.py
# Open http://localhost:5000
```

### v3 — Autonomous Trading Bot ⭐ (Recommended)
```bash
cd coindcx_autobot
pip install -r requirements.txt
cp .env.example .env       # Add your CoinDCX API keys
python -X utf8 main.py
# Open http://localhost:5000
```

> **All components default to Paper Trading / Read-Only mode — no real orders.**

---

## 🛠 Tech Stack

| Technology | Used In | Purpose |
|-----------|---------|---------|
| Python 3.11+ | All | Core language |
| Flask 3.x | v2, v3 | Web server + REST API |
| NumPy + Pandas | All | Candle data processing + indicators |
| `ta` library | All | RSI, MACD, EMA, Bollinger Bands |
| Requests | All | CoinDCX REST API integration |
| python-dotenv | All | Secure `.env` config |
| Chart.js | v2, v3 | Browser P&L / signal charts |
| Vanilla JS | v2, v3 | Real-time dashboard polling |
| colorama | v1 | Terminal color output |
| plotext | v1 | ASCII price charts in terminal |
| schedule | v1 | Recurring scan intervals |
| HMAC-SHA256 | v3 | CoinDCX private API authentication |
| Python threading | v2, v3 | Background scan + price update threads |
| JSON persistence | v1, v3 | Signal history + portfolio storage |

---

## 📊 Component Comparison

| Feature | v1 Terminal | v2 Web Scanner | v3 AutoBot |
|---------|:-----------:|:--------------:|:----------:|
| Market scanner | ✅ | ✅ | ✅ |
| Signal scoring (0–100) | ✅ | ✅ | ✅ |
| Multi-timeframe (5m/15m/1h) | ✅ | ✅ | ✅ |
| Real-time price updates | ❌ | ✅ 1s | ✅ 1s |
| Web dashboard | ❌ | ✅ | ✅ |
| Auto buy orders | ❌ | ❌ | ✅ |
| Auto sell / TP exits | ❌ | ❌ | ✅ |
| ATR dynamic stop-loss | ❌ | ❌ | ✅ |
| Trailing stop-loss | ❌ | ❌ | ✅ |
| Auto leverage (1x/2x/3x) | ❌ | ❌ | ✅ |
| Dynamic position sizing | ❌ | ❌ | ✅ |
| Daily loss circuit-breaker | ❌ | ❌ | ✅ |
| Portfolio analytics | ❌ | ❌ | ✅ |
| Trade history persistence | ✅ JSON | ❌ | ✅ JSON |
| Paper trading mode | ❌ | ❌ | ✅ |
| Balance auto-detection | ❌ | ❌ | ✅ |

---

## 🔐 Security

- CoinDCX API keys stored in `.env` only — **never in source code**
- `.env` is in `.gitignore` — never pushed to GitHub
- No withdrawal permissions required
- v3 defaults to paper trading — **zero real orders until explicitly enabled**

---

## ⚠️ Disclaimer

For educational and research purposes only. Cryptocurrency trading involves significant financial risk. Test in paper/read-only mode before using real funds. Authors accept no liability for financial losses.

---

## 📄 License

[MIT License](LICENSE) — free to use, modify, and distribute.
