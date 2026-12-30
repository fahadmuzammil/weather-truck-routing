"""Distances and positions along a route. Points are (latitude, longitude)."""

from bisect import bisect_right
from math import asin, atan2, cos, degrees, hypot, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.8
METERS_PER_MILE = 1609.344


def haversine_miles(a, b):
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(min(1.0, sqrt(h)))


def bearing_degrees(a, b):
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    y = sin(lon2 - lon1) * cos(lat2)
    x = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(lon2 - lon1)
    return degrees(atan2(y, x)) % 360


def offset_point(point, bearing, miles):
    """The point reached by travelling `miles` from `point` on a bearing."""
    lat, lon = map(radians, point)
    angle, distance = radians(bearing), miles / EARTH_RADIUS_MILES
    new_lat = asin(sin(lat) * cos(distance) + cos(lat) * sin(distance) * cos(angle))
    new_lon = lon + atan2(
        sin(angle) * sin(distance) * cos(lat), cos(distance) - sin(lat) * sin(new_lat)
    )
    return degrees(new_lat), (degrees(new_lon) + 180) % 360 - 180


def interpolate(xs, ys, x):
    """Linear interpolation with xs ascending; clamps outside the range."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    span = xs[i] - xs[i - 1]
    share = (x - xs[i - 1]) / span if span else 0.0
    return ys[i - 1] + (ys[i] - ys[i - 1]) * share


class Path:
    """A route's shape and timing, addressed by miles from the origin."""

    def __init__(self, points, miles, time_miles, time_seconds):
        self.points = points
        self.miles = miles  # cumulative miles at each point
        self.time_miles = time_miles  # mile markers where the elapsed time is known
        self.time_seconds = time_seconds

    @classmethod
    def build(cls, points, steps):
        """`steps` is a list of (miles, seconds) driving steps from the router."""
        points = [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]
        time_miles, time_seconds = [0.0], [0.0]
        for miles, seconds in steps:
            time_miles.append(time_miles[-1] + miles)
            time_seconds.append(time_seconds[-1] + seconds)
        miles = [0.0]
        for a, b in zip(points, points[1:]):
            miles.append(miles[-1] + haversine_miles(a, b))
        # Match the drawn line to the router's own distance.
        if miles[-1]:
            scale = time_miles[-1] / miles[-1]
            miles = [m * scale for m in miles]
        return cls(points, miles, time_miles, time_seconds)

    @property
    def total_miles(self):
        return self.miles[-1]

    @property
    def total_seconds(self):
        return self.time_seconds[-1]

    def point_at(self, mile):
        i = min(max(bisect_right(self.miles, mile), 1), len(self.miles) - 1)
        span = self.miles[i] - self.miles[i - 1]
        share = min(max((mile - self.miles[i - 1]) / span, 0.0), 1.0) if span else 0.0
        (lat1, lon1), (lat2, lon2) = self.points[i - 1], self.points[i]
        return lat1 + (lat2 - lat1) * share, lon1 + (lon2 - lon1) * share

    def seconds_at(self, mile):
        return interpolate(self.time_miles, self.time_seconds, mile)

    def bearing_at(self, mile, window=2.0):
        return bearing_degrees(
            self.point_at(max(0.0, mile - window)),
            self.point_at(min(self.total_miles, mile + window)),
        )

    def without(self, start, end):
        """The same path with the miles between start and end removed."""
        cut_miles = end - start
        cut_seconds = self.seconds_at(end) - self.seconds_at(start)
        before = [i for i, m in enumerate(self.miles) if m < start]
        after = [i for i, m in enumerate(self.miles) if m > end]
        points = (
            [self.points[i] for i in before] + [self.point_at(start)] + [self.points[i] for i in after]
        )
        miles = (
            [self.miles[i] for i in before] + [start] + [self.miles[i] - cut_miles for i in after]
        )
        times = [(m, s) for m, s in zip(self.time_miles, self.time_seconds) if m < start]
        times.append((start, self.seconds_at(start)))
        times += [
            (m - cut_miles, s - cut_seconds)
            for m, s in zip(self.time_miles, self.time_seconds)
            if m > end
        ]
        return Path(points, miles, [t[0] for t in times], [t[1] for t in times])


def simplify(points, tolerance=0.0008):
    """Douglas-Peucker line simplification. The default is roughly 90 metres."""
    if len(points) < 3:
        return list(points)
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (y1, x1), (y2, x2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length_squared = dx * dx + dy * dy
        worst, worst_index = tolerance, None
        for i in range(first + 1, last):
            y, x = points[i]
            t = ((x - x1) * dx + (y - y1) * dy) / length_squared if length_squared else 0.0
            t = min(1.0, max(0.0, t))
            distance = hypot(x - x1 - t * dx, y - y1 - t * dy)
            if distance > worst:
                worst, worst_index = distance, i
        if worst_index is not None:
            keep.add(worst_index)
            stack += [(first, worst_index), (worst_index, last)]
    return [points[i] for i in sorted(keep)]
