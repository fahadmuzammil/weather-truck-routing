from dataclasses import dataclass

from ..errors import TripNotPossible, UpstreamError
from .http import get_json

CACHE_SECONDS = 7 * 24 * 3600


@dataclass(frozen=True)
class Place:
    name: str
    point: tuple


class NominatimGeocoder:
    """Finds places in the US, Canada and Mexico with OpenStreetMap's Nominatim."""

    def __init__(self, base_url, user_agent, cache, fetch=get_json):
        self.base_url = base_url
        self.user_agent = user_agent
        self.cache = cache
        self.fetch = fetch

    def find(self, query):
        key = "geocode:" + query.lower().encode().hex()
        cached = self.cache.get(key)
        if cached:
            return cached
        status, body = self.fetch(
            f"{self.base_url}/search",
            service="address search",
            params={"q": query, "format": "jsonv2", "limit": 1, "countrycodes": "us,ca,mx"},
            user_agent=self.user_agent,
        )
        if status != 200 or not isinstance(body, list):
            raise UpstreamError("The address search service failed. Try again.")
        if not body:
            raise TripNotPossible(f"No place found for “{query}”. Try adding the city and state.")
        match = body[0]
        place = Place(match["display_name"], (float(match["lat"]), float(match["lon"])))
        self.cache.set(key, place, CACHE_SECONDS)
        return place
