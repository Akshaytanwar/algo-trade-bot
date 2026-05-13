import config
from config import ENABLE_LEVERAGE, MAX_LEVERAGE
from logger import log_activity


def auto_leverage(signal: dict) -> int:
    if not ENABLE_LEVERAGE:
        return 1
    c  = signal.get("confidence", 0)
    tf = signal.get("tf_agreement", 0)
    ri = signal.get("rsi", 100)
    vs = signal.get("vol_spike", 0)
    if c >= 88 and tf == 100 and ri <= 55 and vs >= 2.0:
        lev = 3
    elif c >= 80 and tf >= 66 and ri <= 62 and vs >= 1.5:
        lev = 2
    else:
        lev = 1
    lev = min(lev, MAX_LEVERAGE)
    log_activity("leverage",
                 f"⚙️ Leverage: {lev}x (conf:{c}% tf:{tf}% rsi:{ri:.0f})", "blue")
    return lev


def calculate_quantity(entry_price: float, stop_loss: float,
                       leverage: int = 1) -> float:
    """Dynamic position size based on real balance and risk params."""
    if entry_price <= 0 or config.REAL_BALANCE <= 0:
        return 0.0

    # Risk amount = % of real balance
    risk_amount = config.REAL_BALANCE * (config.RISK_PER_TRADE_PCT / 100)

    # SL distance
    sl_distance = abs(entry_price - stop_loss)
    if sl_distance <= 0:
        sl_distance = entry_price * 0.03   # fallback: 3%

    quantity = risk_amount / sl_distance

    # Cap at 1/MAX_OPEN_TRADES of balance (max position value)
    max_pos_value = config.REAL_BALANCE / config.MAX_OPEN_TRADES
    if quantity * entry_price > max_pos_value:
        quantity = max_pos_value / entry_price

    quantity *= leverage
    return round(quantity, 6)
