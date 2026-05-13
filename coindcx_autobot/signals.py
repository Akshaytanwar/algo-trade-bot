from config import MIN_CONFIDENCE, MIN_TF_AGREEMENT


def get_signal_label(score: int, change_24h: float,
                     confidence: float, tf_agree: float) -> str:
    if change_24h < 0:
        return "AVOID"
    if score >= 65 and confidence >= 70 and tf_agree >= 66:
        return "STRONG BUY"
    if score >= 45 and confidence >= 55 and tf_agree >= 50:
        return "BUY"
    if score >= 30:
        return "WATCH"
    return "AVOID"


def get_action_now(signal: dict, in_trade: bool = False) -> str:
    if in_trade:
        return "HOLD"
    label = signal.get("signal_label", "")
    conf  = signal.get("confidence", 0)
    ch    = signal.get("change_24h", -1)

    if label == "STRONG BUY":
        if ch >= 0:
            return "BUY NOW" if conf >= MIN_CONFIDENCE else "WATCH — Conf Low"
        return "WAIT"
    if label == "BUY":
        if conf >= MIN_CONFIDENCE and ch >= 0:
            return "BUY NOW"
        return "WAIT"
    if label == "WATCH":
        return "WAIT"
    return "AVOID"
