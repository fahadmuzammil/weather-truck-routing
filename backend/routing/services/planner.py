"""Turns a trip request into routes, checkpoints, a recommendation and a heatmap."""

from datetime import timedelta
from math import ceil

from .forecast import snap
from .geometry import offset_point, simplify
from .recommendation import recommend, summarize
from .risk import assess, scores

HEATMAP_HOURS = 48
HEATMAP_ROWS = 24  # points along each route
HEATMAP_MIN_SPACING_MILES = 12
HEATMAP_MAX_WIDTH_MILES = 20  # how far the corridor reaches to each side
MIN_LAST_GAP_MILES = 1


def plan_trip(trip, geocoder, router, weather):
    origin = geocoder.find(trip.origin)
    destination = geocoder.find(trip.destination)
    routes = router.routes(origin.point, destination.point)

    markers = [checkpoint_miles(r.path.total_miles, trip.interval_miles) for r in routes]
    longest = max(r.path.total_miles for r in routes)
    spacing = max(HEATMAP_MIN_SPACING_MILES, longest / HEATMAP_ROWS)
    width = min(HEATMAP_MAX_WIDTH_MILES, spacing)
    corridor = corridor_points([r.path for r in routes], spacing, width)

    # One forecast window covers both the longest drive and the 48-hour slider.
    start = trip.departure.replace(minute=0, second=0, microsecond=0)
    slowest = timedelta(seconds=max(r.path.total_seconds for r in routes))
    last_moment = trip.departure + max(slowest, timedelta(hours=HEATMAP_HOURS))
    end = start + timedelta(hours=ceil((last_moment - start) / timedelta(hours=1)))

    checkpoint_points = [r.path.point_at(m) for r, ms in zip(routes, markers) for m in ms]
    forecasts = weather.forecasts(checkpoint_points + corridor, start, end)

    results = []
    for number, (route, miles) in enumerate(zip(routes, markers), start=1):
        checkpoints = build_checkpoints(route.path, miles, trip, forecasts)
        results.append(
            {
                "id": f"route-{number}",
                "name": route.name,
                "geometry": [[round(a, 5), round(b, 5)] for a, b in simplify(route.path.points)],
                "arrival": _iso(trip.departure + timedelta(seconds=route.path.total_seconds)),
                "checkpoints": checkpoints,
                "summary": summarize(
                    checkpoints, route.path.total_seconds, route.path.total_miles
                ),
            }
        )

    return {
        "trip": {
            "origin": {"name": origin.name, "point": origin.point},
            "destination": {"name": destination.name, "point": destination.point},
            "departure": _iso(trip.departure),
            "load_lb": trip.load_lb,
            "interval_miles": trip.interval_miles,
        },
        "recommendation": recommend(results),
        "routes": results,
        "heatmap": build_heatmap(corridor, forecasts, trip, spacing, width),
    }


def checkpoint_miles(total, interval):
    """Mile markers every `interval` miles, always including both ends."""
    miles = [0.0]
    while miles[-1] + interval < total - MIN_LAST_GAP_MILES:
        miles.append(miles[-1] + interval)
    miles.append(total)
    return miles


def build_checkpoints(path, miles, trip, forecasts):
    checkpoints = []
    for i, mile in enumerate(miles):
        point = path.point_at(mile)
        eta = trip.departure + timedelta(seconds=path.seconds_at(mile))
        weather = forecasts[snap(point)].at(eta)
        result = assess(weather, trip.load_lb)
        # A checkpoint stands for half the gap on each side of it.
        starts = (miles[i - 1] + mile) / 2 if i else 0.0
        ends = (mile + miles[i + 1]) / 2 if i + 1 < len(miles) else path.total_miles
        checkpoints.append(
            {
                "mile": round(mile, 1),
                "point": [round(point[0], 5), round(point[1], 5)],
                "eta": _iso(eta),
                "covers_miles": ends - starts,
                "from_mile": round(starts, 2),
                "to_mile": round(ends, 2),
                "risk": result.level.name,
                "causes": result.causes,
                "raised_by_load": result.raised_by_load,
                "wind_mph": round(weather.wind_mph, 1),
                "gust_mph": round(weather.gust_mph, 1),
                "rain_in_hr": round(weather.rain_in_hr, 3),
                "snow_in_hr": round(weather.snow_in_hr, 3),
            }
        )
    return checkpoints


def corridor_points(paths, spacing, width):
    """Points on and beside every route, one per forecast grid cell."""
    cells = {}
    for path in paths:
        rows = max(1, round(path.total_miles / spacing))
        for row in range(rows + 1):
            mile = path.total_miles * row / rows
            center, bearing = path.point_at(mile), path.bearing_at(mile)
            for sideways in (0, -width, width):
                point = offset_point(center, bearing + 90, sideways) if sideways else center
                cells.setdefault(snap(point), point)
    return list(cells.values())


def build_heatmap(corridor, forecasts, trip, spacing, width):
    points = []
    for point in corridor:
        hourly = [
            scores(forecasts[snap(point)].at(trip.departure + timedelta(hours=h)), trip.load_lb)
            for h in range(HEATMAP_HOURS + 1)
        ]
        points.append(
            {
                "point": [round(point[0], 4), round(point[1], 4)],
                "scores": {
                    name: [round(hour[name], 2) for hour in hourly]
                    for name in ("overall", "wind", "rain", "snow")
                },
            }
        )
    return {
        "start": _iso(trip.departure),
        "hours": HEATMAP_HOURS,
        "radius_miles": round(max(spacing, width) * 1.5, 1),
        "points": points,
    }


def _iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
