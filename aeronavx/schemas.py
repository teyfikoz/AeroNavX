"""
Pydantic v2 response schemas for AeroNavX.

These are used as FastAPI response_model and as the tool output types
for the MCP server, giving LLMs a reliable JSON structure to parse.
The core SDK still uses frozen dataclasses; schemas are thin wrappers
that can be constructed from them via `.from_result()` class methods.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class AirportSchema(BaseModel):
    iata_code: Optional[str] = None
    gps_code: Optional[str] = None
    name: str
    municipality: Optional[str] = None
    iso_country: Optional[str] = None
    latitude_deg: float
    longitude_deg: float
    elevation_ft: Optional[float] = None
    type: Optional[str] = None
    scheduled_service: Optional[bool] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_airport(cls, ap) -> "AirportSchema":
        return cls(
            iata_code=ap.iata_code,
            gps_code=ap.gps_code,
            name=ap.name,
            municipality=ap.municipality,
            iso_country=ap.iso_country,
            latitude_deg=ap.latitude_deg,
            longitude_deg=ap.longitude_deg,
            elevation_ft=ap.elevation_ft,
            type=ap.type,
            scheduled_service=ap.scheduled_service,
        )


class WeatherSchema(BaseModel):
    has_thunderstorm: bool = False
    has_fog: bool = False
    has_low_visibility: bool = False
    has_freezing: bool = False
    has_strong_wind: bool = False
    wind_kt: float = 0.0
    visibility_m: float = 9999.0


class DelayRiskSchema(BaseModel):
    origin: str
    destination: str
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: str
    expected_delay_minutes: float = Field(ge=0.0)
    primary_cause: Optional[str] = None
    causes: dict[str, float]
    hub_score_origin: float
    hub_score_destination: float
    distance_km: float
    weather_origin: WeatherSchema
    weather_destination: WeatherSchema
    computed_at: str
    summary: str

    @classmethod
    def from_result(cls, r) -> "DelayRiskSchema":
        return cls(
            origin=r.origin_iata,
            destination=r.destination_iata,
            risk_score=r.risk_score,
            risk_level=r.risk_level.value,
            expected_delay_minutes=r.expected_delay_minutes,
            primary_cause=r.primary_cause.value if r.primary_cause else None,
            causes=r.causes,
            hub_score_origin=r.hub_score_origin,
            hub_score_destination=r.hub_score_destination,
            distance_km=r.distance_km,
            weather_origin=WeatherSchema(
                has_thunderstorm=r.weather_origin.has_thunderstorm,
                has_fog=r.weather_origin.has_fog,
                has_low_visibility=r.weather_origin.has_low_visibility,
                has_freezing=r.weather_origin.has_freezing,
                has_strong_wind=r.weather_origin.has_strong_wind,
                wind_kt=r.weather_origin.wind_kt,
                visibility_m=r.weather_origin.visibility_m,
            ),
            weather_destination=WeatherSchema(
                has_thunderstorm=r.weather_destination.has_thunderstorm,
                has_fog=r.weather_destination.has_fog,
                has_low_visibility=r.weather_destination.has_low_visibility,
                has_freezing=r.weather_destination.has_freezing,
                has_strong_wind=r.weather_destination.has_strong_wind,
                wind_kt=r.weather_destination.wind_kt,
                visibility_m=r.weather_destination.visibility_m,
            ),
            computed_at=r.computed_at,
            summary=r.summary(),
        )


class DistanceSchema(BaseModel):
    origin: AirportSchema
    destination: AirportSchema
    distance_km: float
    distance_mi: float
    distance_nmi: float
    bearing_deg: Optional[float] = None


class EmissionsSchema(BaseModel):
    origin: str
    destination: str
    distance_km: float
    co2_kg_per_passenger: float
    aircraft_type: str
    load_factor: float


class NearestAirportSchema(BaseModel):
    airport: AirportSchema
    distance_km: float


class HealthSchema(BaseModel):
    status: str
    service: str
    version: str
