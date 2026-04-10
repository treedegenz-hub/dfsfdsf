from config import GEOAPIFY_API_KEY
from .http_client import get_session

GEOAPIFY_STATIC_URL = "https://maps.geoapify.com/v1/staticmap"


async def generate_route_map(
    pickup_coords: tuple[float, float],
    destination_coords: tuple[float, float],
    width: int = 600,
    height: int = 400,
) -> bytes | None:
    """
    Generate static map image with route markers.

    Args:
        pickup_coords: (longitude, latitude) of pickup point
        destination_coords: (longitude, latitude) of destination
        width: Image width in pixels
        height: Image height in pixels

    Returns:
        Image bytes or None if generation failed.
    """
    if not GEOAPIFY_API_KEY:
        return None

    # Calculate center to fit both markers
    center_lon = (pickup_coords[0] + destination_coords[0]) / 2
    center_lat = (pickup_coords[1] + destination_coords[1]) / 2

    # Calculate zoom based on distance between points
    lon_diff = abs(pickup_coords[0] - destination_coords[0])
    lat_diff = abs(pickup_coords[1] - destination_coords[1])
    max_diff = max(lon_diff, lat_diff)

    # Rough zoom calculation
    if max_diff > 10:
        zoom = 4
    elif max_diff > 5:
        zoom = 5
    elif max_diff > 2:
        zoom = 6
    elif max_diff > 1:
        zoom = 7
    elif max_diff > 0.5:
        zoom = 8
    elif max_diff > 0.2:
        zoom = 9
    elif max_diff > 0.1:
        zoom = 10
    else:
        zoom = 11

    # Build URL manually to handle multiple markers correctly
    pickup_marker = f"lonlat:{pickup_coords[0]},{pickup_coords[1]};color:green;size:medium;text:A"
    dest_marker = f"lonlat:{destination_coords[0]},{destination_coords[1]};color:red;size:medium;text:B"

    url = (
        f"{GEOAPIFY_STATIC_URL}"
        f"?apiKey={GEOAPIFY_API_KEY}"
        f"&style=osm-bright"
        f"&width={width}"
        f"&height={height}"
        f"&center=lonlat:{center_lon},{center_lat}"
        f"&zoom={zoom}"
        f"&marker={pickup_marker}|{dest_marker}"
    )

    try:
        session = await get_session()
        async with session.get(url) as response:
            if response.status != 200:
                return None
            return await response.read()
    except Exception:
        return None
