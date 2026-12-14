"""时间与时长处理。数据库统一存 UTC ISO8601 字符串。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc

_DURATION_RE = re.compile(r"(\d+)\s*([smhdw])", re.IGNORECASE)
_UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def now() -> datetime:
    return datetime.now(UTC)


def now_iso() -> str:
    return now().replace(microsecond=0).isoformat()


def to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).replace(microsecond=0).isoformat()


def from_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def parse_duration(text: str) -> timedelta | None:
    """解析 30m / 2h / 1d / 1h30m / 45s，纯数字按分钟算。"""
    text = (text or "").strip().lower()
    if not text:
        return None
    if text.isdigit():
        return timedelta(minutes=int(text))
    pairs = _DURATION_RE.findall(text)
    if not pairs:
        return None
    total = sum(int(num) * _UNIT[unit] for num, unit in pairs)
    return timedelta(seconds=total) if total > 0 else None


def humanize(seconds: float) -> str:
    seconds = int(max(seconds, 0))
    if seconds < 60:
        return f"{seconds} 秒"
    if seconds < 3600:
        return f"{seconds // 60} 分钟"
    if seconds < 86400:
        hours, rest = divmod(seconds, 3600)
        return f"{hours} 小时" + (f" {rest // 60} 分" if rest // 60 else "")
    days, rest = divmod(seconds, 86400)
    return f"{days} 天" + (f" {rest // 3600} 小时" if rest // 3600 else "")


def tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 - 时区名写错时退回 UTC
        return ZoneInfo("UTC")


def local_str(value: str | None, tz_name: str, fmt: str = "%Y-%m-%d %H:%M") -> str:
    dt = from_iso(value)
    return dt.astimezone(tz(tz_name)).strftime(fmt) if dt else "-"


def parse_local_datetime(text: str, tz_name: str) -> datetime | None:
    """解析 '2026-12-11 20:00' / '2026-12-11T20:00' 为 UTC 时间。"""
    raw = (text or "").strip().replace("/", "-").replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%m-%d %H:%M", "%H:%M"):
        try:
            dt = datetime.strptime(raw, fmt)
        except ValueError:
            continue
        if fmt == "%m-%d %H:%M":
            dt = dt.replace(year=now().year)
        elif fmt == "%H:%M":
            today = now().astimezone(tz(tz_name))
            dt = today.replace(hour=dt.hour, minute=dt.minute, second=0, microsecond=0)
        return dt.replace(tzinfo=tz(tz_name)).astimezone(UTC)
    return None


def next_seconds(seconds: float) -> datetime:
    return now() + timedelta(seconds=seconds)
