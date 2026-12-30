"""Hourly forecasts from Open-Meteo, fetched in batches and cached by grid cell."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from ..errors import UpstreamError
from .http import get_json
from .risk import Weather

# Points in the same grid cell share a forecast. 0.1 degrees is about 7 miles, close to the
# forecast model's own resolution. Very long trips use larger cells, because Open-Meteo's
# free service allows 600 locations a minute and one trip must not use them all.
GRID_DEGREES = (0.1, 0.15, 0.2, 0.3, 0.5)
MAX_CELLS = 250
BATCH_SIZE = 80
WORKERS = 4
CACHE_SECONDS = 30 * 60
FIELDS = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")


@dataclass(frozen=True)
class Forecast:
    """Hourly values starting at `start`."""

    start: datetime
    wind_mph: tuple
    gust_mph: tuple
    rain_in: tuple
    snow_in: tuple

    def at(self, moment):
        hours = (moment - self.start).total_seconds() / 3600
        hours = min(max(hours, 0.0), len(self.wind_mph) - 1)
        before, after = int(hours), ceil(hours)
        share = hours - before

        def between(values):
            return values[before] + (values[after] - values[before]) * share

        # Wind is an instant reading, so interpolate it. Rain and snow are totals for
        # the hour that ends at each timestamp, so use the hour containing `moment`.
        return Weather(
            wind_mph=between(self.wind_mph),
            gust_mph=between(self.gust_mph),
            rain_in_hr=self.rain_in[after],
            snow_in_hr=self.snow_in[after],
        )


def snap(point, grid=GRID_DEGREES[0]):
    """The center of the grid cell a point belongs to."""
    return tuple(round(round(value / grid) * grid, 4) for value in point)


@dataclass(frozen=True)
class Forecasts:
    """Forecasts for a set of grid cells, looked up by any point inside them."""

    grid: float
    by_cell: dict

    def near(self, point):
        return self.by_cell[snap(point, self.grid)]


def choose_grid(points):
    """The finest grid that keeps a trip within its share of weather requests."""
    for grid in GRID_DEGREES:
        if len({snap(point, grid) for point in points}) <= MAX_CELLS:
            return grid
    return GRID_DEGREES[-1]


class OpenMeteoClient:
    def __init__(self, base_url, user_agent, cache, fetch=get_json):
        self.base_url = base_url
        self.user_agent = user_agent
        self.cache = cache
        self.fetch = fetch

    def forecasts(self, points, start, end):
        """Forecasts for every point, covering start to end (whole hours)."""
        grid = choose_grid(points)
        cells = sorted({snap(point, grid) for point in points})
        found, missing = {}, []
        for cell in cells:
            cached = self.cache.get(self._key(cell, start, end))
            if cached:
                found[cell] = cached
            else:
                missing.append(cell)
        batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for batch, forecasts in zip(
                batches, pool.map(lambda b: self._fetch_batch(b, start, end), batches)
            ):
                for cell, forecast in zip(batch, forecasts):
                    self.cache.set(self._key(cell, start, end), forecast, CACHE_SECONDS)
                    found[cell] = forecast
        return Forecasts(grid, found)

    @staticmethod
    def _key(cell, start, end):
        return f"forecast:{cell[0]},{cell[1]}:{start:%Y%m%d%H}:{end:%Y%m%d%H}"

    def _fetch_batch(self, cells, start, end):
        status, body = self.fetch(
            f"{self.base_url}/v1/forecast",
            service="weather",
            params={
                "latitude": ",".join(str(lat) for lat, _ in cells),
                "longitude": ",".join(str(lon) for _, lon in cells),
                "hourly": ",".join(FIELDS),
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "UTC",
                "start_hour": f"{start:%Y-%m-%dT%H:%M}",
                "end_hour": f"{end:%Y-%m-%dT%H:%M}",
            },
            user_agent=self.user_agent,
        )
        # One location returns an object, several return a list.
        entries = body if isinstance(body, list) else [body]
        if status != 200 or len(entries) != len(cells):
            raise UpstreamError("The weather service failed. Try again.")
        hours = int((end - start) / timedelta(hours=1)) + 1
        return [self._parse(entry, start, hours) for entry in entries]

    @staticmethod
    def _parse(entry, start, hours):
        columns = [entry.get("hourly", {}).get(field) or [] for field in FIELDS]
        # Never treat missing weather as good weather.
        if any(len(column) != hours or None in column for column in columns):
            raise UpstreamError("The forecast is incomplete for this trip. Try an earlier departure.")
        wind, gust, rain, showers, snow = columns
        return Forecast(
            start,
            tuple(wind),
            tuple(gust),
            tuple(r + s for r, s in zip(rain, showers)),
            tuple(snow),
        )
