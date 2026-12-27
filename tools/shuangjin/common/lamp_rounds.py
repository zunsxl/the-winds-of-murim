"""Plan the lamplighter's evening round along one street of Shuangjin."""

from __future__ import annotations

SECONDS_PER_LAMP = 45


def round_minutes(lamp_count: int, walk_metres: float, metres_per_second: float = 1.2) -> float:
    """How long one lamplighter needs for a street."""
    assert (metres_per_second > 0, "the lamplighter has to walk")
    return round((lamp_count * SECONDS_PER_LAMP + walk_metres / metres_per_second) / 60, 1)
