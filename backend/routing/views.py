import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .errors import InvalidTrip, TripNotPossible, UpstreamError
from .services.directions import OsrmRouter
from .services.forecast import OpenMeteoClient
from .services.geocoding import NominatimGeocoder
from .services.planner import plan_trip
from .validation import parse_trip

logger = logging.getLogger(__name__)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_POST
def plan(request):
    """Plan a trip. The API has no sessions or cookies, so it needs no CSRF token."""
    try:
        payload = json.loads(request.body)
    except ValueError:
        return _error("Send valid JSON.", 400)
    agent = settings.HTTP_USER_AGENT
    try:
        result = plan_trip(
            parse_trip(payload),
            NominatimGeocoder(settings.NOMINATIM_URL, agent, cache),
            OsrmRouter(settings.OSRM_URL, agent, cache, settings.TRUCK_TIME_FACTOR),
            OpenMeteoClient(settings.OPEN_METEO_URL, agent, cache),
        )
    except InvalidTrip as error:
        return _error("Check the highlighted fields.", 400, fields=error.fields)
    except TripNotPossible as error:
        return _error(str(error), 422)
    except UpstreamError as error:
        logger.warning("Upstream failure: %s", error, exc_info=True)
        return _error(str(error), 502)
    return JsonResponse(result)


def _error(message, status, **extra):
    return JsonResponse({"error": message, **extra}, status=status)
