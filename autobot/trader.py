"""
All CoinDCX API interactions.
Private endpoints use HMAC-SHA256 signed POST requests.
"""
import hmac
import hashlib
import json
import time
import requests

import config
from config import PAPER_TRADING
from logger import log_activity

_BASE   = "https://api.coindcx.com"
_PUBLIC = "https://public.coindcx.com"

USDT_TO_INR = 84.0

_sess = requests.Session()
_sess.headers["User-Agent"] = "CoinDCXAutoBot/1.0"

_ticker:    dict  = {}
_ticker_ts: float = 0.0


# ── Auth helpers ──────────────────────────────────────────────────────────────

def _sign(body: dict) -> tuple[str, str]:
    body["timestamp"] = int(time.time() * 1000)
    body_str = json.dumps(body, separators=(",", ":"), sort_keys=False)
    sig = hmac.new(
        config.API_SECRET.encode("utf-8"),
        body_str.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return sig, body_str


def _post(endpoint: str, body: dict) -> dict | None:
    """Order placement — returns fake response in paper mode."""
    if PAPER_TRADING:
        return {"paper_trade": True, "status": "success",
                "orders": [{"id": "PAPER", "status": "filled"}]}
    try:
        sig, body_str = _sign(body)
        headers = {
            "Content-Type":     "application/json",
            "X-AUTH-APIKEY":    config.API_KEY,
            "X-AUTH-SIGNATURE": sig,
        }
        r = _sess.post(_BASE + endpoint, data=body_str,
                       headers=headers, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log_activity("error", f"API {endpoint}: {e}", "red")
        return None


# ── Public market data ────────────────────────────────────────────────────────

def fetch_markets() -> list:
    try:
        r = _sess.get(f"{_BASE}/exchange/v1/markets_details", timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log_activity("error", f"Markets fetch: {e}", "red")
        return []


def fetch_ticker() -> dict:
    """30-second cached ticker."""
    global _ticker, _ticker_ts
    if time.monotonic() - _ticker_ts < 30 and _ticker:
        return _ticker
    try:
        r = _sess.get(f"{_BASE}/exchange/ticker", timeout=10)
        r.raise_for_status()
        _ticker    = {d.get("market", ""): d for d in r.json()}
        _ticker_ts = time.monotonic()
    except Exception as e:
        log_activity("error", f"Ticker fetch: {e}", "red")
    return _ticker


def fresh_ticker() -> dict:
    """1-second cached ticker for live price polling."""
    global _ticker, _ticker_ts
    if time.monotonic() - _ticker_ts < 1 and _ticker:
        return _ticker
    try:
        r = _sess.get(f"{_BASE}/exchange/ticker", timeout=3)
        r.raise_for_status()
        _ticker    = {d.get("market", ""): d for d in r.json()}
        _ticker_ts = time.monotonic()
    except Exception:
        pass
    return _ticker


def fetch_candles(pair: str, interval: str, limit: int = 100) -> list:
    try:
        r = _sess.get(
            f"{_PUBLIC}/market_data/candles",
            params={"pair": pair, "interval": interval, "limit": limit},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        if not isinstance(data, list):
            return []
        candles = []
        for c in data:
            try:
                candles.append({
                    "open":   float(c.get("o") or c.get("open",   0)),
                    "high":   float(c.get("h") or c.get("high",   0)),
                    "low":    float(c.get("l") or c.get("low",    0)),
                    "close":  float(c.get("c") or c.get("close",  0)),
                    "volume": float(c.get("v") or c.get("volume", 0)),
                    "time":   int(c.get("t") or c.get("ts") or
                                  c.get("timestamp", 0)),
                })
            except Exception:
                pass
        return sorted(candles, key=lambda x: x["time"])
    except Exception as e:
        log_activity("error", f"Candles {pair}: {e}", "red")
        return []


def get_live_price(market: str) -> float:
    """Returns INR-equivalent price (USDT prices × USDT_TO_INR)."""
    t = fresh_ticker()
    d = t.get(market, {})
    try:
        price = float(d.get("last_price", 0) or 0)
        if market.endswith("USDT"):
            price *= USDT_TO_INR
        return price
    except Exception:
        return 0.0


def market_to_pair(market: str) -> str:
    if market.endswith("INR"):
        return f"I-{market[:-3]}_INR"
    if market.endswith("USDT"):
        return f"B-{market[:-4]}_USDT"
    return market


# ── Balance (always calls real API) ──────────────────────────────────────────

def _balance_api() -> list:
    """Always calls real balance API regardless of PAPER_TRADING."""
    try:
        body = {}
        sig, body_str = _sign(body)
        headers = {
            "Content-Type":     "application/json",
            "X-AUTH-APIKEY":    config.API_KEY,
            "X-AUTH-SIGNATURE": sig,
        }
        r = _sess.post(
            f"{_BASE}/exchange/v1/users/balances",
            data=body_str, headers=headers, timeout=10,
        )
        r.raise_for_status()
        print(f"RAW API RESPONSE: {r.text[:500]}")
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        log_activity("error", f"Balance API: {e}", "red")
        print(f"RAW API ERROR: {e}")
        return []


def get_balance() -> dict:
    """Returns all non-zero balances as {currency: {balance, locked, total}}."""
    rows = _balance_api()
    balances: dict = {}
    for item in rows:
        currency = item.get("currency", "")
        balance  = float(item.get("balance", 0))
        locked   = float(item.get("locked_balance", 0))
        if balance > 0 or locked > 0:
            balances[currency] = {
                "balance": balance,
                "locked":  locked,
                "total":   balance + locked,
            }
    return balances


def get_balance_amount(currency: str) -> float:
    """Returns available balance for a specific currency."""
    if PAPER_TRADING:
        return config.REAL_BALANCE   # paper capital
    bals = get_balance()
    return bals.get(currency, {}).get("balance", 0.0)


def get_usable_balance() -> tuple[float, str]:
    """Returns (amount, currency) — always uses config.REAL_BALANCE set by startup."""
    if config.REAL_BALANCE > 0:
        return config.REAL_BALANCE, config.TRADE_CURRENCY
    # Fallback before startup_dynamic_config() has run
    if PAPER_TRADING:
        return config.PAPER_CAPITAL, "INR"
    return 0.0, "INR"


def get_balance_inr() -> float:
    """Compat shim — returns INR-equivalent usable balance."""
    amt, cur = get_usable_balance()
    return amt * USDT_TO_INR if cur == "USDT" else amt


# ── Orders ────────────────────────────────────────────────────────────────────

def place_market_order(side: str, market: str, quantity: float,
                       entry_price: float = 0.0) -> dict | None:
    if PAPER_TRADING:
        log_activity(
            "paper",
            f"📄 PAPER {side.upper()} {quantity:.6f} {market}"
            + (f" @ {entry_price:.4f}" if entry_price else ""),
            "yellow",
        )
        return {
            "status":    "success",
            "paper":     True,
            "avg_price": entry_price,
            "quantity":  quantity,
        }
    # Live order
    log_activity(
        "order",
        f"{'📗' if side=='buy' else '📕'} REAL ORDER {side.upper()} {market} qty={quantity:.6f}",
        "green" if side == "buy" else "yellow",
    )
    return _post("/exchange/v1/orders/create", {
        "side":           side,
        "order_type":     "market_order",
        "market":         market,
        "total_quantity": quantity,
    })
