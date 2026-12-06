"""
AeroNavX MCP Server — exposes aviation tools to LLM agents via the
Model Context Protocol (stdio transport).

Usage:
    python -m aeronavx.mcp_server          # stdio (Claude Desktop, Cursor, etc.)
    aeronavx-mcp                            # CLI entry-point (pyproject.toml)

Claude Desktop config (~/.claude/claude_desktop_config.json):
    {
      "mcpServers": {
        "aeronavx": {
          "command": "aeronavx-mcp"
        }
      }
    }

Tools exposed:
    get_airport          — lookup by IATA / ICAO code
    calculate_distance   — great-circle distance between two airports
    predict_delay        — delay risk score for a route
    estimate_emissions   — CO₂ per passenger for a route
    find_nearest         — nearest N airports to a lat/lon point
    search_airports      — full-text name search
"""
from __future__ import annotations

from typing import Optional

from mcp.server.fastmcp import FastMCP

from .core.airports import get as _get_airport
from .core.delay_predictor import DelayPredictor
from .core.distance import distance as _distance
from .core.emissions_advanced import AircraftType, calculate_flight_emissions
from .core.search import nearest_airports as _nearest, search_airports_by_name as _search
from .schemas import (
    AirportSchema,
    DelayRiskSchema,
    DistanceSchema,
    EmissionsSchema,
    NearestAirportSchema,
)

mcp = FastMCP(
    "AeroNavX",
    instructions=(
        "Aviation intelligence SDK. Use get_airport to look up an airport, "
        "calculate_distance for route geometry, predict_delay for delay risk, "
        "estimate_emissions for CO₂ footprint, find_nearest for proximity search, "
        "and search_airports for name-based lookup."
    ),
)

_predictor = DelayPredictor()


@mcp.tool()
def get_airport(code: str, code_type: str = "auto") -> dict:
    """
    Look up an airport by its IATA or ICAO code.

    Args:
        code: Airport code — 3-letter IATA (e.g. 'JFK') or 4-letter ICAO (e.g. 'KJFK').
        code_type: 'iata', 'icao', or 'auto' (default). Auto detects by length.

    Returns:
        Airport details including name, country, coordinates, and type.
    """
    ap = _get_airport(code, code_type=code_type)
    if ap is None:
        return {"error": f"Airport not found: {code}"}
    return AirportSchema.from_airport(ap).model_dump()


@mcp.tool()
def calculate_distance(
    origin: str,
    destination: str,
    code_type: str = "auto",
) -> dict:
    """
    Calculate the great-circle distance between two airports.

    Args:
        origin: Origin airport code (IATA or ICAO).
        destination: Destination airport code (IATA or ICAO).
        code_type: 'iata', 'icao', or 'auto'.

    Returns:
        Distance in km, miles, and nautical miles, plus both airport details.
    """
    from .core.distance import distance_km as _dkm, distance_mi as _dmi, distance_nmi as _dnmi
    from .core.airports import get as _get

    origin_ap = _get(origin, code_type=code_type)
    dest_ap = _get(destination, code_type=code_type)
    if origin_ap is None:
        return {"error": f"Origin airport not found: {origin}"}
    if dest_ap is None:
        return {"error": f"Destination airport not found: {destination}"}

    km = _distance(
        origin_ap.latitude_deg, origin_ap.longitude_deg,
        dest_ap.latitude_deg, dest_ap.longitude_deg,
        unit="km",
    )
    mi = _distance(
        origin_ap.latitude_deg, origin_ap.longitude_deg,
        dest_ap.latitude_deg, dest_ap.longitude_deg,
        unit="mi",
    )
    nmi = _distance(
        origin_ap.latitude_deg, origin_ap.longitude_deg,
        dest_ap.latitude_deg, dest_ap.longitude_deg,
        unit="nmi",
    )

    return DistanceSchema(
        origin=AirportSchema.from_airport(origin_ap),
        destination=AirportSchema.from_airport(dest_ap),
        distance_km=round(km, 2),
        distance_mi=round(mi, 2),
        distance_nmi=round(nmi, 2),
    ).model_dump()


@mcp.tool()
def predict_delay(
    origin: str,
    destination: str,
    departure_hour_utc: Optional[int] = None,
    origin_metar: Optional[str] = None,
    destination_metar: Optional[str] = None,
) -> dict:
    """
    Predict flight delay risk for a route.

    Args:
        origin: Origin IATA code (e.g. 'JFK').
        destination: Destination IATA code (e.g. 'LHR').
        departure_hour_utc: Planned departure hour in UTC (0-23). Affects peak-hour risk.
        origin_metar: Raw METAR string for origin weather (optional).
        destination_metar: Raw METAR string for destination weather (optional).

    Returns:
        Risk score (0-1), risk level (low/moderate/high/severe), expected delay
        in minutes, primary cause, and weather breakdown.
    """
    from datetime import datetime, timezone

    departure = None
    if departure_hour_utc is not None:
        now = datetime.now(timezone.utc)
        departure = now.replace(hour=max(0, min(23, departure_hour_utc)), minute=0, second=0, microsecond=0)

    result = _predictor.predict(
        origin.upper(),
        destination.upper(),
        departure=departure,
        origin_metar=origin_metar,
        destination_metar=destination_metar,
    )
    return DelayRiskSchema.from_result(result).model_dump()


@mcp.tool()
def estimate_emissions(
    origin: str,
    destination: str,
    aircraft_type: str = "narrow_body",
    load_factor: float = 0.85,
) -> dict:
    """
    Estimate CO₂ emissions per passenger for a flight route.

    Args:
        origin: Origin IATA code.
        destination: Destination IATA code.
        aircraft_type: One of 'narrow_body', 'wide_body', 'regional_jet', 'turboprop'.
        load_factor: Seat load factor 0.1-1.0 (default 0.85).

    Returns:
        CO₂ per passenger in kg, total fuel burn, and distance.
    """
    result = calculate_flight_emissions(
        origin.upper(),
        destination.upper(),
        aircraft_type=AircraftType(aircraft_type),
        load_factor=load_factor,
        code_type="auto",
    )
    return EmissionsSchema(
        origin=origin.upper(),
        destination=destination.upper(),
        distance_km=round(result.distance_km, 1),
        co2_kg_per_passenger=round(result.co2_per_passenger_kg, 2),
        aircraft_type=aircraft_type,
        load_factor=load_factor,
    ).model_dump()


@mcp.tool()
def find_nearest(
    latitude: float,
    longitude: float,
    n: int = 5,
) -> list[dict]:
    """
    Find the nearest airports to a geographic coordinate.

    Args:
        latitude: Latitude in decimal degrees (-90 to 90).
        longitude: Longitude in decimal degrees (-180 to 180).
        n: Number of airports to return (default 5, max 50).

    Returns:
        List of airports sorted by distance, each with distance in km.
    """
    from .core.distance import distance as _d

    airports = _nearest(latitude, longitude, n=min(n, 50))
    results = []
    for ap in airports:
        dist_km = _d(latitude, longitude, ap.latitude_deg, ap.longitude_deg, unit="km")
        results.append(
            NearestAirportSchema(
                airport=AirportSchema.from_airport(ap),
                distance_km=round(dist_km, 2),
            ).model_dump()
        )
    return results


@mcp.tool()
def search_airports(query: str, limit: int = 10) -> list[dict]:
    """
    Search airports by name, city, or country keyword.

    Args:
        query: Free-text search string (e.g. 'Istanbul', 'London Heathrow', 'Turkey').
        limit: Maximum results to return (default 10, max 50).

    Returns:
        List of matching airports with IATA codes and coordinates.
    """
    airports = _search(query, limit=min(limit, 50))
    return [AirportSchema.from_airport(ap).model_dump() for ap in airports]


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
