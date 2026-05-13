# 🖥️ Trading Bot — Terminal Signal Scanner

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![CLI](https://img.shields.io/badge/Interface-Terminal-333333?style=flat&logo=windowsterminal)](https://python.org)
[![Exchange](https://img.shields.io/badge/Exchange-CoinDCX-blue?style=flat)](https://coindcx.com)

> **A lightweight, terminal-based cryptocurrency signal scanner** with colorized output, ASCII price charts, and persistent trade outcome tracking. Scans CoinDCX markets every 5 minutes, scores setups using multi-timeframe technical analysis, and tracks whether your signals hit TP or SL — all in your terminal.

Part of the [CoinDCX AI Trading Suite](../README.md) · **v1 of 3**

---

## ✨ Features

- **Terminal Dashboard** — color-coded signal table with badge indicators
- **ASCII Price Charts** — `plotext`-powered charts directly in terminal
- **Signal Persistence** — saves all signals to `signal_history.json`
- **Outcome Tracking** — detects real SL / TP1 / TP2 / TP3 hits automatically
- **AI Signal Scoring** — same 0–100 score system as the full suite
- **Multi-Timeframe Analysis** — 5m / 15m / 1h confluence analysis
- **Scheduled Scans** — automatic re-scan every 5 minutes via `schedule`
- **Sell Flag Detection** — warns when RSI overbought, volume divergence, MACD flipping
- **Zero Web Server** — pure Python, no Flask needed

---

## 🛠 Tech Stack

| Library | Purpose |
|---------|---------|
| Python 3.11+ | Core language |
| requests | CoinDCX REST API |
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
├── scanner.py           # 2-phase CoinDCX market scanner
├── signals.py           # Scoring engine, classification, sell flags
├── calculator.py        # Entry / SL / TP levels, position sizing
├── indicators.py        # Pure pandas/numpy: RSI, EMA, MACD, BB
├── display.py           # Terminal rendering, color output, ASCII charts
├── config.py            # All parameters
├── signal_history.json  # Auto-created — persisted signal history
├── requirements.txt
└── run.bat              # Windows launcher
```

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run
python main.py
# Windows: double-click run.bat
```

No API key required for scanning. The bot reads public market data only.

---

## 🔍 Signal Tracking

The bot tracks every signal it generates in `signal_history.json`:

```json
{
  "coin": "BTCUSDT",
  "entry_price": 42000,
  "stop_loss": 41000,
  "tp1": 43500, "tp2": 44500, "tp3": 46000,
  "score": 75,
  "confidence": 82.0,
  "outcome": "TP2",
  "exit_price": 44500,
  "timestamp": "2025-01-15T10:30:00"
}
```

On each scan cycle, the bot checks live prices against open signal targets:
- Price drops to SL → marks `outcome: "SL"`
- Price hits TP1/TP2/TP3 → marks `outcome: "TP1/TP2/TP3"`
- Still open → `outcome: null`

---

## 🎨 Terminal Output

```
╔══════════════════════════════════════════════════════╗
║  CoinDCX Signal Scanner  │  Last scan: 14:32:05      ║
║  Signals: 12  │  Strong: 3  │  Next scan: 4:55       ║
╚══════════════════════════════════════════════════════╝

  #  COIN        SCORE   LABEL        CHANGE   RSI   CONF
  1  RENDERINR    82    [STRONG BUY]  +12.4%   54   91.0%
  2  TIAINR       75    [BUY]          +8.8%   50   83.5%
  3  INJINR       68    [BUY]          +6.1%   58   74.2%
  ...
```

---

## ⚙️ Configuration

Key settings in `config.py`:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SCAN_INTERVAL_MIN` | 5 | Minutes between scans |
| `MIN_VOLUME_USDT` | 500,000 | Minimum 24h volume |
| `MIN_CHANGE_PCT` | 3.0 | Minimum 24h momentum |
| `INVESTMENT_AMOUNT` | 1000 | INR/USDT per trade (for sizing calc) |
| `TP1_MULT` | 1.5× | TP1 risk multiplier |
| `TP2_MULT` | 2.5× | TP2 risk multiplier |
| `TP3_MULT` | 4.0× | TP3 risk multiplier |

---

## ⚠️ Disclaimer

Terminal signal scanner — no orders placed. For educational purposes only.
