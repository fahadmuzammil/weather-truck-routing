from datetime import datetime, timedelta, timezone
from unittest import TestCase

from routing.errors import UpstreamError
from routing.services.forecast import (
    BATCH_SIZE, FIELDS, MAX_CELLS, Forecast, OpenMeteoClient, choose_grid, snap,
)
from routing.tests.fakes import DictCache

START = datetime(2027, 1, 1, tzinfo=timezone.utc)


def entry(hours, **changes):
    return {"hourly": {field: [0.1] * hours for field in FIELDS} | changes}


class ForecastTests(TestCase):
    def test_wind_is_interpolated_and_rain_uses_the_hour_in_progress(self):
        forecast = Forecast(START, (10, 20), (15, 25), (0.0, 0.4), (0, 0))
        weather = forecast.at(START + timedelta(minutes=30))
        self.assertEqual(weather.wind_mph, 15)
        self.assertEqual(weather.rain_in_hr, 0.4)


class GridTests(TestCase):
    def test_long_trips_use_a_coarser_grid(self):
        short = [(40, -100 + i * 0.1) for i in range(50)]
        long = [(row, -120 + i * 0.15) for row in (35, 38, 41) for i in range(300)]
        self.assertEqual(choose_grid(short), 0.1)
        grid = choose_grid(long)
        self.assertGreater(grid, 0.1)
        self.assertLessEqual(len({snap(p, grid) for p in long}), MAX_CELLS)


class OpenMeteoClientTests(TestCase):
    def setUp(self):
        self.calls = 0

    def client(self, make_entry):
        def fetch(url, *, params, **_):
            self.calls += 1
            count = len(params["latitude"].split(","))
            return 200, [make_entry() for _ in range(count)] if count > 1 else make_entry()

        return OpenMeteoClient("http://meteo", "test", DictCache(), fetch=fetch)

    def test_batches_then_reuses_the_cache(self):
        client = self.client(lambda: entry(3))
        points = [(30 + i * 0.1, -100) for i in range(BATCH_SIZE + 1)]
        end = START + timedelta(hours=2)
        self.assertEqual(len(client.forecasts(points, START, end).by_cell), BATCH_SIZE + 1)
        self.assertEqual(self.calls, 2)
        client.forecasts(points, START, end)
        self.assertEqual(self.calls, 2)

    def test_adds_showers_to_rain(self):
        found = self.client(lambda: entry(1)).forecasts([(40, -100)], START, START)
        self.assertAlmostEqual(found.near((40, -100)).rain_in[0], 0.2)

    def test_missing_weather_is_an_error_not_low_risk(self):
        client = self.client(lambda: entry(1, snowfall=[None]))
        with self.assertRaises(UpstreamError):
            client.forecasts([(40, -100)], START, START)
