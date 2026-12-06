"""
DelayPredictor — Flight delay risk scoring engine.

Combines METAR weather conditions, hub congestion, route geometry,
and time-of-day patterns to produce a probabilistic delay risk score.
No external ML dependency required; drop-in sklearn model support via
the `model` parameter.

References:
  - FAA ASPM delay taxonomy (gate, taxi, airborne)
  - US BTS on-time performance factor analysis
  - Eurocontrol CODA delay cause breakdown
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from ..core.airports import get as get_airport
from ..core.distance import distance_km
from ..core.network_intelligence import NetworkIntelligence, _airport_type_score
from ..exceptions import AeroNavXError


class DelayCause(Enum):
    WEATHER = "weather"
    CONGESTION = "congestion"
    LATE_AIRCRAFT = "late_aircraft"
    CARRIER = "carrier"
    NAS = "nas"


class DelayRisk(Enum):
    LOW = "low"           # < 20% — on-time likely
    MODERATE = "moderate" # 20-45% — some risk
    HIGH = "high"         # 45-70% — likely delayed
    SEVERE = "severe"     # > 70% — expect significant delay


@dataclass(frozen=True)
class WeatherRiskFactors:
    """Extracted from METAR raw string."""
    has_thunderstorm: bool = False
    has_low_visibility: bool = False   # visibility < 1600m (1 mile)
    has_strong_wind: bool = False      # wind > 25kt
    has_freezing: bool = False         # FZRA, SN, FZDZ
    has_fog: bool = False              # FG, BR
    wind_kt: float = 0.0
    visibility_m: float = 9999.0
    raw: str = ""


@dataclass(frozen=True)
class DelayRiskResult:
    origin_iata: str
    destination_iata: str
    risk_score: float                        # 0.0 – 1.0
    risk_level: DelayRisk
    expected_delay_minutes: float
    primary_cause: Optional[DelayCause]
    causes: dict[str, float]                 # cause → contribution weight
    weather_origin: WeatherRiskFactors
    weather_destination: WeatherRiskFactors
    hub_score_origin: float
    hub_score_destination: float
    distance_km: float
    computed_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def is_high_risk(self) -> bool:
        return self.risk_level in (DelayRisk.HIGH, DelayRisk.SEVERE)

    def summary(self) -> str:
        cause_str = self.primary_cause.value if self.primary_cause else "unknown"
        return (
            f"{self.origin_iata}→{self.destination_iata} | "
            f"Risk: {self.risk_level.value.upper()} ({self.risk_score:.0%}) | "
            f"Expected delay: ~{self.expected_delay_minutes:.0f} min | "
            f"Primary cause: {cause_str}"
        )


def _parse_metar_weather(metar: Optional[str]) -> WeatherRiskFactors:
    """Parse key delay-relevant fields from a raw METAR string."""
    if not metar:
        return WeatherRiskFactors()

    raw = metar.upper().strip()

    # TS (thunderstorm) and VCTS (vicinity thunderstorm) both increase risk
    has_ts = bool(re.search(r"\b(TS[A-Z]{0,2}|VCTS)\b", raw))
    has_fog = bool(re.search(r"\b(FG|BR)\b", raw))
    has_freezing = bool(re.search(r"\b(FZRA|FZDZ|FZSN|SN|BLSN)\b", raw))

    # Wind: "27025KT" or "27025G35KT" — use gust speed when present (it's the peak)
    wind_kt = 0.0
    wind_m = re.search(r"\b\d{3}(\d{2})(?:G(\d{2}))?KT\b", raw)
    if wind_m:
        main_wind = float(wind_m.group(1))
        gust_wind = float(wind_m.group(2)) if wind_m.group(2) else 0.0
        wind_kt = max(main_wind, gust_wind)

    # Visibility: parse AFTER the wind token to avoid matching year/date digits.
    # Strategy: find the wind token end, then scan for vis in remaining string.
    vis_m = 9999.0
    after_wind = raw
    if wind_m:
        after_wind = raw[wind_m.end():]

    # Metric visibility: standalone 4-digit token (100–9999 m), e.g. "1200" "9999"
    vis_match = re.search(r"(?<!\S)(\d{4})(?!\d)", after_wind)
    if vis_match:
        v = float(vis_match.group(1))
        if 100 <= v <= 9999:
            vis_m = v

    # Statute miles visibility (US METARs): "1/2SM", "3/4SM", "1SM", "1 1/2SM"
    if vis_m == 9999.0:
        # Fractional: "1/2SM", "3/4SM"
        frac_m = re.search(r"\b(\d)/(\d)SM\b", after_wind)
        if frac_m:
            vis_m = (float(frac_m.group(1)) / float(frac_m.group(2))) * 1609.34
        else:
            # Whole + fraction: "1 1/2SM"
            mixed_m = re.search(r"\b(\d+)\s+(\d)/(\d)SM\b", after_wind)
            if mixed_m:
                vis_m = (float(mixed_m.group(1)) + float(mixed_m.group(2)) / float(mixed_m.group(3))) * 1609.34
            else:
                # Whole miles: "2SM"
                whole_m = re.search(r"\b(\d+)SM\b", after_wind)
                if whole_m:
                    vis_m = float(whole_m.group(1)) * 1609.34

    return WeatherRiskFactors(
        has_thunderstorm=has_ts,
        has_low_visibility=vis_m < 1600,
        has_strong_wind=wind_kt > 25,
        has_freezing=has_freezing,
        has_fog=has_fog,
        wind_kt=wind_kt,
        visibility_m=round(vis_m, 1),
        raw=metar,
    )


def _weather_risk_score(w: WeatherRiskFactors) -> float:
    """Return 0.0-1.0 weather contribution to delay risk."""
    score = 0.0
    if w.has_thunderstorm:
        score += 0.45
    if w.has_low_visibility:
        score += 0.30
    if w.has_fog:
        score += 0.20
    if w.has_freezing:
        score += 0.25
    if w.has_strong_wind:
        score += 0.15
    # Gradual wind penalty
    if w.wind_kt > 15:
        score += min((w.wind_kt - 15) / 60, 0.15)
    return min(score, 1.0)


def _congestion_risk_score(hub_score: float) -> float:
    """Higher hub score → more congestion → higher delay risk."""
    # Non-linear: big hubs have proportionally more delay
    return hub_score ** 0.7 * 0.55


def _time_of_day_risk(dt: Optional[datetime]) -> float:
    """Peak departure windows have higher NAS/ground delay risk."""
    if dt is None:
        return 0.15  # neutral default
    h = dt.hour
    # Morning bank: 06-09, Afternoon bank: 14-19 are highest delay periods
    if 7 <= h <= 9:
        return 0.30
    if 15 <= h <= 19:
        return 0.40
    if 20 <= h <= 23:
        return 0.20  # late flights carry forward cascading delays
    return 0.10


def _route_risk_score(dist: float) -> float:
    """Very short and very long routes have different risk profiles."""
    if dist < 300:
        return 0.10   # short-haul: quick turnaround, less buffer
    if dist < 1000:
        return 0.05
    if dist < 3000:
        return 0.08
    return 0.12       # long-haul: more exposure windows


def _expected_delay_minutes(risk_score: float) -> float:
    """
    Map risk score to expected delay minutes.
    Based on US BTS industry average: ~12 min avg delay for all flights,
    ~55 min for flights classified as delayed (>15 min).
    """
    if risk_score < 0.20:
        return risk_score * 30        # 0-6 min
    if risk_score < 0.45:
        return 6 + (risk_score - 0.20) * 100   # 6-31 min
    if risk_score < 0.70:
        return 31 + (risk_score - 0.45) * 160  # 31-71 min
    return 71 + (risk_score - 0.70) * 300       # 71+ min severe


class DelayPredictor:
    """
    Predict flight delay risk for a given route.

    Args:
        model: Optional sklearn-compatible predictor. If supplied, its
               ``predict_proba(X)`` is called with a feature vector and
               overrides the built-in scoring logic. ``X`` shape: (1, 10).
        network: Pre-built NetworkIntelligence instance (reused across calls).

    Example::

        from aeronavx.core.delay_predictor import DelayPredictor

        predictor = DelayPredictor()
        result = predictor.predict("JFK", "LHR", departure=datetime(2026, 12, 25, 8, 0))
        print(result.summary())
        # JFK→LHR | Risk: MODERATE (38%) | Expected delay: ~21 min | Primary cause: congestion
    """

    def __init__(
        self,
        model=None,
        network: Optional[NetworkIntelligence] = None,
    ) -> None:
        self._model = model
        self._network = network or NetworkIntelligence()

    def _hub_score(self, iata: str) -> float:
        try:
            apt = get_airport(iata)
            hs = self._network.score_airport(apt)
            return hs.hub_score
        except Exception:
            return 0.3  # unknown airport → average

    def predict(
        self,
        origin_iata: str,
        destination_iata: str,
        departure: Optional[datetime] = None,
        origin_metar: Optional[str] = None,
        destination_metar: Optional[str] = None,
        fetch_metar: bool = False,
    ) -> DelayRiskResult:
        """
        Compute delay risk for a flight.

        Args:
            origin_iata: Origin airport IATA code (e.g. "JFK").
            destination_iata: Destination IATA code (e.g. "LHR").
            departure: Planned departure time (UTC). Used for time-of-day risk.
            origin_metar: Raw METAR string for origin. Overrides live fetch.
            destination_metar: Raw METAR string for destination.
            fetch_metar: If True, attempt live METAR fetch (requires ``requests``).

        Returns:
            :class:`DelayRiskResult` with risk score, level, expected delay,
            cause breakdown, and weather details.
        """
        origin_iata = origin_iata.upper().strip()
        destination_iata = destination_iata.upper().strip()

        if fetch_metar and origin_metar is None:
            try:
                from ..core.airports import get as _get
                from ..core.weather import get_metar as _get_metar
                origin_apt = _get(origin_iata)
                if origin_apt and origin_apt.gps_code:
                    origin_metar = _get_metar(origin_apt.gps_code)
            except Exception:
                pass

        if fetch_metar and destination_metar is None:
            try:
                from ..core.airports import get as _get
                from ..core.weather import get_metar as _get_metar
                dest_apt = _get(destination_iata)
                if dest_apt and dest_apt.gps_code:
                    destination_metar = _get_metar(dest_apt.gps_code)
            except Exception:
                pass

        wx_origin = _parse_metar_weather(origin_metar)
        wx_dest = _parse_metar_weather(destination_metar)

        hub_origin = self._hub_score(origin_iata)
        hub_dest = self._hub_score(destination_iata)

        try:
            dist = distance_km(origin_iata, destination_iata)
        except Exception:
            dist = 1500.0  # fallback

        wx_score_o = _weather_risk_score(wx_origin)
        wx_score_d = _weather_risk_score(wx_dest)
        wx_score = max(wx_score_o, wx_score_d) * 0.70 + min(wx_score_o, wx_score_d) * 0.30

        congestion_score = _congestion_risk_score(max(hub_origin, hub_dest))
        time_score = _time_of_day_risk(departure)
        route_score = _route_risk_score(dist)

        causes: dict[str, float] = {
            DelayCause.WEATHER.value: round(wx_score * 0.40, 4),
            DelayCause.CONGESTION.value: round(congestion_score * 0.35, 4),
            DelayCause.NAS.value: round(time_score * 0.15, 4),
            DelayCause.LATE_AIRCRAFT.value: round(route_score * 0.10, 4),
        }

        if self._model is not None:
            features = [[
                wx_score_o, wx_score_d,
                hub_origin, hub_dest,
                dist / 10000.0,
                float(wx_origin.wind_kt) / 60.0,
                float(wx_dest.wind_kt) / 60.0,
                float(wx_origin.visibility_m) / 9999.0,
                float(wx_dest.visibility_m) / 9999.0,
                (departure.hour / 23.0) if departure else 0.5,
            ]]
            try:
                if hasattr(self._model, "predict_proba"):
                    # Classifier: returns probability of delay
                    proba = self._model.predict_proba(features)[0]
                    risk_score = float(proba[1]) if len(proba) > 1 else float(proba[0])
                else:
                    # Regressor (.predict only): returns a risk score directly
                    pred = self._model.predict(features)
                    risk_score = float(pred[0]) if hasattr(pred, "__len__") else float(pred)
            except Exception:
                risk_score = sum(causes.values())
        else:
            risk_score = sum(causes.values())

        risk_score = max(0.0, min(risk_score, 1.0))

        if risk_score < 0.20:
            risk_level = DelayRisk.LOW
        elif risk_score < 0.45:
            risk_level = DelayRisk.MODERATE
        elif risk_score < 0.70:
            risk_level = DelayRisk.HIGH
        else:
            risk_level = DelayRisk.SEVERE

        primary_cause_key = max(causes, key=lambda k: causes[k])
        primary_cause = DelayCause(primary_cause_key)

        return DelayRiskResult(
            origin_iata=origin_iata,
            destination_iata=destination_iata,
            risk_score=round(risk_score, 4),
            risk_level=risk_level,
            expected_delay_minutes=round(_expected_delay_minutes(risk_score), 1),
            primary_cause=primary_cause,
            causes=causes,
            weather_origin=wx_origin,
            weather_destination=wx_dest,
            hub_score_origin=round(hub_origin, 4),
            hub_score_destination=round(hub_dest, 4),
            distance_km=round(dist, 1),
        )

    def predict_batch(
        self,
        routes: list[tuple[str, str]],
        departure: Optional[datetime] = None,
    ) -> list[DelayRiskResult]:
        """Score multiple routes at once."""
        return [self.predict(o, d, departure=departure) for o, d in routes]

    def rank_routes(
        self,
        routes: list[tuple[str, str]],
        departure: Optional[datetime] = None,
    ) -> list[DelayRiskResult]:
        """Return routes sorted from highest to lowest delay risk."""
        results = self.predict_batch(routes, departure=departure)
        return sorted(results, key=lambda r: r.risk_score, reverse=True)


def predict_delay(
    origin_iata: str,
    destination_iata: str,
    departure: Optional[datetime] = None,
    origin_metar: Optional[str] = None,
    destination_metar: Optional[str] = None,
    fetch_metar: bool = False,
) -> DelayRiskResult:
    """
    Module-level convenience wrapper around :class:`DelayPredictor`.

    Example::

        from aeronavx.core.delay_predictor import predict_delay
        result = predict_delay("JFK", "LHR")
        print(result.summary())
    """
    return DelayPredictor().predict(
        origin_iata,
        destination_iata,
        departure=departure,
        origin_metar=origin_metar,
        destination_metar=destination_metar,
        fetch_metar=fetch_metar,
    )
