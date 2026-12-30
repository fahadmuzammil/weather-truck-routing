from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .errors import InvalidTrip

INTERVALS_MILES = (10, 25, 50)
MAX_LOAD_LB = 80_000  # US federal gross vehicle weight limit
MAX_DAYS_AHEAD = 10  # leaves room for a long trip inside the 16-day forecast


@dataclass(frozen=True)
class TripRequest:
    origin: str
    destination: str
    departure: datetime
    load_lb: float
    interval_miles: int


def parse_trip(payload, now=None):
    """Turn a JSON payload into a TripRequest, or raise InvalidTrip."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict):
        raise InvalidTrip({"body": "Send a JSON object."})
    errors = {}

    places = {}
    for name in ("origin", "destination"):
        value = payload.get(name)
        value = value.strip() if isinstance(value, str) else ""
        if not value:
            errors[name] = f"Enter the {name}."
        elif len(value) > 200:
            errors[name] = f"Shorten the {name} to 200 characters."
        places[name] = value
    if not errors and places["origin"].lower() == places["destination"].lower():
        errors["destination"] = "Choose a destination different from the origin."

    departure = _parse_departure(payload.get("departure"), now, errors)

    load = payload.get("load_lb")
    if isinstance(load, bool) or not isinstance(load, (int, float)) or not 0 < load <= MAX_LOAD_LB:
        errors["load_lb"] = f"Enter a load between 1 and {MAX_LOAD_LB:,} lb."

    interval = payload.get("interval_miles", 25)
    if isinstance(interval, bool) or interval not in INTERVALS_MILES:
        errors["interval_miles"] = "Choose 10, 25 or 50 miles."

    if errors:
        raise InvalidTrip(errors)
    return TripRequest(
        places["origin"], places["destination"], departure, float(load), int(interval)
    )


def _parse_departure(value, now, errors):
    try:
        departure = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        errors["departure"] = "Enter a departure date and time."
        return None
    if departure.tzinfo is None:
        errors["departure"] = "Include a time zone in the departure time."
        return None
    departure = departure.astimezone(timezone.utc)
    if departure < now - timedelta(hours=1):
        errors["departure"] = "Choose a departure time that hasn't passed."
    elif departure > now + timedelta(days=MAX_DAYS_AHEAD):
        errors["departure"] = f"Choose a departure within {MAX_DAYS_AHEAD} days."
    return departure
