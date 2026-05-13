# 📡 AlgoTradeBot Web — Real-Time Signal Scanner Dashboard

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)

> **A real-time cryptocurrency signal scanner with a Flask web dashboard.** Scans 400+ markets every few minutes, scores each coin using 9 technical indicators, and displays actionable BUY / WATCH / AVOID signals — pure signal intelligence, no auto-trading.

Part of the [AlgoTradeBot Suite](../README.md) · **v2 of 3 — Web Scanner**

---

## ✨ Features

- **Market Scanner** — scans all active INR + USDT pairs
- **AI Signal Scoring** — 0–100 score from 9 weighted TA criteria
- **Multi-Timeframe Analysis** — 5m / 15m / 1h confluence for top signals
- **Real-Time Dashboard** — prices update every 1 second in browser
- **Signal Filters** — filter by STRONG BUY / BUY / WATCH / AVOID
- **Detail Modal** — per-coin deep-dive with trade setup, chart, TF badges
- **Rate-Limit Aware** — 6 RPS limiter with 429 backoff handling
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
├── scanner.py       # Exchange API client + 2-phase market filtering
├── signals.py       # Signal scoring (0–100) + label classification
├── calculator.py    # Entry, SL, TP levels + position size calculator
├── indicators.py    # RSI, EMA9/20/50, MACD, Bollinger Bands, volume
├── config.py        # All tuneable parameters
├── static/
│   ├── app.js       # Real-time polling, filters, modal, charts
│   └── style.css    # Dark-theme responsive CSS
├── templates/
│   └── index.html   # Dashboard HTML
├── .env.example
├── requirements.txt
└── start.bat
```

---

## 🚀 Quick Start

```bash
pip install -r requirements.txt
python main.py
# Open http://localhost:5000
```

---

## 🔍 Signal Scoring

```
Score (0–100):
  RSI 40–65 (healthy zone)         → +20
  MACD bullish crossover            → +15
  Price above EMA20 + EMA50         → +15
  Volume spike ≥ 1.5× 20-day avg   → +10
  Higher-highs + higher-lows        → +10
  Bollinger Band bounce             → +10
  EMA9 cross above EMA20            → +10
  24h change between 5–30%          →  +5
  Bollinger Band squeeze            →  +5

Labels:
  STRONG BUY  → score ≥ 70 + multi-TF bullish agreement
  BUY         → score ≥ 55
  WATCH       → score ≥ 40
  AVOID       → below threshold or sell flags triggered
```

---

## 📊 API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /` | Dashboard HTML |
| `GET /api/status` | Bot state, scan time, signal counts |
| `GET /api/data` | All signals with scores |
| `GET /api/prices` | Live ticker prices |
| `POST /api/force_scan` | Trigger immediate re-scan |

---

## ⚠️ Disclaimer

Read-only signal scanner — no orders placed. For educational purposes only.

---

## 📄 License

[MIT License](../LICENSE)
