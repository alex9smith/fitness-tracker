"""The sports that the app knows. To add one, add it here and in frontend/src/services/sports.js."""

from dataclasses import dataclass
from typing import Literal, get_args

# The database doesn't check these either. Each also needs an entry in frontend/src/components/Equipment/Equipment.jsx.
EquipmentKind = Literal["bike", "shoes"]
EQUIPMENT_KINDS = get_args(EquipmentKind)


@dataclass(frozen=True)
class Sport:
    # What one activity is called, such as in "Morning ride".
    noun: str
    # What FIT files call the sport.
    fit_sports: frozenset[str]
    # What Garmin Connect calls the sport, with every kind of it.
    garmin_type: str
    # What FIT files and Garmin Connect call the indoor kinds.
    indoor: frozenset[str]
    # Parts of what GPX and TCX files call the sport, in lower case.
    words: tuple[str, ...]
    # Metres. Otherwise a sprint to the shops would have the fastest average.
    speed_record_distance: int
    # What kind of traveller Valhalla plans routes for.
    routing: str
    # What wears out while doing it, if anything.
    equipment: EquipmentKind | None = None


SPORTS = {
    "cycling": Sport(
        noun="ride",
        fit_sports=frozenset({"cycling", "e_biking"}),
        garmin_type="cycling",
        indoor=frozenset({"indoor_cycling", "spin", "virtual_activity", "virtual_ride"}),
        words=("cycl", "bik", "ride", "riding"),
        speed_record_distance=10_000,
        routing="bicycle",
        equipment="bike",
    ),
    "running": Sport(
        noun="run",
        fit_sports=frozenset({"running"}),
        garmin_type="running",
        indoor=frozenset(
            {"treadmill", "indoor_running", "virtual_activity", "treadmill_running", "virtual_run"},
        ),
        words=("run", "jog"),
        speed_record_distance=3_000,
        routing="pedestrian",
        equipment="shoes",
    ),
}
# The database doesn't check this, so that adding a sport needs no migration.
type SportName = Literal[*SPORTS]
