"""Hourly forecasts from Open-Meteo, fetched in batches and cached by grid cell."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from ..errors import UpstreamError
from .http import get_json
from .risk import Weather

GRID_DEGREES = 0.1  # about 7 miles, close to the forecast model's own resolution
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


def snap(point):
    """The grid cell a point belongs to. Nearby points share one forecast."""
    return tuple(round(round(value / GRID_DEGREES) * GRID_DEGREES, 4) for value in point)


class OpenMeteoClient:
    def __init__(self, base_url, user_agent, cache, fetch=get_json):
        self.base_url = base_url
        self.user_agent = user_agent
        self.cache = cache
        self.fetch = fetch

    def forecasts(self, points, start, end):
        """A Forecast for each point's grid cell, covering start to end (whole hours)."""
        cells = sorted({snap(point) for point in points})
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
        return found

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
