"""The assessment's weather and load rules."""

from dataclasses import dataclass
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Where Moderate, High, Severe and No Travel begin.
WIND_MPH = (25.0, 35.0, 45.0, 55.0)
RAIN_IN_PER_HR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_PER_HR = (0.5, 1.0, 2.0, 3.0)


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    gust_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class Assessment:
    level: Risk
    wind: Risk
    rain: Risk
    snow: Risk
    raised_by_load: bool

    @property
    def causes(self):
        """The conditions that produced the overall level."""
        if self.level is Risk.LOW:
            return []
        return [n for n in ("wind", "rain", "snow") if getattr(self, n) is self.level]


def wind_level(mph):
    return Risk(sum(mph >= limit for limit in WIND_MPH))


def _precipitation_level(rate, limits):
    # The table puts exactly 1.00 in/hr of rain and 3.0 in/hr of snow in Severe:
    # No Travel is strictly above the last limit.
    if rate > limits[3]:
        return Risk.NO_TRAVEL
    return Risk(sum(rate >= limit for limit in limits[:3]))


def rain_level(rate):
    return _precipitation_level(rate, RAIN_IN_PER_HR)


def snow_level(rate):
    return _precipitation_level(rate, SNOW_IN_PER_HR)


def wind_level_for_load(mph, load_lb):
    level = wind_level(mph)
    if level is Risk.SEVERE and load_lb > 30_000:
        return Risk.NO_TRAVEL
    if level is Risk.HIGH and load_lb > 40_000:
        return Risk.SEVERE
    return level


def assess(weather, load_lb):
    base_wind = wind_level(weather.wind_mph)
    wind = wind_level_for_load(weather.wind_mph, load_lb)
    rain = rain_level(weather.rain_in_hr)
    snow = snow_level(weather.snow_in_hr)
    level = max(wind, rain, snow)
    return Assessment(level, wind, rain, snow, wind > base_wind and level is wind)


def score(value, limits, level):
    """A 0-4 severity for the heatmap: the level plus progress to the next one."""
    if level is Risk.NO_TRAVEL:
        return 4.0
    lower = limits[level - 1] if level else 0.0
    progress = (value - lower) / (limits[level] - lower)
    return level + min(max(progress, 0.0), 0.99)


def scores(weather, load_lb):
    a = assess(weather, load_lb)
    # A level raised by the load can sit above the wind's own band, so clamp it.
    wind = score(weather.wind_mph, WIND_MPH, a.wind)
    rain = score(weather.rain_in_hr, RAIN_IN_PER_HR, a.rain)
    snow = score(weather.snow_in_hr, SNOW_IN_PER_HR, a.snow)
    return {"overall": max(wind, rain, snow), "wind": wind, "rain": rain, "snow": snow}
