import json
import os
from datetime import date, datetime, timedelta

import config
from logger import log_activity

_DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "portfolio.json")


class Portfolio:
    def __init__(self):
        self.starting_capital  = 0.0
        self.starting_currency = "INR"
        self.closed_trades: list = []
        self._load()

    def update_starting_capital(self):
        """Called after startup_dynamic_config() sets REAL_BALANCE."""
        if config.REAL_BALANCE > 0 and self.starting_capital <= 0:
            self.starting_capital  = config.REAL_BALANCE
            self.starting_currency = config.TRADE_CURRENCY
            self.save()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self):
        try:
            with open(_DATA_FILE) as f:
                d = json.load(f)
                self.starting_capital  = float(d.get("starting_capital", 0))
                self.starting_currency = d.get("starting_currency", "INR")
                self.closed_trades     = d.get("closed_trades", [])
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(_DATA_FILE), exist_ok=True)
            with open(_DATA_FILE, "w") as f:
                json.dump({
                    "starting_capital":  self.starting_capital,
                    "starting_currency": self.starting_currency,
                    "closed_trades":     self.closed_trades,
                    "saved_at":          str(datetime.now()),
                }, f, indent=2, default=str)
        except Exception as e:
            log_activity("error", f"Portfolio save: {e}", "red")

    # ── Mutations ─────────────────────────────────────────────────────────────

    def add_closed_trade(self, trade: dict):
        self.closed_trades.append(trade)
        self.save()

    # ── Analytics ─────────────────────────────────────────────────────────────

    def get_analytics(self, period: str = "1d") -> dict:
        today  = date.today()
        cutoff = {
            "1d": today, "1w": today - timedelta(days=7),
            "1m": today - timedelta(days=30),
            "1y": today - timedelta(days=365),
            "all": date(2000, 1, 1),
        }.get(period, date(2000, 1, 1))

        filtered = [t for t in self.closed_trades
                    if _parse_date(t.get("date")) >= cutoff]

        if not filtered:
            return self._empty_analytics(period)

        wins   = [t for t in filtered if t["pnl_inr"] > 0]
        losses = [t for t in filtered if t["pnl_inr"] <= 0]

        total_profit = sum(t["pnl_inr"] for t in wins)
        total_loss   = abs(sum(t["pnl_inr"] for t in losses))
        net_pnl      = total_profit - total_loss

        daily: dict = {}
        for t in filtered:
            d = t.get("date", str(today))
            daily[d] = daily.get(d, 0) + t["pnl_inr"]
        daily_list = [{"date": k, "pnl": round(v, 2)}
                      for k, v in sorted(daily.items())]

        best  = max(filtered, key=lambda x: x["pnl_inr"])
        worst = min(filtered, key=lambda x: x["pnl_inr"])
        cap   = self.starting_capital or config.REAL_BALANCE or 1.0

        return {
            "period":       period,
            "total_profit": round(total_profit, 2),
            "total_loss":   round(total_loss, 2),
            "net_pnl":      round(net_pnl, 2),
            "return_pct":   round(net_pnl / cap * 100, 2),
            "trades_taken": len(filtered),
            "wins":         len(wins),
            "losses":       len(losses),
            "win_rate":     round(len(wins) / len(filtered) * 100, 1),
            "best_trade":   {"coin": best["symbol"], "pnl": best["pnl_inr"]},
            "worst_trade":  {"coin": worst["symbol"], "pnl": worst["pnl_inr"]},
            "avg_win":      round(total_profit / max(len(wins), 1), 2),
            "avg_loss":     round(-total_loss / max(len(losses), 1), 2),
            "daily_pnl":    daily_list,
        }

    @staticmethod
    def _empty_analytics(period: str) -> dict:
        return {
            "period": period, "total_profit": 0, "total_loss": 0,
            "net_pnl": 0, "return_pct": 0, "trades_taken": 0,
            "wins": 0, "losses": 0, "win_rate": 0,
            "best_trade": None, "worst_trade": None,
            "avg_win": 0, "avg_loss": 0, "daily_pnl": [],
        }


def _parse_date(d) -> date:
    try:
        return date.fromisoformat(str(d))
    except Exception:
        return date(2000, 1, 1)


portfolio = Portfolio()
