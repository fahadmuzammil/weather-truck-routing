import requests

from ..errors import UpstreamError


def get_json(url, *, service, params=None, user_agent, timeout=20):
    """GET JSON, turning any failure into an UpstreamError that names the service."""
    try:
        response = requests.get(
            url, params=params, headers={"User-Agent": user_agent}, timeout=timeout
        )
    except requests.RequestException as error:
        raise UpstreamError(f"The {service} service did not respond. Try again.") from error
    if response.status_code == 429:
        raise UpstreamError(f"The {service} service is busy. Wait a minute and try again.")
    try:
        body = response.json()
    except ValueError as error:
        raise UpstreamError(f"The {service} service sent an unreadable reply.") from error
    return response.status_code, body
