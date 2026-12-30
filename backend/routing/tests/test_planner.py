from datetime import datetime, timedelta, timezone
from unittest import TestCase

from routing.services.planner import checkpoint_miles, plan_trip
from routing.tests.fakes import FakeGeocoder, FakeRouter, FakeWeather, straight_route
from routing.validation import TripRequest

DEPARTURE = datetime(2027, 1, 1, 6, 30, tzinfo=timezone.utc)
NORTH = straight_route("north", [(39.74, -104.99), (43.0, -96.0), (41.88, -87.63)])
SOUTH = straight_route("south", [(39.74, -104.99), (38.5, -96.0), (41.88, -87.63)])


def plan(rule, load=20_000, interval=25):
    trip = TripRequest("Denver", "Chicago", DEPARTURE, load, interval)
    return plan_trip(trip, FakeGeocoder(), FakeRouter([NORTH, SOUTH]), FakeWeather(rule))


class CheckpointMilesTests(TestCase):
    def test_includes_both_ends_without_a_tiny_last_gap(self):
        self.assertEqual(checkpoint_miles(60, 25), [0, 25, 50, 60])
        self.assertEqual(checkpoint_miles(50.5, 25), [0, 25, 50.5])
        self.assertEqual(checkpoint_miles(4, 25), [0, 4])


class PlanTests(TestCase):
    def test_avoids_a_storm_on_one_route(self):
        # Heavy snow north of 42 degrees between 98W and 94W.
        result = plan(lambda cell, h: (10, 0, 2.5 if cell[0] > 42 and -98 < cell[1] < -94 else 0))
        north, south = result["routes"]
        self.assertGreater(north["summary"]["miles_by_level"]["SEVERE"], 50)
        self.assertEqual(result["recommendation"]["route_id"], south["id"])
        self.assertTrue(result["recommendation"]["travel_advised"])

    def test_weather_is_read_at_each_checkpoints_eta(self):
        # Wind equals the hour number, so it must match the hours driven.
        checkpoints = plan(lambda cell, h: (h, 0, 0))["routes"][0]["checkpoints"]
        for checkpoint in checkpoints:
            eta = datetime.fromisoformat(checkpoint["eta"])
            hours = (eta - DEPARTURE.replace(minute=0)) / timedelta(hours=1)
            self.assertAlmostEqual(checkpoint["wind_mph"], hours, delta=0.06)

    def test_levels_account_for_every_mile(self):
        for interval in (10, 25, 50):
            for route in plan(lambda cell, h: (h, 0, 0), interval=interval)["routes"]:
                summary = route["summary"]
                self.assertAlmostEqual(
                    sum(summary["miles_by_level"].values()), summary["distance_miles"], delta=0.5
                )

    def test_load_can_close_a_route(self):
        windy = lambda cell, h: (48, 0, 0)  # noqa: E731
        self.assertTrue(plan(windy, load=20_000)["recommendation"]["travel_advised"])
        self.assertFalse(plan(windy, load=35_000)["recommendation"]["travel_advised"])

    def test_heatmap_covers_zero_to_48_hours(self):
        heatmap = plan(lambda cell, h: (h, 0, 0))["heatmap"]
        self.assertGreater(len(heatmap["points"]), 50)
        for point in heatmap["points"]:
            self.assertEqual(len(point["scores"]["overall"]), 49)
