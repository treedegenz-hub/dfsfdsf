from config import GEOAPIFY_API_KEY
from .http_client import get_session

GEOAPIFY_ROUTING_URL = "https://api.geoapify.com/v1/routing"


async def calculate_route(
    origin: tuple[float, float], destination: tuple[float, float]
) -> float | None:
    """
    Calculate driving route distance between two points using Geoapify Routing.

    Args:
        origin: (longitude, latitude) of starting point
        destination: (longitude, latitude) of ending point

    Returns:
        Distance in kilometers or None if calculation failed.
    """
    # Geoapify uses lat,lon order in waypoints
    params = {
        "waypoints": f"{origin[1]},{origin[0]}|{destination[1]},{destination[0]}",
        "mode": "drive",
        "apiKey": GEOAPIFY_API_KEY,
    }

    try:
        session = await get_session()
        async with session.get(GEOAPIFY_ROUTING_URL, params=params) as response:
            if response.status != 200:
                return None

            data = await response.json()

            if not data.get("features"):
                return None

            # Distance is returned in meters, convert to km
            distance_meters = data["features"][0]["properties"]["distance"]
            distance_km = distance_meters / 1000

            return round(distance_km, 1)
    except Exception:
        return None
