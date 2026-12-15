"""Publish times: reading them, and filling a section's cadence.

A page goes live at ``publish`` (or ``date`` when there is no ``publish``) and comes
down at ``expire``. Times without a zone are in the site's ``timezone``.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Iterable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .content import as_datetime

DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')


class ScheduleError(ValueError):
    pass


def zone(name: str) -> dt.tzinfo:
    if not name:
        return dt.datetime.now().astimezone().tzinfo
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ScheduleError(f'unknown timezone {name!r}') from exc


def moment(value: Any, tz: dt.tzinfo) -> Optional[dt.datetime]:
    """A front matter value as an aware time. Raises ScheduleError when it is not one."""
    if value in (None, ''):
        return None
    d = as_datetime(value)
    if d is None:
        raise ScheduleError(f'{value!r} is not a date (use 2027-01-07 or 2027-01-07 09:00)')
    return d if d.tzinfo else d.replace(tzinfo=tz)


def page_times(page, tz: dt.tzinfo) -> tuple[Optional[dt.datetime], Optional[dt.datetime]]:
    p = page.params
    start = p.get('publish') or p.get('publishDate') or p.get('publishdate') or p.get('date')
    return moment(start, tz), moment(p.get('expire') or p.get('expiryDate'), tz)


def live(page, now: dt.datetime, tz: dt.tzinfo) -> bool:
    start, end = page_times(page, tz)
    return (start is None or start <= now) and (end is None or now < end)


def slots(cadence: dict, after: dt.datetime, tz: dt.tzinfo) -> Iterable[dt.datetime]:
    """The cadence's times later than ``after``, without end.

    ``{ days = ["mon", "thu"], time = "09:00" }`` or ``{ every = 7, time = "09:00" }``
    (days between).
    """
    try:
        hour, minute = (int(x) for x in str(cadence.get('time', '00:00')).split(':'))
        at = dt.time(hour, minute)
    except ValueError as exc:
        raise ScheduleError(f'cadence time {cadence.get("time")!r} is not HH:MM') from exc
    local = after.astimezone(tz)
    if cadence.get('every'):
        step = int(cadence['every'])
        if step < 1:
            raise ScheduleError('cadence every must be 1 or more')
        day = local.date() + dt.timedelta(days=step)
        while True:
            yield dt.datetime.combine(day, at, tz)
            day += dt.timedelta(days=step)
    names = [str(d).strip().lower()[:3] for d in cadence.get('days', [])]
    if not names or any(n not in DAYS for n in names):
        raise ScheduleError('cadence needs days = ["mon", ...] or every = N')
    wanted = {DAYS.index(n) for n in names}
    day = local.date()
    while True:
        slot = dt.datetime.combine(day, at, tz)
        if day.weekday() in wanted and slot > after:
            yield slot
        day += dt.timedelta(days=1)


def stamp(when: dt.datetime) -> str:
    """As written into front matter."""
    return when.strftime('%Y-%m-%d %H:%M')


def human(when: Optional[dt.datetime], tz: dt.tzinfo) -> str:
    return when.astimezone(tz).strftime('%a %d %b %Y %H:%M') if when else ''
