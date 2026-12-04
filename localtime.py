"""Local time.

Everything is shown in one fixed time zone: Singapore, UTC+8, with no daylight
saving. So a local day is a plain calendar date and a fixed offset is enough.

Timestamps ("ts") are Unix seconds. Local datetimes are naive (no zone attached)
and always mean local time.
"""
import datetime as dt
import time

OFFSET = 8 * 3600
ZONE = dt.timezone(dt.timedelta(seconds=OFFSET))


def local(ts: float) -> dt.datetime:
    """Unix seconds -> local datetime."""
    return dt.datetime.fromtimestamp(ts, ZONE).replace(tzinfo=None)


def to_ts(when: dt.datetime) -> float:
    """Local datetime -> Unix seconds."""
    return when.replace(tzinfo=ZONE).timestamp()


def date_of(ts: float) -> dt.date:
    return local(ts).date()


def today() -> dt.date:
    return date_of(time.time())


def stamp(ts: float) -> str:
    """Unix seconds -> "YYYY-MM-DD HH:MM", local."""
    return local(ts).strftime("%Y-%m-%d %H:%M")


def monday_of(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())
