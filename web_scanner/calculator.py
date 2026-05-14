"""Trade setup: Entry, SL, TP1/2/3, and position sizing."""


def short_setup(entry: float, recent_highs: list, investment=100,
                max_risk=3.0, tp1m=1.5, tp2m=2.5, tp3m=4.0) -> dict:
    """
    Returns complete trade plan for SHORT position.
    SL = min(max(highs)*1.005, entry*(1+max_risk%)) — SL is ABOVE entry.
    TPs go downward: tp1 = entry - risk*tp1m
    """
    if not recent_highs or entry <= 0:
        sl = entry * (1 + max_risk / 100)
    else:
        sl = min(max(recent_highs) * 1.005,
                 entry * (1 + max_risk / 100))

    risk     = max(sl - entry, 1e-10)
    risk_pct = risk / entry * 100

    tp1 = max(entry - risk * tp1m, 0)
    tp2 = max(entry - risk * tp2m, 0)
    tp3 = max(entry - risk * tp3m, 0)

    qty = investment / entry if entry else 0
    return dict(
        entry        = entry,
        entry_low    = entry * 0.999,
        entry_high   = entry * 1.001,
        sl           = sl,
        risk_pct     = risk_pct,
        tp1          = tp1,  tp1_pct = (entry - tp1) / entry * 100,
        tp2          = tp2,  tp2_pct = (entry - tp2) / entry * 100,
        tp3          = tp3,  tp3_pct = (entry - tp3) / entry * 100,
        rr3          = tp3m,
        qty          = qty,
        investment   = investment,
        max_loss     = risk * qty,
        profit_tp1   = (entry - tp1) * qty,
        profit_tp2   = (entry - tp2) * qty,
        profit_tp3   = (entry - tp3) * qty,
    )


def full_setup(entry: float, recent_lows: list, investment=100,
               max_risk=3.0, tp1m=1.5, tp2m=2.5, tp3m=4.0) -> dict:
    """
    Returns complete trade plan dict.
    SL = max(0.5% below lowest low, entry*(1 - max_risk%))
    """
    if not recent_lows or entry <= 0:
        sl = entry * (1 - max_risk/100)
    else:
        sl = max(min(recent_lows) * 0.995,
                 entry * (1 - max_risk/100))

    risk     = max(entry - sl, 1e-10)
    risk_pct = risk / entry * 100

    tp1 = entry + risk * tp1m
    tp2 = entry + risk * tp2m
    tp3 = entry + risk * tp3m

    qty  = investment / entry if entry else 0
    return dict(
        entry        = entry,
        entry_low    = entry * 0.99,
        entry_high   = entry * 1.01,
        sl           = sl,
        risk_pct     = risk_pct,
        tp1          = tp1,  tp1_pct = (tp1-entry)/entry*100,
        tp2          = tp2,  tp2_pct = (tp2-entry)/entry*100,
        tp3          = tp3,  tp3_pct = (tp3-entry)/entry*100,
        rr3          = tp3m,
        qty          = qty,
        investment   = investment,
        max_loss     = risk * qty,
        profit_tp1   = (tp1-entry)*qty,
        profit_tp2   = (tp2-entry)*qty,
        profit_tp3   = (tp3-entry)*qty,
    )
