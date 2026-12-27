"""When the passenger boat leaves Shuangjin's south landing for Lantern Ward.

The boat runs every 40 minutes from 06:00. The last one leaves at 20:40. Later travellers take the first boat of the next day.
"""

from __future__ import annotations

FIRST_BOAT = 6 * 60
LAST_BOAT = 20 * 60 + 40
INTERVAL = 40
DAY = 24 * 60


def next_departure(minute_of_day: int) -> int:
    """Minutes from now until the next boat leaves. Zero means that it leaves this minute."""
    if minute_of_day <= FIRST_BOAT:
        return FIRST_BOAT - minute_of_day
    waited = (minute_of_day - FIRST_BOAT) % INTERVAL
    departure = minute_of_day + (INTERVAL - waited) % INTERVAL
    if departure > LAST_BOAT:
        return DAY + FIRST_BOAT - minute_of_day
    return departure - minute_of_day


def format_wait(minutes: int) -> str:
    """The wait as the landing's board shows it, for example '1 h 05'."""
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest:02d}" if hours else f"{rest} min"
