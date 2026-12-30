"""Builds three distinct routes from OSRM.

OSRM returns up to three routes but often fewer, especially on long trips. When it
does, we ask for routes through points to either side of the direct one and keep
those that are genuinely different and not unreasonably slow.
"""

from dataclasses import dataclass

from ..errors import TripNotPossible, UpstreamError
from .geometry import METERS_PER_MILE, Path, haversine_miles, offset_point
from .http import get_json

ROUTE_COUNT = 3
MAX_SHARED = 0.85  # routes sharing more road than this count as the same
MAX_SLOWDOWN = 1.7  # ignore detours slower than this multiple of the fastest route
SAME_ROAD_MILES = 0.5
CACHE_SECONDS = 6 * 3600

# (share of the way along the direct route, sideways offset as a share of trip length)
DETOURS = (
    (0.5, 0.12), (0.5, -0.12), (0.5, 0.22), (0.5, -0.22),
    (0.33, 0.15), (0.67, -0.15), (0.33, -0.15), (0.67, 0.15),
)


@dataclass(frozen=True)
class Route:
    name: str
    path: Path


class OsrmRouter:
    def __init__(self, base_url, user_agent, cache, time_factor=1.0, fetch=get_json):
        self.base_url = base_url
        self.user_agent = user_agent
        self.cache = cache
        self.time_factor = time_factor
        self.fetch = fetch

    def routes(self, origin, destination):
        key = "routes:{:.4f},{:.4f}:{:.4f},{:.4f}:{}".format(
            *origin, *destination, self.time_factor
        )
        cached = self.cache.get(key)
        if cached:
            return cached

        found = []
        for route in self._request([origin, destination], alternatives=True):
            if is_distinct(route, found):
                found.append(route)
        direct = found[0]
        fastest = min(r.path.total_seconds for r in found)

        for share, sideways in DETOURS:
            if len(found) >= ROUTE_COUNT:
                break
            path = direct.path
            mile = path.total_miles * share
            via = offset_point(
                path.point_at(mile), path.bearing_at(mile) + 90, path.total_miles * sideways
            )
            try:
                route = self._request([origin, via, destination])[0]
            except (TripNotPossible, UpstreamError):
                continue  # for example, a point in a lake; try the next one
            if route.path.total_seconds <= fastest * MAX_SLOWDOWN and is_distinct(route, found):
                found.append(route)

        found = sorted(found[:ROUTE_COUNT], key=lambda r: r.path.total_seconds)
        self.cache.set(key, found, CACHE_SECONDS)
        return found

    def _request(self, points, alternatives=False):
        coordinates = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
        params = {"overview": "full", "geometries": "geojson", "steps": "true"}
        if alternatives:
            params["alternatives"] = ROUTE_COUNT
        _, body = self.fetch(
            f"{self.base_url}/route/v1/driving/{coordinates}",
            service="routing",
            params=params,
            user_agent=self.user_agent,
        )
        code = body.get("code") if isinstance(body, dict) else None
        if code in ("NoRoute", "NoSegment"):
            raise TripNotPossible("No road route connects these places.")
        if code != "Ok":
            raise UpstreamError("The routing service failed. Try again.")
        return [self._parse(route) for route in body["routes"]]

    def _parse(self, route):
        points = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
        steps = [
            (step["distance"] / METERS_PER_MILE, step["duration"] * self.time_factor)
            for leg in route["legs"]
            for step in leg["steps"]
        ]
        if len(points) < 2 or not sum(miles for miles, _ in steps):
            raise TripNotPossible("The origin and destination are too close together.")
        path = Path.build(points, steps)
        if len(route["legs"]) > 1:
            via_mile = sum(s["distance"] for s in route["legs"][0]["steps"]) / METERS_PER_MILE
            path = remove_spur(path, via_mile)
        return Route(route_name(route), path)


def remove_spur(path, via_mile, step=0.1, same_place_miles=0.08):
    """Cut the out-and-back drive to a via point.

    A via point beside a highway makes the router leave the highway, touch the point
    and return along the same road. Walk outwards from the point while the way in and
    the way out coincide, then remove that stretch.
    """
    reach = min(via_mile, path.total_miles - via_mile)
    out = 0.0
    while out + step < reach:
        way_in = path.point_at(via_mile - out - step)
        way_out = path.point_at(via_mile + out + step)
        if haversine_miles(way_in, way_out) > same_place_miles:
            break
        out += step
    return path.without(via_mile - out, via_mile + out) if out else path


def is_distinct(route, others):
    return all(shared_share(route.path, other.path) <= MAX_SHARED for other in others)


def shared_share(path, other, samples=60):
    """The share of `path` that runs on the same road as `other`."""
    spacing = 0.3
    # A coarse grid makes "is any point of the other route nearby?" a quick lookup.
    cell = 0.02
    grid = {}
    for i in range(int(other.total_miles / spacing) + 1):
        lat, lon = other.point_at(i * spacing)
        grid.setdefault((int(lat // cell), int(lon // cell)), []).append((lat, lon))
    shared = 0
    for i in range(samples):
        point = path.point_at(path.total_miles * (i + 0.5) / samples)
        row, column = int(point[0] // cell), int(point[1] // cell)
        shared += any(
            haversine_miles(point, candidate) <= SAME_ROAD_MILES
            for r in (row - 1, row, row + 1)
            for c in (column - 1, column, column + 1)
            for candidate in grid.get((r, c), ())
        )
    return shared / samples


def route_name(route):
    """Name a route by the two highways it follows for longest, such as "I-76 / I-80"."""
    miles = {}
    for leg in route["legs"]:
        for step in leg["steps"]:
            ref = (step.get("ref") or step.get("name") or "").split(";")[0].strip()
            if ref:
                miles[ref] = miles.get(ref, 0) + step["distance"]
    longest = sorted(miles, key=miles.get, reverse=True)[:2]
    return "Via " + " and ".join(longest) if longest else "Local roads"
