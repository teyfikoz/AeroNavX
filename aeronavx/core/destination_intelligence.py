"""
Destination Intelligence — aeronavx v3.3.0

Links airports to city travel purpose profiles (from geodatasim or built-in
lightweight mapping). Answers: "What kind of travellers fly this route?",
"Is this airport a tourism hub or a business hub?", "Which airports are top
romance/adventure/backpacker destinations?"

No geodatasim dependency required — a lightweight IATA → city mapping is
embedded here. Install geodatasim for full 150-city profiles.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    pass

# ---------------------------------------------------------------------------
# Lightweight IATA → city travel purpose mapping (no external dependency)
# ---------------------------------------------------------------------------

TRAVEL_PURPOSES = [
    "cultural", "business", "romance", "family", "luxury",
    "backpacker", "adventure", "beach", "religious", "gastronomy",
]

# IATA code → (city, country, iso2, continent, top3_purposes, avg_price_usd)
_IATA_CITY_MAP: dict[str, tuple[str, str, str, str, list[str], int]] = {
    # Format: iata → (city, country, iso2, continent, purposes, avg_price_usd)

    # ── Europe ──────────────────────────────────────────────────────────────
    "CDG": ("Paris", "France", "FR", "EU", ["romance", "cultural", "luxury"], 220),
    "ORY": ("Paris", "France", "FR", "EU", ["romance", "cultural", "backpacker"], 180),
    "LHR": ("London", "United Kingdom", "GB", "EU", ["business", "cultural", "luxury"], 240),
    "LGW": ("London", "United Kingdom", "GB", "EU", ["business", "cultural", "backpacker"], 200),
    "STN": ("London", "United Kingdom", "GB", "EU", ["backpacker", "business", "cultural"], 150),
    "FCO": ("Rome", "Italy", "IT", "EU", ["cultural", "religious", "gastronomy"], 180),
    "BCN": ("Barcelona", "Spain", "ES", "EU", ["cultural", "beach", "gastronomy"], 160),
    "AMS": ("Amsterdam", "Netherlands", "NL", "EU", ["cultural", "business", "backpacker"], 170),
    "VIE": ("Vienna", "Austria", "AT", "EU", ["cultural", "romance", "luxury"], 175),
    "PRG": ("Prague", "Czech Republic", "CZ", "EU", ["cultural", "backpacker", "romance"], 95),
    "LIS": ("Lisbon", "Portugal", "PT", "EU", ["cultural", "backpacker", "gastronomy"], 110),
    "OPO": ("Porto", "Portugal", "PT", "EU", ["cultural", "backpacker", "gastronomy"], 95),
    "ATH": ("Athens", "Greece", "GR", "EU", ["cultural", "beach", "religious"], 120),
    "JTR": ("Santorini", "Greece", "GR", "EU", ["romance", "luxury", "beach"], 350),
    "JMK": ("Mykonos", "Greece", "GR", "EU", ["beach", "luxury", "romance"], 400),
    "VCE": ("Venice", "Italy", "IT", "EU", ["romance", "cultural", "luxury"], 250),
    "FLR": ("Florence", "Italy", "IT", "EU", ["cultural", "gastronomy", "romance"], 180),
    "BUD": ("Budapest", "Hungary", "HU", "EU", ["cultural", "backpacker", "romance"], 90),
    "DBV": ("Dubrovnik", "Croatia", "HR", "EU", ["beach", "cultural", "luxury"], 180),
    "KEF": ("Reykjavik", "Iceland", "IS", "EU", ["adventure", "cultural", "luxury"], 220),
    "CPH": ("Copenhagen", "Denmark", "DK", "EU", ["business", "cultural", "gastronomy"], 220),
    "ARN": ("Stockholm", "Sweden", "SE", "EU", ["business", "cultural", "luxury"], 200),
    "TXL": ("Berlin", "Germany", "DE", "EU", ["cultural", "business", "backpacker"], 130),
    "BER": ("Berlin", "Germany", "DE", "EU", ["cultural", "business", "backpacker"], 130),
    "MUC": ("Munich", "Germany", "DE", "EU", ["cultural", "gastronomy", "business"], 160),
    "ZRH": ("Zurich", "Switzerland", "CH", "EU", ["business", "luxury"], 350),
    "NCE": ("Nice / Monaco", "France/Monaco", "FR", "EU", ["luxury", "romance", "beach"], 300),
    "IBZ": ("Ibiza", "Spain", "ES", "EU", ["beach", "luxury", "romance"], 220),
    "MAD": ("Madrid", "Spain", "ES", "EU", ["cultural", "gastronomy", "business"], 150),
    "DUB": ("Dublin", "Ireland", "IE", "EU", ["cultural", "backpacker", "business"], 160),
    "BRU": ("Brussels", "Belgium", "BE", "EU", ["business", "cultural", "gastronomy"], 160),
    "KRK": ("Krakow", "Poland", "PL", "EU", ["cultural", "religious", "backpacker"], 70),
    "WAW": ("Warsaw", "Poland", "PL", "EU", ["business", "cultural", "backpacker"], 90),
    "MXP": ("Milan", "Italy", "IT", "EU", ["business", "luxury", "cultural"], 180),
    "LIN": ("Milan", "Italy", "IT", "EU", ["business", "cultural", "luxury"], 160),
    "SVQ": ("Seville", "Spain", "ES", "EU", ["cultural", "gastronomy"], 120),
    "EDI": ("Edinburgh", "United Kingdom", "GB", "EU", ["cultural", "backpacker"], 140),
    "TLL": ("Tallinn", "Estonia", "EE", "EU", ["cultural", "backpacker", "romance"], 70),

    # ── Turkey ───────────────────────────────────────────────────────────────
    "IST": ("Istanbul", "Turkey", "TR", "AS", ["cultural", "romance", "business"], 149),
    "SAW": ("Istanbul", "Turkey", "TR", "AS", ["cultural", "business", "backpacker"], 120),
    "AYT": ("Antalya", "Turkey", "TR", "AS", ["beach", "luxury", "family"], 120),
    "ESB": ("Ankara", "Turkey", "TR", "AS", ["business", "cultural"], 85),
    "ADB": ("Izmir", "Turkey", "TR", "AS", ["business", "beach", "cultural"], 95),
    "BJV": ("Bodrum", "Turkey", "TR", "AS", ["beach", "luxury", "romance"], 220),
    "DLM": ("Marmaris/Dalaman", "Turkey", "TR", "AS", ["beach", "family", "luxury"], 100),
    "TZX": ("Trabzon", "Turkey", "TR", "AS", ["cultural", "adventure", "religious"], 60),
    "NAV": ("Cappadocia/Nevşehir", "Turkey", "TR", "AS", ["cultural", "romance", "adventure"], 180),

    # ── Middle East ──────────────────────────────────────────────────────────
    "DXB": ("Dubai", "UAE", "AE", "AS", ["luxury", "business", "family"], 300),
    "AUH": ("Abu Dhabi", "UAE", "AE", "AS", ["luxury", "business", "cultural"], 250),
    "DOH": ("Doha", "Qatar", "QA", "AS", ["business", "luxury", "cultural"], 220),
    "RUH": ("Riyadh", "Saudi Arabia", "SA", "AS", ["business", "religious"], 150),
    "JED": ("Jeddah", "Saudi Arabia", "SA", "AS", ["business", "religious", "cultural"], 130),
    "MED": ("Medina", "Saudi Arabia", "SA", "AS", ["religious", "cultural"], 120),
    "TLV": ("Tel Aviv", "Israel", "IL", "AS", ["business", "beach", "cultural"], 180),
    "CAI": ("Cairo", "Egypt", "EG", "AF", ["cultural", "religious", "adventure"], 90),
    "RAK": ("Marrakech", "Morocco", "MA", "AF", ["cultural", "luxury", "backpacker"], 120),
    "CMN": ("Casablanca", "Morocco", "MA", "AF", ["business", "cultural"], 100),
    "AMM": ("Amman", "Jordan", "JO", "AS", ["cultural", "religious", "adventure"], 100),

    # ── Asia ─────────────────────────────────────────────────────────────────
    "NRT": ("Tokyo", "Japan", "JP", "AS", ["cultural", "gastronomy", "business"], 180),
    "HND": ("Tokyo", "Japan", "JP", "AS", ["cultural", "gastronomy", "business"], 180),
    "KIX": ("Osaka", "Japan", "JP", "AS", ["gastronomy", "cultural", "backpacker"], 130),
    "ITM": ("Osaka", "Japan", "JP", "AS", ["gastronomy", "cultural", "backpacker"], 130),
    "KIJ": ("Kyoto", "Japan", "JP", "AS", ["cultural", "religious", "romance"], 160),
    "SIN": ("Singapore", "Singapore", "SG", "AS", ["business", "luxury", "gastronomy"], 220),
    "BKK": ("Bangkok", "Thailand", "TH", "AS", ["cultural", "backpacker", "gastronomy"], 80),
    "CNX": ("Chiang Mai", "Thailand", "TH", "AS", ["cultural", "backpacker", "religious"], 50),
    "HKT": ("Phuket", "Thailand", "TH", "AS", ["beach", "luxury", "backpacker"], 100),
    "DPS": ("Bali", "Indonesia", "ID", "AS", ["beach", "romance", "cultural"], 90),
    "HKG": ("Hong Kong", "Hong Kong", "HK", "AS", ["business", "luxury", "gastronomy"], 220),
    "ICN": ("Seoul", "South Korea", "KR", "AS", ["cultural", "business", "gastronomy"], 150),
    "PEK": ("Beijing", "China", "CN", "AS", ["cultural", "business", "religious"], 130),
    "PVG": ("Shanghai", "China", "CN", "AS", ["business", "luxury", "cultural"], 160),
    "KUL": ("Kuala Lumpur", "Malaysia", "MY", "AS", ["business", "cultural", "backpacker"], 80),
    "MLE": ("Maldives", "Maldives", "MV", "AS", ["luxury", "romance", "beach"], 500),
    "KTM": ("Kathmandu", "Nepal", "NP", "AS", ["adventure", "cultural", "religious"], 40),
    "DEL": ("Delhi", "India", "IN", "AS", ["cultural", "business", "religious"], 70),
    "BOM": ("Mumbai", "India", "IN", "AS", ["business", "cultural", "gastronomy"], 100),
    "GOI": ("Goa", "India", "IN", "AS", ["beach", "backpacker", "romance"], 60),
    "DAD": ("Hoi An/Da Nang", "Vietnam", "VN", "AS", ["cultural", "backpacker", "beach"], 50),
    "HAN": ("Hanoi", "Vietnam", "VN", "AS", ["cultural", "backpacker", "gastronomy"], 50),
    "REP": ("Siem Reap", "Cambodia", "KH", "AS", ["cultural", "religious", "backpacker"], 45),
    "CMB": ("Colombo", "Sri Lanka", "LK", "AS", ["cultural", "beach", "adventure"], 70),

    # ── Americas ─────────────────────────────────────────────────────────────
    "JFK": ("New York", "USA", "US", "NA", ["business", "cultural", "luxury"], 300),
    "EWR": ("New York", "USA", "US", "NA", ["business", "cultural", "luxury"], 280),
    "LGA": ("New York", "USA", "US", "NA", ["business", "cultural", "luxury"], 280),
    "LAX": ("Los Angeles", "USA", "US", "NA", ["cultural", "beach", "luxury"], 250),
    "MIA": ("Miami", "USA", "US", "NA", ["beach", "luxury", "business"], 230),
    "LAS": ("Las Vegas", "USA", "US", "NA", ["luxury", "family", "romance"], 200),
    "SFO": ("San Francisco", "USA", "US", "NA", ["business", "cultural", "gastronomy"], 280),
    "MSY": ("New Orleans", "USA", "US", "NA", ["gastronomy", "cultural"], 160),
    "CUN": ("Cancun", "Mexico", "MX", "NA", ["beach", "luxury", "family"], 180),
    "MEX": ("Mexico City", "Mexico", "MX", "NA", ["cultural", "gastronomy", "business"], 100),
    "EZE": ("Buenos Aires", "Argentina", "AR", "SA", ["cultural", "gastronomy", "romance"], 90),
    "GIG": ("Rio de Janeiro", "Brazil", "BR", "SA", ["beach", "cultural", "romance"], 120),
    "LIM": ("Lima", "Peru", "PE", "SA", ["cultural", "gastronomy", "business"], 100),
    "CUZ": ("Cusco", "Peru", "PE", "SA", ["cultural", "adventure", "religious"], 90),
    "CTG": ("Cartagena", "Colombia", "CO", "SA", ["cultural", "beach", "romance"], 120),
    "ZQN": ("Queenstown", "New Zealand", "NZ", "OC", ["adventure", "luxury", "romance"], 180),
    "HAV": ("Havana", "Cuba", "CU", "NA", ["cultural", "backpacker"], 80),

    # ── Africa ───────────────────────────────────────────────────────────────
    "CPT": ("Cape Town", "South Africa", "ZA", "AF", ["cultural", "adventure", "beach"], 130),
    "NBO": ("Nairobi", "Kenya", "KE", "AF", ["business", "adventure"], 90),
    "ZNZ": ("Zanzibar", "Tanzania", "TZ", "AF", ["beach", "cultural", "romance"], 150),

    # ── Oceania ──────────────────────────────────────────────────────────────
    "SYD": ("Sydney", "Australia", "AU", "OC", ["business", "beach", "cultural"], 200),
    "MEL": ("Melbourne", "Australia", "AU", "OC", ["cultural", "gastronomy", "business"], 180),
    "AKL": ("Auckland", "New Zealand", "NZ", "OC", ["business", "adventure", "cultural"], 160),
    "BOB": ("Bora Bora", "French Polynesia", "PF", "OC", ["luxury", "romance", "beach"], 700),
}

_CONTINENT_NAMES = {
    "EU": "Europe", "AS": "Asia", "AF": "Africa",
    "NA": "North America", "SA": "South America", "OC": "Oceania",
}


@dataclass
class AirportTravelProfile:
    """Travel purpose profile for an airport / destination."""
    iata: str
    city: str
    country: str
    iso2: str
    continent: str
    dominant_purposes: list[str]
    avg_price_usd: int
    is_hub: bool = False
    hub_score: float = 0.0

    @property
    def continent_name(self) -> str:
        return _CONTINENT_NAMES.get(self.continent, self.continent)

    def to_dict(self) -> dict:
        return {
            "iata": self.iata,
            "city": self.city,
            "country": self.country,
            "iso2": self.iso2,
            "continent": self.continent_name,
            "dominant_purposes": self.dominant_purposes,
            "avg_price_usd": self.avg_price_usd,
            "is_hub": self.is_hub,
            "hub_score": self.hub_score,
        }


@dataclass
class RouteTourismProfile:
    """Tourism vs business profile for an origin → destination route."""
    origin_iata: str
    destination_iata: str
    origin_city: str
    destination_city: str
    destination_purposes: list[str]
    travel_type: str          # "leisure", "business", "mixed"
    leisure_score: float      # 0–1
    business_score: float     # 0–1
    avg_destination_price: int
    layover_worthy: bool


class DestinationIntelligence:
    """
    Destination intelligence layer for aeronavx.

    Links IATA airport codes to city travel purposes.
    Optionally enriched with full geodatasim CityTravelProfile data.

    Usage:
        >>> from aeronavx.core.destination_intelligence import DestinationIntelligence
        >>> di = DestinationIntelligence()

        >>> # What kind of destination is Dubai?
        >>> profile = di.airport_profile("DXB")
        >>> print(profile.dominant_purposes)
        ['luxury', 'business', 'family']

        >>> # What's the tourism character of IST → DPS (Istanbul → Bali)?
        >>> route = di.route_profile("IST", "DPS")
        >>> print(route.travel_type)
        'leisure'

        >>> # Find top romance airports in Europe
        >>> romance = di.airports_by_purpose("romance", continent="EU", top_n=5)
    """

    def __init__(self, use_geodatasim: bool = True) -> None:
        self._geodatasim_available = False
        self._geo_tagger = None

        if use_geodatasim:
            try:
                from geodatasim.intelligence.travel_purpose import TravelPurposeTagger
                self._geo_tagger = TravelPurposeTagger()
                self._geodatasim_available = True
            except ImportError:
                pass

    # ------------------------------------------------------------------
    # Core lookup
    # ------------------------------------------------------------------

    def airport_profile(self, iata: str) -> Optional[AirportTravelProfile]:
        """Return travel profile for an airport by IATA code."""
        iata = iata.upper()
        if iata not in _IATA_CITY_MAP:
            return None
        city, country, iso2, continent, purposes, price = _IATA_CITY_MAP[iata]
        return AirportTravelProfile(
            iata=iata,
            city=city,
            country=country,
            iso2=iso2,
            continent=continent,
            dominant_purposes=purposes,
            avg_price_usd=price,
        )

    def city_profile(self, iata: str):
        """Return full geodatasim CityTravelProfile if available, else None."""
        if not self._geo_tagger or iata not in _IATA_CITY_MAP:
            return None
        city = _IATA_CITY_MAP[iata][0]
        try:
            return self._geo_tagger.tag(city)
        except (ValueError, KeyError):
            return None

    # ------------------------------------------------------------------
    # Route analysis
    # ------------------------------------------------------------------

    def route_profile(self, origin_iata: str, dest_iata: str) -> Optional[RouteTourismProfile]:
        """Classify a route as leisure / business / mixed."""
        dest = self.airport_profile(dest_iata.upper())
        if not dest:
            return None
        orig = self.airport_profile(origin_iata.upper())
        orig_city = orig.city if orig else origin_iata.upper()

        _leisure_purposes = {
            "beach", "romance", "cultural", "backpacker", "adventure", "religious", "gastronomy"
        }
        _business_purposes = {"business"}

        leisure_score = sum(
            1.0 for p in dest.dominant_purposes if p in _leisure_purposes
        ) / max(len(dest.dominant_purposes), 1)
        business_score = sum(
            1.0 for p in dest.dominant_purposes if p in _business_purposes
        ) / max(len(dest.dominant_purposes), 1)

        if business_score >= 0.5:
            travel_type = "business"
        elif leisure_score >= 0.65:
            travel_type = "leisure"
        else:
            travel_type = "mixed"

        # Layover-worthy: destination has ≥2 leisure purposes AND avg_price < $300
        layover_worthy = (
            sum(1 for p in dest.dominant_purposes if p in _leisure_purposes) >= 2
            and dest.avg_price_usd < 300
        )

        return RouteTourismProfile(
            origin_iata=origin_iata.upper(),
            destination_iata=dest_iata.upper(),
            origin_city=orig_city,
            destination_city=dest.city,
            destination_purposes=dest.dominant_purposes,
            travel_type=travel_type,
            leisure_score=round(leisure_score, 2),
            business_score=round(business_score, 2),
            avg_destination_price=dest.avg_price_usd,
            layover_worthy=layover_worthy,
        )

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------

    def airports_by_purpose(
        self,
        purpose: str,
        continent: Optional[str] = None,
        top_n: int = 10,
    ) -> list[AirportTravelProfile]:
        """Return airports where purpose is in dominant_purposes, filtered by continent."""
        results = []
        seen_cities: set[str] = set()

        for iata, (city, country, iso2, cont, purposes, price) in _IATA_CITY_MAP.items():
            if city in seen_cities:
                continue
            if purpose not in purposes:
                continue
            if continent and cont != continent.upper():
                continue
            results.append(AirportTravelProfile(
                iata=iata,
                city=city,
                country=country,
                iso2=iso2,
                continent=cont,
                dominant_purposes=purposes,
                avg_price_usd=price,
            ))
            seen_cities.add(city)

        # Sort: purpose rank (position 0 = best match) then price
        results.sort(key=lambda p: (
            p.dominant_purposes.index(purpose) if purpose in p.dominant_purposes else 99,
            p.avg_price_usd,
        ))
        return results[:top_n]

    def layover_guide(
        self,
        iata: str,
        min_hours: float = 4.0,
        max_hours: float = 24.0,
    ) -> dict:
        """
        Rate an airport as a layover destination.

        Returns a dict with rating (excellent/good/fair/poor),
        recommended activities, and practical info.
        """
        profile = self.airport_profile(iata)
        if not profile:
            return {"iata": iata, "rating": "unknown", "note": "Airport not in database"}

        _leisure_purposes = {
            "beach", "romance", "cultural", "backpacker", "adventure", "gastronomy"
        }
        leisure_count = sum(1 for p in profile.dominant_purposes if p in _leisure_purposes)

        # Quick access factor (proxy: price < 200 = easy cheap cabs)
        accessible = profile.avg_price_usd < 200

        if leisure_count >= 2 and accessible:
            rating = "excellent"
        elif leisure_count >= 1 and accessible:
            rating = "good"
        elif leisure_count >= 1:
            rating = "fair"
        else:
            rating = "poor"

        # Purpose → activity suggestions
        _activity_map = {
            "cultural": "Visit a museum or historic site",
            "gastronomy": "Grab a local meal in the city center",
            "beach": "Take a taxi to the nearest beach",
            "romance": "Walk the old town / riverside",
            "backpacker": "Explore on foot — very walkable city",
            "adventure": "Book a half-day tour or hike",
            "religious": "Visit a local temple or mosque",
            "business": "Catch up on work in a café",
        }
        activities = [
            _activity_map[p]
            for p in profile.dominant_purposes
            if p in _activity_map
        ][:3]

        lo = profile.avg_price_usd // 10
        hi = profile.avg_price_usd // 7
        city_access_note = f"~${lo}–{hi} taxi to city center (est.)"

        return {
            "iata": iata,
            "city": profile.city,
            "country": profile.country,
            "rating": rating,
            "leisure_count": leisure_count,
            "purposes": profile.dominant_purposes,
            "suggested_activities": activities,
            "city_access": city_access_note,
            "best_for": (
                f"{'long' if max_hours >= 12 else 'short'} layovers"
                f" ({min_hours:.0f}–{max_hours:.0f}h)"
            ),
        }

    def continent_summary(self) -> dict[str, dict]:
        """Return per-continent breakdown of airport count by top purpose."""
        from collections import Counter, defaultdict
        cont_data: dict[str, list] = defaultdict(list)
        seen: set[str] = set()

        for iata, (city, country, iso2, cont, purposes, price) in _IATA_CITY_MAP.items():
            if city in seen:
                continue
            seen.add(city)
            if purposes:
                cont_data[cont].append(purposes[0])

        result = {}
        for cont, top_purposes in cont_data.items():
            counts = Counter(top_purposes)
            result[_CONTINENT_NAMES.get(cont, cont)] = {
                "city_count": len(top_purposes),
                "top_purpose": counts.most_common(1)[0][0],
                "purpose_breakdown": dict(counts.most_common()),
            }
        return result


# ---------------------------------------------------------------------------
# Convenience functions
# ---------------------------------------------------------------------------

def airport_travel_profile(iata: str) -> Optional[AirportTravelProfile]:
    """Quick one-shot airport profile."""
    return DestinationIntelligence().airport_profile(iata)


def route_travel_type(origin: str, dest: str) -> str:
    """Return 'leisure', 'business', or 'mixed' for a route."""
    rp = DestinationIntelligence().route_profile(origin, dest)
    return rp.travel_type if rp else "unknown"


def top_romance_airports(continent: Optional[str] = None, n: int = 5) -> list[AirportTravelProfile]:
    return DestinationIntelligence().airports_by_purpose("romance", continent, n)


def top_backpacker_airports(
    continent: Optional[str] = None, n: int = 5
) -> list[AirportTravelProfile]:
    return DestinationIntelligence().airports_by_purpose("backpacker", continent, n)


def top_business_airports(
    continent: Optional[str] = None, n: int = 5
) -> list[AirportTravelProfile]:
    return DestinationIntelligence().airports_by_purpose("business", continent, n)
