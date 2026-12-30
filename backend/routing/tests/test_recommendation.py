from unittest import TestCase

from routing.services.recommendation import recommend, summarize
from routing.services.risk import Risk


def route(name, hours=10, **miles):
    levels = {level.name: 0.0 for level in Risk} | miles
    worst = max((Risk[k] for k, v in levels.items() if v), default=Risk.LOW)
    average = sum(Risk[k] * v for k, v in levels.items()) / 500
    return {"id": name, "summary": {
        "miles_by_level": levels, "average_risk": average,
        "duration_seconds": hours * 3600, "worst_risk": worst.name,
    }}


class RecommendTests(TestCase):
    def best(self, *routes):
        return recommend(list(routes))["route_id"]

    def test_fewest_severe_miles_beats_everything_below_it(self):
        self.assertEqual(
            self.best(route("fast", 8, SEVERE=20.0), route("slow", 14, HIGH=300.0)), "slow"
        )

    def test_high_miles_break_a_severe_tie(self):
        self.assertEqual(
            self.best(route("a", 8, SEVERE=5.0, HIGH=50.0), route("b", 9, SEVERE=5.0, HIGH=10.0)),
            "b",
        )

    def test_average_risk_then_time(self):
        self.assertEqual(self.best(route("a", 8, MODERATE=100.0), route("b", 9)), "b")
        self.assertEqual(self.best(route("a", 9), route("b", 8)), "b")

    def test_no_travel_miles_rank_last(self):
        self.assertEqual(
            self.best(route("a", 8, NO_TRAVEL=1.0), route("b", 12, SEVERE=200.0)), "b"
        )

    def test_warns_when_every_route_has_no_travel_weather(self):
        result = recommend([route("a", NO_TRAVEL=30.0), route("b", NO_TRAVEL=10.0)])
        self.assertEqual(result["route_id"], "b")
        self.assertFalse(result["travel_advised"])
        self.assertIn("Do not travel", result["reason"])


class SummarizeTests(TestCase):
    def test_weights_risk_by_miles(self):
        def checkpoint(risk, miles):
            return {"risk": risk, "covers_miles": miles, "wind_mph": 1, "rain_in_hr": 0,
                    "snow_in_hr": 0}

        summary = summarize([checkpoint("LOW", 75), checkpoint("SEVERE", 25)], 7200, 100)
        self.assertEqual(summary["average_risk"], 0.75)
        self.assertEqual(summary["worst_risk"], "SEVERE")
        self.assertEqual(summary["miles_by_level"]["SEVERE"], 25)
