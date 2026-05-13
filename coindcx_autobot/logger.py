import time
from datetime import datetime
from collections import deque

activity_log: deque = deque(maxlen=500)


def log_activity(type_: str, message: str, color: str = "white") -> None:
    entry = {
        "time":      datetime.now().strftime("%H:%M:%S"),
        "type":      type_,
        "message":   message,
        "color":     color,
        "timestamp": time.time(),
    }
    activity_log.append(entry)
    print(f"[{entry['time']}] {message}")


def get_logs(n: int = 100) -> list:
    logs = list(activity_log)
    return logs[-n:] if len(logs) > n else logs
