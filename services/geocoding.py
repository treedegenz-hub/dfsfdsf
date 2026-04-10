from dataclasses import dataclass
from config import GEOAPIFY_API_KEY
from .http_client import get_session

GEOAPIFY_AUTOCOMPLETE_URL = "https://api.geoapify.com/v1/geocode/autocomplete"


@dataclass
class AddressResult:
    """Result from address search."""
    name: str  # Display name for the address
    coords: tuple[float, float]  # (longitude, latitude)


async def search_addresses(query: str, limit: int = 5) -> list[AddressResult]:
    """
    Search for addresses matching the query using Geoapify Autocomplete.
    Returns list of AddressResult with name and coordinates.
    """
    params = {
        "text": query,
        "apiKey": GEOAPIFY_API_KEY,
        "limit": limit,
        "lang": "ru",
    }

    try:
        session = await get_session()
        async with session.get(GEOAPIFY_AUTOCOMPLETE_URL, params=params) as response:
            if response.status != 200:
                return []

            data = await response.json()

            if not data.get("features"):
                return []

            results = []
            for feature in data["features"]:
                coords = feature["geometry"]["coordinates"]
                props = feature.get("properties", {})
                name = props.get("formatted") or props.get("name") or query

                results.append(AddressResult(
                    name=name,
                    coords=(coords[0], coords[1]),
                ))

            return results
    except Exception:
        return []
