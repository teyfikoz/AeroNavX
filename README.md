# AeroNavX

**Production-grade aviation data library** — 84,000+ airports, Haversine/Vincenty distances, great-circle routing, CO2 emissions, METAR/TAF weather, and runway analytics. No API key required.

[![Build](https://github.com/teyfikoz/aeronavx/actions/workflows/publish.yml/badge.svg)](https://github.com/teyfikoz/aeronavx/actions/workflows/publish.yml)
[![PyPI version](https://badge.fury.io/py/aeronavx.svg)](https://pypi.org/project/aeronavx/)
[![CI](https://github.com/teyfikoz/AeroNavX/actions/workflows/ci.yml/badge.svg)](https://github.com/teyfikoz/AeroNavX/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![GitHub Sponsors](https://img.shields.io/github/sponsors/teyfikoz?label=Sponsor&logo=GitHub)](https://github.com/sponsors/teyfikoz)

## Support the Project

If AeroNavX powers your aviation app or saves you hours of data wrangling, consider [sponsoring on GitHub](https://github.com/sponsors/teyfikoz). It helps fund data updates, new features, and ongoing maintenance.

## Installation

```bash
pip install aeronavx
```

Full extras (pandas, fuzzy search, timezone, weather):

```bash
pip install "aeronavx[full]"
```

## Quick Start

```python
import aeronavx

# Look up airports by IATA or ICAO code
ist = aeronavx.get_airport("IST")   # Istanbul Airport
jfk = aeronavx.get_airport("JFK")  # John F. Kennedy

print(ist.name)           # İstanbul Airport
print(ist.iso_country)    # TR
print(ist.latitude_deg)   # 41.261297
print(ist.longitude_deg)  # 28.741951

# Distance between two airports (functions take coordinates: lat1, lon1, lat2, lon2)
dist = aeronavx.distance_km(*ist.coords(), *jfk.coords())
print(f"{dist:,.0f} km")  # 8,027 km

# Estimate flight time (takes Airport objects) and CO2 (takes IATA codes)
hours = aeronavx.estimate_flight_time(ist, jfk)
co2   = aeronavx.estimate_co2_kg_for_segment("IST", "JFK")
print(f"Flight time: {hours:.1f}h | CO2: {co2:.0f} kg/pax")  # Flight time: 9.6h | CO2: 923 kg/pax
```

> Coordinates come from the bundled [OurAirports](https://ourairports.com/data/) dataset.
> For IST/LTFM it stores 41.261297, 28.741951, roughly 1.7 km from the published
> aerodrome reference point (≈41.2753, 28.7519).

---

## Features at a Glance

| Feature | Description |
|---------|-------------|
| **84,000+ Airports** | OurAirports dataset — IATA, ICAO, coordinates, type, country |
| **Distance** | Haversine, Vincenty, Spherical Law of Cosines — km, mi, nmi |
| **Geodesy** | Bearing, midpoint, great-circle waypoints |
| **Search** | Fuzzy name search, nearest N airports, radius search |
| **Routing** | Multi-segment routes, flight time estimation |
| **Emissions** | CO2 kg per passenger per segment |
| **Runways** | Runway database — length, surface, longest, paved |
| **Weather** | Live METAR and TAF data (no key needed) |
| **Statistics** | Country, continent, global airport analytics |
| **CLI** | `aeronavx IST JFK` command-line interface |
| **🤖 AI Delay Predictor** | Real ML model trained on **1.2M actual BTS flights** (Jan 2019+2020) — 17 carriers, 353 airports, AUC 0.70. Lazy-loaded from HuggingFace Hub, zero config |

## 🤖 AI Delay Predictor (v4.1 — Real Kaggle Data)

Trained on **1,168,277 real US flight records** from the Bureau of Transportation Statistics
(Kaggle: `divyansh22/flight-delay-prediction`). No synthetic data, no guesswork.

<!-- readme-test: skip -->
```python
from aeronavx.ml_model import DelayModelLoader

loader = DelayModelLoader()
result = loader.predict(
    carrier="AA", origin="JFK", dest="LAX",
    month=1, day_of_week=3, dep_hour=8, distance_km=3989
)
print(result)
# {'delay_probability': 0.24, 'predicted_delay_min': 12, 'confidence': 'high',
#  'carrier': 'AA', 'route': 'JFK→LAX', 'model': 'onnx_v2.0'}
```

**Model details:**
- Dataset: 1.2M BTS flights (Jan 2019 + Jan 2020), 15.5% delay rate
- Features: carrier, origin, dest, day_of_week, dep_hour, distance_km
- Classifier AUC: **0.7005** on held-out test set
- Model hosted: [`teyfikoz/aeronavx-delay-model`](https://huggingface.co/teyfikoz/aeronavx-delay-model) on HuggingFace Hub
- Lazy-loaded on first call → cached locally at `~/.cache/aeronavx/`

---

## Airport Lookup

```python
import aeronavx

# By IATA (3-letter)
ath = aeronavx.get_by_iata("ATH")   # Athens International

# By ICAO (4-letter)
ltba = aeronavx.get_by_icao("LTBA")  # Istanbul Ataturk (historical)

# Fuzzy name search
results = aeronavx.search_airports_by_name("heathrow")
for ap in results[:2]:
    print(f"{ap.iata_code or '-':4s} {ap.name}")  # iata_code is None for many airports
# -    Heathrow Airport
# LHR  London Heathrow Airport

# Airport object attributes
print(ist.iata_code)     # IST
print(ist.gps_code)      # LTFM  (ICAO code stored in gps_code field)
print(ist.elevation_ft)  # 325.0
print(ist.type)          # large_airport
print(ist.continent)     # EU
```

---

## Distance Calculations

```python
import aeronavx

# All distance units (pass coordinates)
ist = aeronavx.get_airport("IST")
syd = aeronavx.get_airport("SYD")

km  = aeronavx.distance(ist.latitude_deg, ist.longitude_deg,
                         syd.latitude_deg, syd.longitude_deg, unit="km")
mi  = aeronavx.distance(ist.latitude_deg, ist.longitude_deg,
                         syd.latitude_deg, syd.longitude_deg, unit="mi")
nmi = aeronavx.distance(ist.latitude_deg, ist.longitude_deg,
                         syd.latitude_deg, syd.longitude_deg, unit="nmi")
print(f"{km:,.0f} km / {mi:,.0f} mi / {nmi:,.0f} nmi")
# 14,972 km / 9,303 mi / 8,084 nmi

# Unit-specific wrappers also take coordinates
jfk = aeronavx.get_airport("JFK")
km2 = aeronavx.distance_km(*ist.coords(), *jfk.coords())
print(f"IST → JFK: {km2:,.0f} km")  # IST → JFK: 8,027 km

# Or use the Airport helper
print(f"{ist.distance_to(jfk):,.0f} km")  # 8,027 km
```

---

## Geodesy — Bearing, Midpoint, Path

```python
import aeronavx

ist = aeronavx.get_airport("IST")
jfk = aeronavx.get_airport("JFK")

# Initial bearing (true north = 0°); geodesy functions take lat1, lon1, lat2, lon2
bearing = aeronavx.initial_bearing(*ist.coords(), *jfk.coords())
print(f"Heading: {bearing:.1f}°")  # Heading: 308.9°

# Geographic midpoint (lat, lon)
mid = aeronavx.midpoint(*ist.coords(), *jfk.coords())
print(f"Midpoint: {mid[0]:.2f}, {mid[1]:.2f}")  # Midpoint: 54.20, -22.85

# Great-circle waypoints (num_points equally-spaced points, endpoints included)
waypoints = aeronavx.great_circle_path(*ist.coords(), *jfk.coords(), num_points=5)
for lat, lon in waypoints:
    print(f"  {lat:.2f}, {lon:.2f}")
```

---

## Nearest Airport Search

```python
import aeronavx

# Single nearest airport to a coordinate
# (includes heliports and small fields, which often have no IATA code)
nearest = aeronavx.nearest_airport(lat=41.0, lon=29.0)
print(nearest.name)  # Selimiye 1st Army Command Branch Heliport

# N nearest airports
top5 = aeronavx.nearest_airports(lat=51.5, lon=-0.1, n=5)
for ap in top5:
    print(f"{ap.iata_code or '-':4s}  {ap.type:14s} {ap.name}")
# -     heliport       The Royal London Hospital Helipad
# -     heliport       King's College Hospital Helipad
# ...

# All airports within radius
nearby = aeronavx.airports_within_radius(lat=41.0, lon=29.0, radius_km=100)
print(f"Found {len(nearby)} airports within 100 km of Istanbul")  # Found 70 airports within 100 km of Istanbul
```

---

## Multi-Segment Routing

```python
import aeronavx

# Total route distance (takes a sequence of Airport objects)
legs = [aeronavx.get_airport(c) for c in ["JFK", "LHR", "DXB", "SIN", "SYD"]]
total_km = aeronavx.route_distance(legs)
print(f"JFK-LHR-DXB-SIN-SYD: {total_km:,.0f} km")  # JFK-LHR-DXB-SIN-SYD: 23,178 km

# Estimate flight time in hours: great-circle distance / cruise speed (no taxi/stop overhead)
hours = aeronavx.estimate_flight_time(aeronavx.get_airport("IST"), aeronavx.get_airport("NRT"))
print(f"IST → NRT: {hours:.1f} hours")  # IST → NRT: 10.8 hours
```

---

## CO2 Emissions

```python
import aeronavx

# CO2 per passenger (economy class, ICAO methodology)
co2 = aeronavx.estimate_co2_kg_for_segment("LHR", "JFK")
print(f"LHR → JFK: {co2:.0f} kg CO2/pax")  # LHR → JFK: 637 kg CO2/pax

# Compare routes
for dest in ["CDG", "DXB", "SIN", "NRT", "JFK"]:
    kg = aeronavx.estimate_co2_kg_for_segment("IST", dest)
    print(f"IST → {dest}: {kg:.0f} kg")
# IST → CDG: 255 kg
# IST → DXB: 348 kg
# ...
```

---

## Runway Data

```python
import aeronavx

# All runways for an airport
runways = aeronavx.get_runways_by_airport("LTFM")   # Istanbul Airport ICAO
for rwy in runways:
    print(f"Runway {rwy.le_ident}/{rwy.he_ident}: {rwy.length_ft:,.0f} ft, {rwy.surface}")
# Runway 16L/34R: 12,303 ft, ASP
# ...

# Longest runway
longest = aeronavx.get_longest_runway("LTFM")
print(f"Longest: {longest.length_ft:,.0f} ft ({longest.length_ft * 0.3048:.0f} m)")  # Longest: 13,451 ft (4100 m)

# Only paved runways
paved = aeronavx.get_paved_runways("KJFK")
print(f"JFK paved runways: {len(paved)}")  # JFK paved runways: 4
```

---

## Live Weather (METAR / TAF)

<!-- readme-test: skip -->
```python
import aeronavx

# Current METAR (no API key needed — Aviation Weather Center)
metar = aeronavx.get_metar("LTFM")
print(metar)
# LTFM 240550Z 32012KT 9999 FEW030 BKN080 14/06 Q1018 NOSIG

# TAF (terminal aerodrome forecast)
taf = aeronavx.get_taf("EGLL")
print(taf)
# TAF EGLL 240458Z 2406/2512 26010KT 9999 BKN020 ...
```

---

## Airport Statistics

```python
import aeronavx

# Country statistics (returns a CountryStats dataclass)
turkey = aeronavx.get_country_stats("TR")
print(f"Turkey: {turkey.total_airports} airports, {turkey.large_airports} large")  # Turkey: 392 airports, 8 large

# Continent statistics
eu_stats = aeronavx.get_continent_stats("EU")
print(eu_stats.total_airports, eu_stats.countries_count)  # 12253 52

# Global overview (returns a GlobalStats dataclass; use .as_dict() for a dict)
global_stats = aeronavx.get_global_stats()
print(f"Total airports in database: {global_stats.total_airports:,}")  # Total airports in database: 84,225

# Top 10 countries by airport count
top_countries = aeronavx.get_top_countries_by_airports(n=10)
for country, count in top_countries[:2]:
    print(f"  {country}: {count:,}")
#   US: 32,276
#   BR: 7,744

# Top countries by large airports only
top_large = aeronavx.get_top_countries_by_large_airports(n=5)
```

---

## Command-Line Interface

```bash
# Distance between two airports
aeronavx distance IST JFK

# Airport info
aeronavx info LHR

# Nearest airports to coordinates
aeronavx nearest 41.0 29.0 --n 5

# Current weather
aeronavx metar LTFM

# Route distance
aeronavx route JFK LHR DXB SIN SYD
```

---

## REST API (Optional)

```bash
pip install "aeronavx[api]"
uvicorn aeronavx.api.main:app --reload
```

```
GET /airports/{iata_or_icao}       → Airport details
GET /distance?from=IST&to=JFK      → Distance in km/mi/nmi
GET /nearest?lat=41.0&lon=29.0&n=5 → Nearest airports
GET /weather/metar/{icao}           → Live METAR
GET /stats/global                   → Global statistics
```

---

## Data Source

Airport data: [OurAirports](https://ourairports.com) — MIT License, 84,000+ airports worldwide updated regularly.

---

## License

MIT — [Teyfik Öz](https://github.com/teyfikoz)
