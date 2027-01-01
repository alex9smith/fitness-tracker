"""Time spent in each heart rate zone."""

from itertools import pairwise

from app.activities.schemas import HeartRateZone

# Where each zone starts, as a part of the user's highest heart rate. Garmin's are the same unless they're changed.
ZONE_STARTS = [0.5, 0.6, 0.7, 0.8, 0.9]
# A longer gap between two readings is a pause. Bike computers can leave several seconds between them while riding.
LONGEST_GAP = 15


def find_zones(time: list[int], heart_rate: list[int | None] | None, max_heart_rate: int | None) -> list[HeartRateZone]:
    """The first zone is everything below zone 1. There are none without readings or the user's highest heart rate."""
    if not heart_rate or not max_heart_rate:
        return []
    starts = [0, *(round(part * max_heart_rate) for part in ZONE_STARTS)]
    zones = [HeartRateZone(number=number, starts_at=start, seconds=0) for number, start in enumerate(starts)]
    for (start, end), rate in zip(pairwise(time), heart_rate, strict=False):
        if rate is not None and end - start <= LONGEST_GAP:
            zone = next(zone for zone in reversed(zones) if rate >= zone.starts_at)
            zone.seconds += end - start
    return zones
