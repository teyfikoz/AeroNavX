"""Tests for Pydantic schemas (v3.5.0) and MCP server tool functions."""
from __future__ import annotations

import pytest

from aeronavx.schemas import (
    AirportSchema,
    DelayRiskSchema,
    DistanceSchema,
    EmissionsSchema,
    HealthSchema,
    NearestAirportSchema,
    WeatherSchema,
)


class TestPydanticSchemas:
    def test_airport_schema_from_airport(self):
        from aeronavx import get_airport
        ap = get_airport("JFK")
        schema = AirportSchema.from_airport(ap)
        assert schema.iata_code == "JFK"
        assert schema.name
        assert -90 <= schema.latitude_deg <= 90

    def test_delay_risk_schema_from_result(self):
        from aeronavx.core.delay_predictor import predict_delay
        result = predict_delay("JFK", "LHR")
        schema = DelayRiskSchema.from_result(result)
        assert schema.origin == "JFK"
        assert schema.destination == "LHR"
        assert 0.0 <= schema.risk_score <= 1.0
        assert schema.risk_level in ("low", "moderate", "high", "severe")
        assert schema.expected_delay_minutes >= 0.0
        assert isinstance(schema.weather_origin, WeatherSchema)
        assert schema.summary  # non-empty string

    def test_delay_risk_schema_serializes_to_json(self):
        from aeronavx.core.delay_predictor import predict_delay
        result = predict_delay("CDG", "AMS")
        schema = DelayRiskSchema.from_result(result)
        d = schema.model_dump()
        assert isinstance(d, dict)
        assert "risk_score" in d
        assert "weather_origin" in d
        assert isinstance(d["weather_origin"], dict)

    def test_health_schema(self):
        h = HealthSchema(status="ok", service="AeroNavX API", version="3.5.0")
        assert h.version == "3.5.0"
        assert h.model_dump()["status"] == "ok"

    def test_emissions_schema_fields(self):
        e = EmissionsSchema(
            origin="JFK", destination="LHR",
            distance_km=5539.0, co2_kg_per_passenger=312.5,
            aircraft_type="narrow_body", load_factor=0.85,
        )
        assert e.co2_kg_per_passenger == 312.5
        assert e.model_dump()["aircraft_type"] == "narrow_body"


class TestMCPServerTools:
    """Test the MCP tool functions directly (no stdio transport needed)."""

    def test_get_airport_found(self):
        from aeronavx.mcp_server import get_airport
        result = get_airport("JFK")
        assert result["iata_code"] == "JFK"
        assert "latitude_deg" in result

    def test_get_airport_not_found(self):
        from aeronavx.mcp_server import get_airport
        result = get_airport("ZZZNOTEXIST", code_type="iata")
        assert "error" in result or result.get("iata_code") is None

    def test_calculate_distance(self):
        from aeronavx.mcp_server import calculate_distance
        result = calculate_distance("JFK", "LHR")
        assert result["distance_km"] > 5000
        assert result["distance_mi"] > 3000
        assert "origin" in result
        assert result["origin"]["iata_code"] == "JFK"

    def test_predict_delay(self):
        from aeronavx.mcp_server import predict_delay
        result = predict_delay("JFK", "LHR")
        assert result["origin"] == "JFK"
        assert 0.0 <= result["risk_score"] <= 1.0
        assert result["risk_level"] in ("low", "moderate", "high", "severe")

    def test_predict_delay_with_hour(self):
        from aeronavx.mcp_server import predict_delay
        result_am = predict_delay("JFK", "LAX", departure_hour_utc=3)
        result_pm = predict_delay("JFK", "LAX", departure_hour_utc=17)
        assert result_pm["risk_score"] > result_am["risk_score"]

    def test_estimate_emissions(self):
        from aeronavx.mcp_server import estimate_emissions
        result = estimate_emissions("JFK", "LHR")
        assert result["co2_kg_per_passenger"] > 100
        assert result["distance_km"] > 5000

    def test_find_nearest(self):
        from aeronavx.mcp_server import find_nearest
        results = find_nearest(latitude=51.5, longitude=-0.1, n=3)
        assert len(results) == 3
        assert all("airport" in r for r in results)
        assert all("distance_km" in r for r in results)
        # All distances should be non-negative
        assert all(r["distance_km"] >= 0 for r in results)

    def test_search_airports(self):
        from aeronavx.mcp_server import search_airports
        results = search_airports("Istanbul", limit=5)
        assert len(results) >= 1
        names = [r["name"].lower() for r in results]
        assert any("istanbul" in n for n in names)

    def test_mcp_tools_are_registered(self):
        from aeronavx.mcp_server import mcp
        tool_names = [t.name for t in mcp._tool_manager.list_tools()]
        for expected in ["get_airport", "calculate_distance", "predict_delay",
                         "estimate_emissions", "find_nearest", "search_airports"]:
            assert expected in tool_names, f"Tool '{expected}' not registered in MCP server"
