from unittest import TestCase

from routing.errors import TripNotPossible
from routing.services.directions import (
    OsrmRouter, Route, name_routes, remove_spur, shared_share,
)
from routing.services.geometry import METERS_PER_MILE, Path, haversine_miles, simplify
from routing.tests.fakes import DictCache, straight_route


class PathTests(TestCase):
    def test_eta_follows_each_steps_own_speed(self):
        path = Path.build([(40, -100), (40, -99), (40, -98)], [(50, 3600), (50, 7200)])
        self.assertAlmostEqual(path.seconds_at(25), 1800)
        self.assertAlmostEqual(path.seconds_at(75), 7200)
        self.assertAlmostEqual(path.point_at(50)[1], -99, places=6)

    def test_simplify_keeps_ends_and_corners(self):
        line = [(0, x / 100) for x in range(101)] + [(y / 100, 1) for y in range(1, 101)]
        self.assertEqual(simplify(line), [(0, 0), (0, 1), (1, 1)])

    def test_spur_to_a_via_point_is_removed(self):
        # East along a highway, 0.2 degrees north to the via point, back, then east again.
        points = [(40, -100), (40, -99), (40.2, -99), (40, -99), (40, -98)]
        legs = [haversine_miles(a, b) for a, b in zip(points, points[1:])]
        path = Path.build(points, [(m, m * 60) for m in legs])
        trimmed = remove_spur(path, legs[0] + legs[1])
        self.assertAlmostEqual(trimmed.total_miles, legs[0] + legs[3], delta=0.5)
        self.assertAlmostEqual(trimmed.total_seconds, trimmed.total_miles * 60, delta=1)
        self.assertLess(max(lat for lat, _ in trimmed.points), 40.01)

    def test_spur_that_returns_by_another_street_is_removed(self):
        points = [(40, -100), (40, -99), (40.1, -99), (40.1, -98.95), (40, -99), (40, -98)]
        legs = [haversine_miles(a, b) for a, b in zip(points, points[1:])]
        trimmed = remove_spur(Path.build(points, [(m, m * 60) for m in legs]), sum(legs[:2]))
        self.assertAlmostEqual(trimmed.total_miles, legs[0] + legs[4], delta=0.5)

    def test_long_spur_is_removed(self):
        points = [(40, -100), (40, -99), (41, -99), (40, -99), (40, -98)]  # 69 miles each way
        legs = [haversine_miles(a, b) for a, b in zip(points, points[1:])]
        trimmed = remove_spur(Path.build(points, [(m, m * 60) for m in legs]), sum(legs[:2]))
        self.assertAlmostEqual(trimmed.total_miles, legs[0] + legs[3], delta=0.5)

    def test_road_through_a_via_point_is_kept(self):
        path = straight_route("a", [(40, -100), (40, -99), (40, -98)]).path
        self.assertAlmostEqual(remove_spur(path, 50).total_miles, path.total_miles)

    def test_routes_get_different_names(self):
        roads = [("I 80", "I 76"), ("I 80", "I 76", "US 20"), ("I 80", "I 76")]
        routes = name_routes([Route(f"Via {r[0]} and {r[1]}", None, r) for r in roads])
        self.assertEqual(
            [r.name for r in routes],
            ["Via I 80 and I 76", "Via I 80 and US 20", "Via I 80 and I 76 (option 3)"],
        )

    def test_shared_share(self):
        a = straight_route("a", [(40, -100), (40, -98)]).path
        b = straight_route("b", [(41, -100), (41, -98)]).path
        self.assertEqual(shared_share(a, a), 1)
        self.assertEqual(shared_share(a, b), 0)


def osrm_route(points):
    legs = [haversine_miles(a, b) * METERS_PER_MILE for a, b in zip(points, points[1:])]
    return {
        "geometry": {"coordinates": [[lon, lat] for lat, lon in points]},
        "legs": [
            {"steps": [{"distance": d, "duration": d / 25, "ref": "I 80", "name": ""}]}
            for d in legs
        ],
    }


class OsrmRouterTests(TestCase):
    def router(self, fetch):
        return OsrmRouter("http://osrm", "test", DictCache(), fetch=fetch)

    def test_fills_up_to_three_distinct_routes(self):
        def fetch(url, **_):
            pairs = url.rsplit("/", 1)[1].split(";")
            points = [tuple(map(float, reversed(p.split(",")))) for p in pairs]
            return 200, {"code": "Ok", "routes": [osrm_route(points)]}

        routes = self.router(fetch).routes((40, -100), (40, -90))
        self.assertEqual(len(routes), 3)
        times = [r.path.total_seconds for r in routes]
        self.assertEqual(times, sorted(times))
        self.assertEqual(routes[0].name, "Via I 80")

    def test_no_road_between_places(self):
        with self.assertRaises(TripNotPossible):
            self.router(lambda url, **_: (400, {"code": "NoRoute"})).routes((21, -157), (40, -90))
