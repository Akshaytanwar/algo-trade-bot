# 📡 CoinDCX Bot — Real-Time Signal Scanner Dashboard

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask)](https://flask.palletsprojects.com)
[![Exchange](https://img.shields.io/badge/Exchange-CoinDCX-blue?style=flat)](https://coindcx.com)

> **A real-time cryptocurrency signal scanner** with a Flask web dashboard. Scans 400+ CoinDCX markets every few minutes, scores each coin using 9 technical indicators, and displays actionable BUY/WATCH/AVOID signals — no auto-trading, just intelligent opportunity discovery.

Part of the [CoinDCX AI Trading Suite](../README.md) · **v2 of 3**

---

## ✨ Features

- **Market Scanner** — scans all active INR + USDT pairs on CoinDCX
- **AI Signal Scoring** — 0–100 score from 9 weighted TA criteria
- **Multi-Timeframe Analysis** — 5m / 15m / 1h confluence for top signals
- **Real-Time Dashboard** — prices update every 1 second in browser
- **Signal Filters** — filter by STRONG BUY / BUY / WATCH / AVOID
- **Detail Modal** — per-coin deep-dive with trade setup, chart, TF analysis
- **Rate-Limit Aware** — respects CoinDCX API limits (6 RPS, 429 backoff)
- **Auto-Dependency Install** — installs missing packages on first run
- **Zero Auto-Trading** — read-only market intelligence tool

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11+, Flask 3.x |
| Technical Analysis | `ta` library, NumPy, Pandas |
| HTTP Client | Requests (session-pooled, rate-limited) |
| Frontend | Vanilla JS (ES6), Chart.js |
| Styling | Custom CSS (dark theme) |
| Config | python-dotenv |

---

## 📁 Project Structure

```
coindcx_bot/
├── main.py          # Flask server, background scan thread, REST endpoints
├── scanner.py       # CoinDCX API client + 2-phase market filtering
├── signals.py       # Signal scoring (0–100) + STRONG BUY/BUY/WATCH/AVOID
├── calculator.py    # Entry, SL, TP levels + position size calculator
├── indicators.py    # RSI, EMA9/20/50, MACD, Bollinger Bands, volume
├── config.py        # All tuneable parameters
├── static/
│   ├── app.js       # Real-time polling, filters, modal, charts
│   └── style.css    # Dark-theme responsive CSS
├── templates/
│   └── index.html   # Dashboard HTML
├── .env.example     # Safe config template
├── requirements.txt
└── start.bat        # Windows launcher
```

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Add API key for higher rate limits
cp .env.example .env

# 3. Run
python main.py

# 4. Open dashboard
# http://localhost:5000
```

---

## 🔍 How Signals Are Scored

```
Score (0–100):
  RSI 40–65 (healthy zone)        → +20
  MACD bullish crossover           → +15
  Price above EMA20 + EMA50        → +15
  Volume spike ≥ 1.5× 20-day avg  → +10
  Higher-highs + higher-lows       → +10
  Bollinger Band bounce            → +10
  EMA9 cross above EMA20           → +10
  24h change between 5–30%         →  +5
  Bollinger Band squeeze           →  +5

Classification:
  STRONG BUY → score ≥ 70 + high multi-TF agreement
  BUY        → score ≥ 55
  WATCH      → score ≥ 40
  AVOID      → below threshold or sell flags present

Sell Flags (override to AVOID):
  RSI > 78, already pumped > 80%, MACD bearish,
  price below key EMAs, volume divergence
```

---

## ⚙️ Configuration

Key settings in `config.py`:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SCAN_INTERVAL` | 120s | Re-scan frequency |
| `MIN_VOLUME_INR` | 500,000 | 24h volume filter (INR equivalent) |
| `MIN_24H_CHANGE` | 3% | Minimum momentum required |
| `MAX_24H_CHANGE` | 50% | Avoid extreme pumps |
| `TOP_N_MULTIFRAME` | 5 | Coins to run full 3-TF analysis on |

---

## 📊 API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /` | Dashboard HTML |
| `GET /api/status` | Bot state, last scan time, signal counts |
| `GET /api/data` | All current signals with scores |
| `GET /api/prices` | Live ticker prices for active markets |
| `POST /api/force_scan` | Trigger immediate re-scan |

---

## ⚠️ Disclaimer

Read-only market scanner — no orders placed. For educational purposes only.
