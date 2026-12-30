from unittest import TestCase

from routing.services.risk import (
    Risk, Weather, assess, rain_level, scores, snow_level, wind_level, wind_level_for_load,
)

L, M, H, S, N = Risk


class ThresholdTests(TestCase):
    def check(self, function, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertIs(function(value), expected)

    def test_wind(self):
        self.check(wind_level, [
            (0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H), (45, S), (54.9, S), (55, N),
        ])

    def test_rain(self):
        self.check(rain_level, [
            (0, L), (0.09, L), (0.10, M), (0.25, H), (0.50, S), (1.00, S), (1.01, N),
        ])

    def test_snow(self):
        self.check(snow_level, [(0.4, L), (0.5, M), (1.0, H), (2.0, S), (3.0, S), (3.1, N)])


class LoadRuleTests(TestCase):
    def test_load_raises_wind_risk(self):
        cases = [
            (55, 1_000, N),
            (45, 30_000, S), (45, 30_001, N),
            (35, 40_000, H), (35, 40_001, S),
            (34, 80_000, M),
        ]
        for mph, load, expected in cases:
            with self.subTest(mph=mph, load=load):
                self.assertIs(wind_level_for_load(mph, load), expected)


class AssessTests(TestCase):
    def test_worst_condition_wins_and_is_named(self):
        result = assess(Weather(30, 40, 0.6, 0), 10_000)
        self.assertIs(result.level, S)
        self.assertEqual(result.causes, ["rain"])
        self.assertFalse(result.raised_by_load)

    def test_reports_when_load_raised_the_level(self):
        self.assertTrue(assess(Weather(40, 50, 0, 0), 45_000).raised_by_load)

    def test_heatmap_score_stays_inside_its_level(self):
        for mph in range(0, 80):
            for load in (10_000, 35_000, 45_000):
                weather = Weather(mph, mph, 0, 0)
                level = assess(weather, load).level
                self.assertEqual(int(scores(weather, load)["overall"]), int(level))
