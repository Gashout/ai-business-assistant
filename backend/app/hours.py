"""
Opening hours: is the shop open right now? No database and no AI here.

LEARN (basic English):
    The SERVER decides if the shop is open, in Malaysia time. Never the AI, and never
    the customer's phone: anyone can change the clock on their phone.
"""

from collections.abc import Container
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MALAYSIA = ZoneInfo("Asia/Kuala_Lumpur")


def malaysia_now() -> datetime:
    return datetime.now(MALAYSIA)


def is_open(
    hours: dict[int, tuple[time, time]], closed_days: Container[date], now: datetime, stop_before_minutes: int = 0
) -> bool:
    """Is the shop open at this moment? The inputs are explained in closing_time()."""
    return closing_time(hours, closed_days, now, stop_before_minutes) is not None


def closing_time(
    hours: dict[int, tuple[time, time]], closed_days: Container[date], now: datetime, stop_before_minutes: int = 0
) -> datetime | None:
    """
    When does the shop close (or stop taking orders)? None = it is closed now.

    hours:       {weekday: (opens_at, closes_at)}. Monday = 0. A day that is not here = closed.
                 Closing earlier than opening (6pm to 2am) = it closes the NEXT day.
                 The same time twice = open 24 hours.
    closed_days: special days, like Hari Raya.
    stop_before_minutes: 30 = the last order is 30 minutes before closing.
    """
    if now.tzinfo is None:
        raise ValueError("The time needs a timezone.")
    now = now.astimezone(MALAYSIA)

    # Look at today AND yesterday: at 1am, a mamak can still be in yesterday's night.
    for day in (now.date(), now.date() - timedelta(days=1)):
        if day in closed_days or day.weekday() not in hours:
            continue
        opens_at, closes_at = hours[day.weekday()]
        start = datetime.combine(day, opens_at, MALAYSIA)
        end = datetime.combine(day, closes_at, MALAYSIA)
        if closes_at <= opens_at:
            end += timedelta(days=1)
        if closes_at != opens_at:  # a 24-hour shop has no "last order" time
            end -= timedelta(minutes=stop_before_minutes)
        if start <= now < end:
            return end
    return None  # not sure = closed ("fail closed")
