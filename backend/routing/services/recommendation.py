"""Ranks routes by the assessment's preference order."""

from .risk import Risk


def rank_key(summary):
    """Fewest Severe miles, then High miles, lowest average risk, shortest time.

    No Travel miles come first because those roads must not be driven at all.
    Miles are compared as whole miles, so rounding noise cannot decide a route.
    """
    miles = summary["miles_by_level"]
    return (
        round(miles["NO_TRAVEL"]),
        round(miles["SEVERE"]),
        round(miles["HIGH"]),
        round(summary["average_risk"], 2),
        summary["duration_seconds"],
    )


def recommend(routes):
    """Return the ranked route ids, whether travel is advised, and the reason."""
    ranked = sorted(routes, key=lambda r: rank_key(r["summary"]))
    best = ranked[0]
    travel_advised = best["summary"]["worst_risk"] != Risk.NO_TRAVEL.name
    return {
        "route_id": best["id"],
        "ranking": [r["id"] for r in ranked],
        "travel_advised": travel_advised,
        "reason": _reason(best, ranked[1:], travel_advised),
    }


def _reason(best, others, travel_advised):
    if not travel_advised:
        miles = best["summary"]["miles_by_level"]["NO_TRAVEL"]
        return (
            f"Do not travel at this time. Every route has No Travel weather; "
            f"this one has the least ({miles:.0f} mi). Try a later departure."
        )
    if not others:
        return "This is the only route available."

    best_key, next_key = rank_key(best["summary"]), rank_key(others[0]["summary"])
    labels = ("No Travel", "Severe", "High")
    for i, label in enumerate(labels):
        if best_key[i] != next_key[i]:
            return (
                f"Fewest {label} miles: {best_key[i]} mi, "
                f"against {next_key[i]} mi on the next best route."
            )
    if best_key[3] != next_key[3]:
        return (
            f"Lowest average risk: {best_key[3]:.2f} out of 4, "
            f"against {next_key[3]:.2f} on the next best route."
        )
    minutes = round((next_key[4] - best_key[4]) / 60)
    return f"Weather risk is equal, and this route is {minutes} min faster than the next best."


def summarize(checkpoints, duration_seconds, distance_miles):
    """Totals for one route. Each checkpoint stands for the miles nearest to it."""
    miles = {level.name: 0.0 for level in Risk}
    for checkpoint in checkpoints:
        miles[checkpoint["risk"]] += checkpoint["covers_miles"]
    weighted = sum(Risk[name] * value for name, value in miles.items())
    return {
        "distance_miles": round(distance_miles, 1),
        "duration_seconds": round(duration_seconds),
        "miles_by_level": {name: round(value, 1) for name, value in miles.items()},
        "average_risk": round(weighted / distance_miles, 3) if distance_miles else 0.0,
        "worst_risk": max((Risk[c["risk"]] for c in checkpoints), default=Risk.LOW).name,
        "max_wind_mph": max((c["wind_mph"] for c in checkpoints), default=0),
        "max_rain_in_hr": max((c["rain_in_hr"] for c in checkpoints), default=0),
        "max_snow_in_hr": max((c["snow_in_hr"] for c in checkpoints), default=0),
    }
