import json
from unittest.mock import patch

from django.test import SimpleTestCase

from routing.errors import TripNotPossible, UpstreamError


class PlanViewTests(SimpleTestCase):
    def post(self, body):
        return self.client.post("/api/plan", body, content_type="application/json")

    def test_health(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})

    def test_rejects_invalid_json_and_fields(self):
        self.assertEqual(self.post("{").status_code, 400)
        response = self.post(json.dumps({}))
        self.assertEqual(response.status_code, 400)
        self.assertIn("origin", response.json()["fields"])

    def test_maps_errors_to_statuses(self):
        for error, status in ((TripNotPossible("No place"), 422), (UpstreamError("Down"), 502)):
            with (
                patch("routing.views.parse_trip"),
                patch("routing.views.plan_trip", side_effect=error),
            ):
                self.assertEqual(self.post("{}").status_code, status)
