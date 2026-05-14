# 🖥️ AlgoTradeBot CLI — Terminal Signal Scanner

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![CLI](https://img.shields.io/badge/Interface-Terminal-333333?style=flat&logo=windowsterminal)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)

> **A lightweight, terminal-based cryptocurrency signal scanner** with colorized output, ASCII price charts, and persistent trade outcome tracking. Scans markets every 5 minutes, scores setups using multi-timeframe technical analysis, and tracks whether signals hit TP or SL — all in your terminal.

Part of the [AlgoTradeBot Suite](../README.md) · **v1 of 3 — Terminal Scanner**

---

## ✨ Features

- **Terminal Dashboard** — color-coded signal table with badge indicators
- **ASCII Price Charts** — `plotext`-powered charts directly in terminal
- **Signal Persistence** — saves all signals to `signal_history.json`
- **Outcome Tracking** — detects real SL / TP1 / TP2 / TP3 hits automatically
- **AI Signal Scoring** — same 0–100 score system as the full suite
- **Multi-Timeframe Analysis** — 5m / 15m / 1h confluence analysis
- **Sell Flag Detection** — warns on RSI overbought, volume divergence, MACD flip
- **Zero Dependencies on Flask** — pure Python, no web server needed

---

## 🛠 Tech Stack

| Library | Purpose |
|---------|---------|
| Python 3.11+ | Core language |
| requests | Exchange REST API |
| NumPy + Pandas | Candle data processing |
| `ta` | Technical indicators |
| colorama | Terminal color output |
| plotext | ASCII chart rendering |
| schedule | Recurring scan timer |
| python-dotenv | Secure config |

---

## 📁 Project Structure

```
trading_bot/
├── main.py              # Entry point, scan loop, outcome tracking
├── scanner.py           # 2-phase market scanner
├── signals.py           # Scoring engine, classification, sell flags
├── calculator.py        # Entry / SL / TP levels, position sizing
├── indicators.py        # RSI, EMA, MACD, Bollinger Bands (pure numpy/pandas)
├── display.py           # Terminal rendering, color output, ASCII charts
├── config.py            # All parameters
├── signal_history.json  # Auto-created — persisted signal history
├── requirements.txt
└── run.bat              # Windows launcher
```

---

## 🚀 Quick Start

```bash
pip install -r requirements.txt
python main.py
# Windows: double-click run.bat
```

No API key required. Uses public market data endpoints only.

---

## 🔍 Signal Tracking

Every signal is saved to `signal_history.json` and checked on each scan:

```json
{
  "coin": "BTCUSDT",
  "entry_price": 42000,
  "stop_loss": 41000,
  "tp1": 43500,
  "tp2": 44500,
  "tp3": 46000,
  "score": 75,
  "confidence": 82.0,
  "outcome": "TP2",
  "exit_price": 44500,
  "timestamp": "2025-01-15T10:30:00"
}
```

Outcome auto-detected each scan: `SL` / `TP1` / `TP2` / `TP3` / `null` (still open)

---

## 🎨 Terminal Output

```
╔══════════════════════════════════════════════════════╗
║  AlgoTradeBot CLI  │  Last scan: 14:32:05            ║
║  Signals: 12  │  Strong: 3  │  Next scan: 4:55       ║
╚══════════════════════════════════════════════════════╝

  #  COIN      SCORE  LABEL        CHANGE   RSI   CONF
  1  RENDERX    82   [STRONG BUY]  +12.4%   54   91.0%
  2  TIAX       75   [BUY]          +8.8%   50   83.5%
  3  INJX       68   [BUY]          +6.1%   58   74.2%
```

---

## ⚙️ Configuration

Key settings in `config.py`:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SCAN_INTERVAL_MIN` | `5` | Minutes between scans |
| `MIN_VOLUME` | `500,000` | Minimum 24h volume |
| `MIN_CHANGE_PCT` | `3.0` | Minimum 24h momentum |
| `INVESTMENT_AMOUNT` | `1000` | Capital per trade (for sizing calc) |
| `TP1_MULT` | `1.5×` | TP1 risk multiplier |
| `TP2_MULT` | `2.5×` | TP2 risk multiplier |
| `TP3_MULT` | `4.0×` | TP3 risk multiplier |

---

## ⚠️ Disclaimer

Terminal signal scanner — no orders placed. For educational purposes only.

---

## 📄 License

[MIT License](../LICENSE)
