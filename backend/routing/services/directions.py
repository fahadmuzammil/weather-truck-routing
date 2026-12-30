"""Builds three distinct routes from OSRM.

OSRM returns up to three routes but often fewer, especially on long trips. When it
does, we ask for routes through points to either side of the direct one and keep
those that are genuinely different and not unreasonably slow.
"""

from dataclasses import dataclass, replace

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
    roads: tuple = ()  # highways, longest first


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

        found = name_routes(sorted(found[:ROUTE_COUNT], key=lambda r: r.path.total_seconds))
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
        roads = longest_roads(route)
        return Route(route_name(roads), path, roads)


def remove_spur(path, via_mile, reach=30.0, step=0.1, same_place_miles=0.08):
    """Cut the out-and-back drive to a via point.

    A via point beside a highway makes the router leave the highway, touch the point
    and come back, not always by the same streets. Find the widest stretch around the
    point that starts and ends in the same place, and remove it.
    """
    count_in = int(min(reach, via_mile) / step)
    count_out = int(min(reach, path.total_miles - via_mile) / step)
    # Bucket the way in by location, so each point on the way out checks few others.
    cell = 0.002
    way_in = {}
    for i in range(1, count_in + 1):
        point = path.point_at(via_mile - i * step)
        way_in.setdefault((int(point[0] // cell), int(point[1] // cell)), []).append((i, point))

    best = (0, 0)
    for j in range(1, count_out + 1):
        point = path.point_at(via_mile + j * step)
        row, column = int(point[0] // cell), int(point[1] // cell)
        for r in (row - 1, row, row + 1):
            for c in (column - 1, column, column + 1):
                for i, candidate in way_in.get((r, c), ()):
                    if i + j > sum(best) and haversine_miles(point, candidate) <= same_place_miles:
                        best = (i, j)
    before, after = best
    if before + after <= 2:
        return path  # just the road running through the via point
    return path.without(via_mile - before * step, via_mile + after * step)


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


def longest_roads(route):
    miles = {}
    for leg in route["legs"]:
        for step in leg["steps"]:
            road = (step.get("ref") or step.get("name") or "").split(";")[0].strip()
            if road:
                miles[road] = miles.get(road, 0) + step["distance"]
    return tuple(sorted(miles, key=miles.get, reverse=True))


def route_name(roads):
    return "Via " + " and ".join(roads[:2]) if roads else "Local roads"


def name_routes(routes):
    """Give each route a different name, using a road the others don't take."""
    named = []
    for route in routes:
        if any(route.name == other.name for other in named):
            elsewhere = {road for other in routes if other is not route for road in other.roads}
            own = next((road for road in route.roads if road not in elsewhere), None)
            name = (
                route_name((route.roads[0], own))
                if own and route.roads[0] != own
                else f"{route.name} (option {len(named) + 1})"
            )
            route = replace(route, name=name)
        named.append(route)
    return named
