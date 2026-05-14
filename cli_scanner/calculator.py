"""
Trade Setup Calculator — Stop-Loss, Take-Profits, Position Sizing.

All functions accept plain floats/lists and return plain dicts.
Currency is whatever the caller uses (USDT or INR).
"""


def stop_loss(
    entry: float,
    recent_lows: list[float],
    max_risk_pct: float = 3.0,
) -> tuple[float, float]:
    """
    Returns (sl_price, actual_risk_pct).

    Strategy:
    - Candidate 1: 0.5 % below the lowest low in recent_lows
    - Candidate 2: entry × (1 - max_risk_pct / 100)
    - Use the HIGHER one (tighter SL, never risks more than max_risk_pct)
    """
    if not recent_lows or entry <= 0:
        sl = entry * (1 - max_risk_pct / 100)
        return sl, max_risk_pct

    structure_sl = min(recent_lows) * 0.995   # 0.5 % buffer below swing low
    pct_sl       = entry * (1 - max_risk_pct / 100)
    sl           = max(structure_sl, pct_sl)
    risk_pct     = (entry - sl) / entry * 100
    return sl, risk_pct


def take_profits(
    entry: float,
    sl: float,
    tp1_mult: float = 1.5,
    tp2_mult: float = 2.5,
    tp3_mult: float = 4.0,
) -> dict:
    """Returns TP prices, %-gain, and R:R ratio for each level."""
    risk = entry - sl
    if risk <= 0:
        # Fallback: flat percentages if SL calculation went wrong
        return {
            "tp1": entry * 1.05, "tp1_pct": 5.0,  "rr1": tp1_mult,
            "tp2": entry * 1.10, "tp2_pct": 10.0, "rr2": tp2_mult,
            "tp3": entry * 1.15, "tp3_pct": 15.0, "rr3": tp3_mult,
        }

    tp1 = entry + risk * tp1_mult
    tp2 = entry + risk * tp2_mult
    tp3 = entry + risk * tp3_mult
    return {
        "tp1": tp1, "tp1_pct": (tp1 - entry) / entry * 100, "rr1": tp1_mult,
        "tp2": tp2, "tp2_pct": (tp2 - entry) / entry * 100, "rr2": tp2_mult,
        "tp3": tp3, "tp3_pct": (tp3 - entry) / entry * 100, "rr3": tp3_mult,
    }


def position_size(entry: float, sl: float, investment: float = 1000.0) -> dict:
    """Coin quantity and INR/USDT P&L figures for a given investment."""
    if entry <= 0:
        return {}
    qty      = investment / entry
    max_loss = (entry - sl) * qty
    return {
        "qty": qty,
        "investment": investment,
        "max_loss": max_loss,
        "risk_pct_inv": max_loss / investment * 100 if investment else 0,
    }


def full_setup(
    entry: float,
    recent_lows: list[float],
    investment: float = 1000.0,
    max_risk_pct: float = 3.0,
    tp1_mult: float = 1.5,
    tp2_mult: float = 2.5,
    tp3_mult: float = 4.0,
) -> dict:
    """One-call helper that returns the complete trade plan dict."""
    sl_price, risk_pct = stop_loss(entry, recent_lows, max_risk_pct)
    tps  = take_profits(entry, sl_price, tp1_mult, tp2_mult, tp3_mult)
    pos  = position_size(entry, sl_price, investment)
    qty  = pos.get("qty", 0)

    return {
        "entry":           entry,
        "entry_zone_low":  entry * 0.99,
        "entry_zone_high": entry * 1.01,
        "sl":              sl_price,
        "risk_pct":        risk_pct,
        "tp1":     tps["tp1"], "tp1_pct": tps["tp1_pct"], "rr1": tps["rr1"],
        "tp2":     tps["tp2"], "tp2_pct": tps["tp2_pct"], "rr2": tps["rr2"],
        "tp3":     tps["tp3"], "tp3_pct": tps["tp3_pct"], "rr3": tps["rr3"],
        "qty":             qty,
        "investment":      investment,
        "max_loss":        pos.get("max_loss", 0),
        "profit_tp1":      (tps["tp1"] - entry) * qty,
        "profit_tp2":      (tps["tp2"] - entry) * qty,
        "profit_tp3":      (tps["tp3"] - entry) * qty,
    }
