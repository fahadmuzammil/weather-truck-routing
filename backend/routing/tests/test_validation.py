from datetime import datetime, timedelta, timezone
from unittest import TestCase

from routing.errors import InvalidTrip
from routing.validation import parse_trip

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
VALID = {
    "origin": "Denver, CO", "destination": "Chicago, IL",
    "departure": "2027-01-01T08:00:00-07:00", "load_lb": 32000, "interval_miles": 25,
}


class ParseTripTests(TestCase):
    def errors(self, **changes):
        with self.assertRaises(InvalidTrip) as caught:
            parse_trip(VALID | changes, NOW)
        return set(caught.exception.fields)

    def test_valid_trip_is_converted_to_utc(self):
        self.assertEqual(parse_trip(VALID, NOW).departure.hour, 15)

    def test_rejects_bad_values(self):
        self.assertEqual(self.errors(origin="  "), {"origin"})
        self.assertEqual(self.errors(destination="denver, co"), {"destination"})
        self.assertEqual(self.errors(interval_miles=30), {"interval_miles"})
        for load in (0, -5, 80_001, "heavy", None, True, float("nan")):
            self.assertEqual(self.errors(load_lb=load), {"load_lb"})
        for departure in (None, "soon", "2027-01-01T08:00:00", "2026-12-31T00:00:00Z",
                          (NOW + timedelta(days=11)).isoformat()):
            self.assertEqual(self.errors(departure=departure), {"departure"})

    def test_reports_every_problem_at_once(self):
        self.assertEqual(self.errors(origin="", load_lb=0), {"origin", "load_lb"})
