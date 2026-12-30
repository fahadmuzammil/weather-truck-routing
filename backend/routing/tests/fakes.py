"""In-memory stand-ins, so tests never touch the network."""

from datetime import timedelta

from routing.services.directions import Route
from routing.services.forecast import GRID_DEGREES, Forecast, Forecasts, snap
from routing.services.geocoding import Place
from routing.services.geometry import Path, haversine_miles


class DictCache(dict):
    def set(self, key, value, _timeout=None):
        self[key] = value


class FakeGeocoder:
    places = {"Denver": (39.74, -104.99), "Chicago": (41.88, -87.63)}

    def find(self, query):
        return Place(query, self.places[query])


def straight_route(name, points, mph=50):
    legs = [haversine_miles(a, b) for a, b in zip(points, points[1:])]
    return Route(name, Path.build(points, [(leg, leg / mph * 3600) for leg in legs]))


class FakeRouter:
    def __init__(self, routes):
        self._routes = routes

    def routes(self, origin, destination):
        return self._routes


class FakeWeather:
    """`rule(cell, hour)` returns (wind, rain, snow) for each hour of the window."""

    def __init__(self, rule):
        self.rule = rule

    def forecasts(self, points, start, end):
        hours = int((end - start) / timedelta(hours=1)) + 1
        result = {}
        for cell in {snap(p) for p in points}:
            wind, rain, snow = zip(*(self.rule(cell, h) for h in range(hours)))
            result[cell] = Forecast(start, wind, tuple(w * 1.4 for w in wind), rain, snow)
        return Forecasts(GRID_DEGREES[0], result)
