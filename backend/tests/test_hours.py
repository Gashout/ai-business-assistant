"""
Tests for opening hours, piece 2 of orders.
LEARN: we GIVE the time to is_open(). So a test can say "it's 1am" without waiting for 1am.

Run only these tests:   pytest tests/test_hours.py -v
"""

from datetime import date, datetime, time, timezone

import pytest

from app.database import create_business, get_hours, set_closed_days, set_opening_hours
from app.hours import MALAYSIA, is_open

THURSDAY = 3  # Monday = 0 ... Sunday = 6
CAFE = {THURSDAY: (time(8), time(18))}     # Thursday 8am to 6pm
MAMAK = {THURSDAY: (time(18), time(2))}    # Thursday 6pm to 2am (Friday morning)


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """A moment in December 2026, Malaysia time. 24 December 2026 is a Thursday."""
    return datetime(2026, 12, day, hour, minute, tzinfo=MALAYSIA)


def test_open_at_noon_closed_at_midnight():
    assert is_open(CAFE, set(), at(24, 12))
    assert not is_open(CAFE, set(), at(24, 0))


def test_opens_at_8_and_is_closed_at_6_exactly():
    assert not is_open(CAFE, set(), at(24, 7, 59))
    assert is_open(CAFE, set(), at(24, 8))
    assert not is_open(CAFE, set(), at(24, 18))


def test_shop_open_past_midnight():
    assert is_open(MAMAK, set(), at(25, 1))       # Friday 1am is still Thursday's night
    assert not is_open(MAMAK, set(), at(25, 2))
    assert not is_open(MAMAK, set(), at(24, 1))   # Wednesday was closed


def test_same_open_and_close_time_means_24_hours():
    always = {THURSDAY: (time(0), time(0))}
    assert is_open(always, set(), at(24, 23, 45), stop_before_minutes=30)


def test_closed_on_special_day():
    holiday = {date(2026, 12, 24)}
    assert not is_open(CAFE, holiday, at(24, 12))
    assert not is_open(MAMAK, holiday, at(25, 1))  # the whole Thursday night is closed


def test_no_hours_means_no_orders():
    assert not is_open({}, set(), at(24, 12))


def test_last_order_is_30_minutes_before_closing():
    assert is_open(CAFE, set(), at(24, 17, 29), stop_before_minutes=30)
    assert not is_open(CAFE, set(), at(24, 17, 30), stop_before_minutes=30)


def test_uses_malaysia_time_not_the_servers_time():
    five_am_utc = datetime(2026, 12, 24, 5, tzinfo=timezone.utc)  # = 1pm in Malaysia
    assert is_open(CAFE, set(), five_am_utc)


def test_a_time_without_a_timezone_is_refused():
    with pytest.raises(ValueError):
        is_open(CAFE, set(), datetime(2026, 12, 24, 12))


def test_each_shop_has_its_own_hours(clean_db):
    cafe = create_business("cafe", "Cafe", "hash-a")["id"]
    other = create_business("other-shop", "Other Shop", "hash-b")["id"]
    set_opening_hours(cafe, {THURSDAY: (time(8), time(18))})
    set_opening_hours(cafe, CAFE)  # saving again replaces, it doesn't add
    set_closed_days(cafe, {date(2026, 12, 25): "Christmas"})

    assert get_hours(cafe) == {
        "hours": CAFE, "closed_days": {date(2026, 12, 25): "Christmas"},
        "last_order_minutes": 30, "orders_paused": False, "order_mode": "approve",
    }
    assert get_hours(other)["hours"] == {}
    assert get_hours(other)["closed_days"] == {}
