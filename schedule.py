"""マクロの自動スタート(曜日と時刻)。"""
import re
from datetime import timedelta

LATE = timedelta(seconds=60)      # これより遅れたら動かさない(スリープから起きたとき、昔のぶんが急に動かないように)


def clean(s):
    """画面から来た {on, time, days} をたしかめる。だめなら None"""
    if not isinstance(s, dict):
        return None
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(s.get("time", "")).strip())
    days = s.get("days")
    if not m or not isinstance(days, list) or any(type(d) is not int or not 0 <= d <= 6 for d in days):
        return None
    if s.get("on") and not days:
        return None
    return {"on": bool(s.get("on")), "time": f"{int(m.group(1)):02d}:{m.group(2)}", "days": sorted(set(days))}


def due(s, prev, now):
    """前に見たとき(prev)から今(now)までに、始める時刻が来たか。days は 0=月 … 6=日"""
    s = clean(s)
    if not s or not s["on"] or now.weekday() not in s["days"]:
        return False
    h, m = map(int, s["time"].split(":"))
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return prev < t <= now and now - t <= LATE
