"""Errors the API turns into clear messages for the user."""


class InvalidTrip(Exception):
    """The request is malformed. `fields` maps a field name to a message."""

    def __init__(self, fields):
        super().__init__("; ".join(fields.values()))
        self.fields = fields


class TripNotPossible(Exception):
    """The request is valid but has no answer, such as an unknown address."""


class UpstreamError(Exception):
    """A routing, geocoding or weather service failed."""
