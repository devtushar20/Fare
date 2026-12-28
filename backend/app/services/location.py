"""Location intelligence engine for Mumbai launch market and global fallback."""

from __future__ import annotations

import math
import re
from typing import Any

import httpx

from app.config import get_settings
from app.services.cache import get_cache

# Curated Mumbai spatial index: localities, stations, metro stops, airport terminals, landmarks
MUMBAI_LOCATIONS: list[dict[str, Any]] = [
    {"id": "hiranandani", "name": "Powai, Hiranandani Gardens", "area": "Powai, Mumbai 400076", "lat": 19.1197, "lng": 72.9051, "kind": "locality", "tags": ["powai", "hiranandani", "galleria"]},
    {"id": "powai-lake", "name": "Powai Lake", "area": "Powai, Central Suburbs, Mumbai 400076", "lat": 19.1243, "lng": 72.9050, "kind": "landmark", "tags": ["powai", "lake"]},
    {"id": "chandivali", "name": "Chandivali Farm Road", "area": "Chandivali, Andheri East, Mumbai 400072", "lat": 19.1077, "lng": 72.8997, "kind": "locality", "tags": ["chandivali", "nahar", "raheja"]},
    {"id": "saki-vihar", "name": "Saki Vihar Road", "area": "Saki Vihar, Powai, Mumbai 400072", "lat": 19.1030, "lng": 72.8902, "kind": "street", "tags": ["saki vihar", "l&t", "powai"]},
    {"id": "iit-bombay", "name": "IIT Bombay Main Gate", "area": "Adi Shankaracharya Marg, Powai, Mumbai 400076", "lat": 19.1334, "lng": 72.9133, "kind": "landmark", "tags": ["iit", "powai", "campus"]},
    {"id": "marol-naka", "name": "Marol Naka Metro Station", "area": "Andheri-Kurla Road, Marol, Mumbai 400059", "lat": 19.1190, "lng": 72.8832, "kind": "transit", "tags": ["marol", "metro", "andheri east"]},
    {"id": "saki-naka", "name": "Saki Naka Metro Station", "area": "Andheri-Ghatkopar Link Rd, Mumbai 400072", "lat": 19.1035, "lng": 72.8878, "kind": "transit", "tags": ["saki naka", "metro", "andheri"]},
    {"id": "seepz", "name": "SEEPZ MIDC Gate", "area": "MIDC Central Road, Andheri East, Mumbai 400096", "lat": 19.1268, "lng": 72.8768, "kind": "business", "tags": ["seepz", "midc", "andheri east"]},
    {"id": "chakala", "name": "Chakala (J.B. Nagar) Metro", "area": "Andheri-Kurla Road, Andheri East, Mumbai 400099", "lat": 19.1117, "lng": 72.8648, "kind": "transit", "tags": ["chakala", "jb nagar", "metro"]},
    {"id": "vikhroli-w", "name": "Vikhroli Railway Station West", "area": "LBS Marg, Vikhroli West, Mumbai 400083", "lat": 19.1112, "lng": 72.9277, "kind": "transit", "tags": ["vikhroli", "lbs marg", "station"]},
    {"id": "kanjurmarg-w", "name": "Kanjurmarg Station West", "area": "LBS Marg, Kanjurmarg West, Mumbai 400078", "lat": 19.1288, "lng": 72.9285, "kind": "transit", "tags": ["kanjurmarg", "huma", "lbs"]},
    {"id": "bhandup-w", "name": "Bhandup West / Neptune Magnet Mall", "area": "LBS Marg, Bhandup West, Mumbai 400078", "lat": 19.1455, "lng": 72.9369, "kind": "locality", "tags": ["bhandup", "lbs"]},
    {"id": "ghatkopar-rcity", "name": "R City Mall, Ghatkopar West", "area": "LBS Marg, Ghatkopar West, Mumbai 400086", "lat": 19.0998, "lng": 72.9165, "kind": "landmark", "tags": ["ghatkopar", "r city", "mall"]},
    {"id": "ghatkopar-metro", "name": "Ghatkopar Metro & Railway Station", "area": "Ghatkopar West, Mumbai 400086", "lat": 19.0865, "lng": 72.9082, "kind": "transit", "tags": ["ghatkopar", "metro", "station"]},
    {"id": "csmi-t2", "name": "Mumbai Airport Terminal 2 (CSMIA T2)", "area": "Sahar, Andheri East, Mumbai 400099", "lat": 19.0974, "lng": 72.8745, "kind": "airport", "tags": ["airport", "t2", "csmia", "sahar", "international"]},
    {"id": "csmi-t1", "name": "Mumbai Airport Terminal 1 (Domestic)", "area": "Santacruz East, Mumbai 400099", "lat": 19.0914, "lng": 72.8535, "kind": "airport", "tags": ["airport", "t1", "santacruz", "domestic"]},
    {"id": "andheri-e", "name": "Andheri Railway Station (East)", "area": "Andheri East, Mumbai 400069", "lat": 19.1197, "lng": 72.8464, "kind": "transit", "tags": ["andheri", "station", "east"]},
    {"id": "andheri-w", "name": "Andheri West / Lokhandwala Complex", "area": "Lokhandwala, Andheri West, Mumbai 400053", "lat": 19.1398, "lng": 72.8256, "kind": "locality", "tags": ["andheri west", "lokhandwala", "infinity"]},
    {"id": "versova", "name": "Versova Metro Station", "area": "Seven Bungalows, Andheri West, Mumbai 400061", "lat": 19.1301, "lng": 72.8213, "kind": "transit", "tags": ["versova", "metro", "yagnik"]},
    {"id": "jogeshwari-w", "name": "Jogeshwari Station West", "area": "SV Road, Jogeshwari West, Mumbai 400102", "lat": 19.1361, "lng": 72.8489, "kind": "transit", "tags": ["jogeshwari", "sv road"]},
    {"id": "goregaon-nesco", "name": "Goregaon East / NESCO Bombay Exhibition", "area": "Western Express Hwy, Goregaon East, Mumbai 400063", "lat": 19.1518, "lng": 72.8529, "kind": "business", "tags": ["goregaon", "nesco", "weh"]},
    {"id": "malad-inorbit", "name": "Malad West / Inorbit Mall", "area": "New Link Road, Malad West, Mumbai 400064", "lat": 19.1726, "lng": 72.8364, "kind": "landmark", "tags": ["malad", "inorbit", "mindspace"]},
    {"id": "kandivali-e", "name": "Kandivali East / Thakur Village", "area": "Western Express Hwy, Kandivali East, Mumbai 400101", "lat": 19.2059, "lng": 72.8744, "kind": "locality", "tags": ["kandivali", "thakur village"]},
    {"id": "borivali-w", "name": "Borivali Railway Station West", "area": "Borivali West, Mumbai 400092", "lat": 19.2288, "lng": 72.8567, "kind": "transit", "tags": ["borivali", "station"]},
    {"id": "bkc-gblock", "name": "BKC (Bandra Kurla Complex) G Block", "area": "G Block, Bandra East, Mumbai 400051", "lat": 19.0653, "lng": 72.8687, "kind": "business", "tags": ["bkc", "jio world", "bandra east"]},
    {"id": "bkc-jioworld", "name": "Jio World Drive / Convention Centre", "area": "BKC, Bandra East, Mumbai 400051", "lat": 19.0672, "lng": 72.8648, "kind": "landmark", "tags": ["jio world", "bkc", "mall"]},
    {"id": "bandra-e", "name": "Bandra Terminus / Bandra East", "area": "Bandra East, Mumbai 400051", "lat": 19.0626, "lng": 72.8421, "kind": "transit", "tags": ["bandra terminus", "bandra east"]},
    {"id": "bandra-w", "name": "Bandra West / Pali Hill", "area": "Pali Hill, Bandra West, Mumbai 400050", "lat": 19.0596, "lng": 72.8295, "kind": "locality", "tags": ["bandra", "pali hill", "hill road"]},
    {"id": "bandra-bandstand", "name": "Bandra Bandstand Promenade", "area": "Bandra West, Mumbai 400050", "lat": 19.0427, "lng": 72.8195, "kind": "landmark", "tags": ["bandstand", "bandra"]},
    {"id": "khar-w", "name": "Khar West / Linking Road", "area": "Linking Road, Khar West, Mumbai 400052", "lat": 19.0706, "lng": 72.8339, "kind": "street", "tags": ["khar", "linking road"]},
    {"id": "santacruz-w", "name": "Santacruz West / SV Road", "area": "Santacruz West, Mumbai 400054", "lat": 19.0815, "lng": 72.8398, "kind": "locality", "tags": ["santacruz", "sv road"]},
    {"id": "juhu-beach", "name": "Juhu Beach / Juhu Tara Road", "area": "Juhu, Mumbai 400049", "lat": 19.0988, "lng": 72.8264, "kind": "landmark", "tags": ["juhu", "beach", "jw marriott"]},
    {"id": "kurla-ltt", "name": "Lokmanya Tilak Terminus (Kurla LTT)", "area": "Tilak Nagar, Kurla, Mumbai 400089", "lat": 19.0697, "lng": 72.8915, "kind": "transit", "tags": ["ltt", "kurla", "terminus"]},
    {"id": "chembur", "name": "Chembur Diamond Garden", "area": "Chembur East, Mumbai 400071", "lat": 19.0522, "lng": 72.9005, "kind": "locality", "tags": ["chembur", "monorail"]},
    {"id": "sion", "name": "Sion Circle / Hospital", "area": "Sion, Mumbai 400022", "lat": 19.0402, "lng": 72.8617, "kind": "locality", "tags": ["sion", "hospital"]},
    {"id": "dadar-tt", "name": "Dadar TT Circle / Railway Station", "area": "Dadar East, Mumbai 400014", "lat": 19.0178, "lng": 72.8478, "kind": "transit", "tags": ["dadar", "station", "tt circle"]},
    {"id": "dadar-w", "name": "Dadar Shivaji Park", "area": "Dadar West, Mumbai 400028", "lat": 19.0273, "lng": 72.8384, "kind": "landmark", "tags": ["dadar west", "shivaji park"]},
    {"id": "prabhadevi", "name": "Siddhivinayak Temple, Prabhadevi", "area": "Prabhadevi, Mumbai 400025", "lat": 19.0169, "lng": 72.8304, "kind": "landmark", "tags": ["prabhadevi", "siddhivinayak"]},
    {"id": "lower-parel", "name": "Lower Parel / Phoenix Palladium", "area": "Senapati Bapat Marg, Lower Parel, Mumbai 400013", "lat": 18.9953, "lng": 72.8245, "kind": "landmark", "tags": ["lower parel", "palladium", "high street phoenix"]},
    {"id": "worli-seaface", "name": "Worli Sea Face", "area": "Worli, South Mumbai 400018", "lat": 19.0166, "lng": 72.8152, "kind": "locality", "tags": ["worli", "sea face", "sea link"]},
    {"id": "mahalaxmi", "name": "Mahalaxmi Racecourse / Station", "area": "Mahalaxmi, Mumbai 400034", "lat": 18.9825, "lng": 72.8213, "kind": "landmark", "tags": ["mahalaxmi", "haji ali"]},
    {"id": "mumbai-central", "name": "Mumbai Central Terminus", "area": "Mumbai Central, Mumbai 400008", "lat": 18.9690, "lng": 72.8193, "kind": "transit", "tags": ["mumbai central", "station"]},
    {"id": "marine-drive", "name": "Marine Drive / Chowpatty", "area": "Netaji Subhash Chandra Bose Rd, Mumbai 400020", "lat": 18.9432, "lng": 72.8235, "kind": "landmark", "tags": ["marine drive", "queens necklace"]},
    {"id": "nariman-point", "name": "Nariman Point", "area": "Nariman Point, South Mumbai 400021", "lat": 18.9256, "lng": 72.8242, "kind": "business", "tags": ["nariman point", "ncpa"]},
    {"id": "churchgate", "name": "Churchgate Railway Station", "area": "Churchgate, South Mumbai 400020", "lat": 18.9322, "lng": 72.8264, "kind": "transit", "tags": ["churchgate", "western line"]},
    {"id": "csmt", "name": "CSMT (Chhatrapati Shivaji Maharaj Terminus)", "area": "Fort, South Mumbai 400001", "lat": 18.9398, "lng": 72.8355, "kind": "transit", "tags": ["csmt", "vt", "fort", "terminus"]},
    {"id": "colaba", "name": "Colaba / Gateway of India", "area": "Apollo Bandar, Colaba, Mumbai 400001", "lat": 18.9220, "lng": 72.8347, "kind": "landmark", "tags": ["colaba", "gateway", "taj"]},
    {"id": "mulund-w", "name": "Mulund West / R Mall", "area": "LBS Marg, Mulund West, Mumbai 400080", "lat": 19.1724, "lng": 72.9565, "kind": "locality", "tags": ["mulund", "lbs"]},
    {"id": "thane-viviana", "name": "Thane West / Viviana Mall", "area": "Eastern Express Hwy, Thane West 400606", "lat": 19.2089, "lng": 72.9718, "kind": "landmark", "tags": ["thane", "viviana", "jupiter"]},
    {"id": "vashi", "name": "Vashi Railway Station / Inorbit", "area": "Sector 30A, Vashi, Navi Mumbai 400703", "lat": 19.0645, "lng": 73.0005, "kind": "transit", "tags": ["vashi", "navi mumbai"]},
    {"id": "airoli", "name": "Airoli Mindspace Knowledge Park", "area": "Airoli, Navi Mumbai 400708", "lat": 19.1579, "lng": 72.9935, "kind": "business", "tags": ["airoli", "mindspace", "navi mumbai"]},
    {"id": "seawoods", "name": "Seawoods Grand Central Mall", "area": "Nerul, Navi Mumbai 400706", "lat": 19.0222, "lng": 73.0185, "kind": "landmark", "tags": ["seawoods", "nerul", "navi mumbai"]},
]

AIRPORT_SHORTCUTS = [loc for loc in MUMBAI_LOCATIONS if loc["kind"] == "airport"]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS84 points in kilometers."""
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def sanitize_text(value: str, max_len: int = 180) -> str:
    """Strip HTML tags / control characters from external geocoding outputs."""
    cleaned = re.sub(r"<[^>]*>", "", value or "")
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", cleaned).strip()
    return cleaned[:max_len]


def _score_local_match(loc: dict[str, Any], query_lower: str) -> int:
    name_l = loc["name"].lower()
    area_l = loc["area"].lower()
    tags = " ".join(loc.get("tags", [])).lower()
    if name_l.startswith(query_lower):
        return 100
    if query_lower in name_l:
        return 80
    if query_lower in tags:
        return 65
    if query_lower in area_l:
        return 50
    tokens = [t for t in query_lower.split() if len(t) >= 2]
    if tokens and all(t in f"{name_l} {area_l} {tags}" for t in tokens):
        return 45
    return 0


def discover_nearby_localities(lat: float, lng: float, radius_km: float = 5.0, limit: int = 6) -> list[dict[str, Any]]:
    """Find nearby Mumbai localities with distance and walking estimate."""
    results: list[dict[str, Any]] = []
    for loc in MUMBAI_LOCATIONS:
        dist = haversine_km(lat, lng, loc["lat"], loc["lng"])
        if 0.08 <= dist <= radius_km:
            walk_km = round(dist * 1.18, 2)
            walk_min = max(2, round((walk_km / 4.8) * 60))
            results.append(
                {
                    "id": loc["id"],
                    "name": loc["name"],
                    "area": loc["area"],
                    "lat": loc["lat"],
                    "lng": loc["lng"],
                    "kind": loc["kind"],
                    "match_type": "nearby",
                    "distance_km": round(dist, 2),
                    "walking_distance_m": int(round(walk_km * 1000)),
                    "walking_minutes": walk_min,
                }
            )
    results.sort(key=lambda item: item["distance_km"])
    return results[:limit]


async def _fetch_nominatim_search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    settings = get_settings()
    url = f"{settings.nominatim_base_url.rstrip('/')}/search"
    params = {
        "format": "jsonv2",
        "limit": limit,
        "countrycodes": "in",
        "q": f"{query}, Mumbai, India" if "mumbai" not in query.lower() else query,
        "addressdetails": 1,
    }
    headers = {"User-Agent": settings.nominatim_user_agent, "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(url, params=params, headers=headers)
            if resp.status_code != 200:
                return []
            payload = resp.json()
            if not isinstance(payload, list):
                return []
            parsed: list[dict[str, Any]] = []
            for idx, item in enumerate(payload):
                try:
                    lat = float(item["lat"])
                    lng = float(item["lon"])
                except (KeyError, TypeError, ValueError):
                    continue
                parts = [p.strip() for p in str(item.get("display_name", "")).split(",") if p.strip()]
                name = sanitize_text(", ".join(parts[:2]) or item.get("name") or query, 120)
                area = sanitize_text(", ".join(parts[2:5]) or "Mumbai, Maharashtra", 160)
                parsed.append(
                    {
                        "id": f"nom-{idx}-{abs(hash(name)) % 100000}",
                        "name": name,
                        "area": area,
                        "lat": lat,
                        "lng": lng,
                        "kind": sanitize_text(str(item.get("type") or "place"), 32),
                        "match_type": "exact",
                        "distance_km": None,
                    }
                )
            return parsed
    except Exception:
        return []


async def search_locations(
    query: str,
    anchor_lat: float = 19.1197,
    anchor_lng: float = 72.9051,
    limit: int = 8,
    allow_remote: bool = True,
) -> dict[str, Any]:
    """Unified location search returning exact matches + nearby Mumbai localities."""
    q_clean = sanitize_text(query, 100)
    q_lower = q_clean.lower()
    cache = get_cache()

    if len(q_lower) < 2:
        nearby = discover_nearby_localities(anchor_lat, anchor_lng, radius_km=12.0, limit=limit)
        # Include exact anchor neighborhood if nothing closer
        if not nearby:
            nearby = [{**loc, "match_type": "nearby", "distance_km": round(haversine_km(anchor_lat, anchor_lng, loc["lat"], loc["lng"]), 2)} for loc in MUMBAI_LOCATIONS[:limit]]
        return {"query": q_clean, "results": nearby, "source": "mumbai_index"}

    cache_key = f"loc_search:{q_lower}:{round(anchor_lat, 3)}:{round(anchor_lng, 3)}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    scored = []
    for loc in MUMBAI_LOCATIONS:
        score = _score_local_match(loc, q_lower)
        if score > 0:
            dist = round(haversine_km(anchor_lat, anchor_lng, loc["lat"], loc["lng"]), 2)
            scored.append(
                (
                    score,
                    {
                        "id": loc["id"],
                        "name": loc["name"],
                        "area": loc["area"],
                        "lat": loc["lat"],
                        "lng": loc["lng"],
                        "kind": loc["kind"],
                        "match_type": "exact",
                        "distance_km": dist,
                    },
                )
            )
    scored.sort(key=lambda pair: (-pair[0], pair[1]["distance_km"] or 999))
    exact_results = [pair[1] for pair in scored[:5]]
    seen_names = {r["name"].lower() for r in exact_results}

    source = "mumbai_index"
    if allow_remote and len(exact_results) < 4:
        remote = await _fetch_nominatim_search(q_clean, limit=4)
        for r in remote:
            if r["name"].lower() not in seen_names:
                seen_names.add(r["name"].lower())
                r["distance_km"] = round(haversine_km(anchor_lat, anchor_lng, r["lat"], r["lng"]), 2)
                exact_results.append(r)
                source = "mumbai_index+nominatim"

    nearby_anchor = exact_results[0] if exact_results else {"lat": anchor_lat, "lng": anchor_lng}
    nearby_results = [
        n for n in discover_nearby_localities(nearby_anchor["lat"], nearby_anchor["lng"], radius_km=6.5, limit=5)
        if n["name"].lower() not in seen_names
    ]

    combined = (exact_results[:5] + nearby_results[:4])[:limit]
    response = {"query": q_clean, "results": combined, "source": source}
    cache.set_json(cache_key, response, ttl_seconds=600)
    return response


async def reverse_geocode(lat: float, lng: float, allow_remote: bool = True) -> dict[str, Any]:
    """Reverse-geocode WGS84 coordinates using cache -> Nominatim -> nearest Mumbai landmark fallback."""
    cache = get_cache()
    cache_key = f"rev_geo:{lat:.4f}:{lng:.4f}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    settings = get_settings()
    if allow_remote:
        try:
            url = f"{settings.nominatim_base_url.rstrip('/')}/reverse"
            params = {"format": "jsonv2", "lat": lat, "lon": lng, "zoom": 18, "addressdetails": 1}
            headers = {"User-Agent": settings.nominatim_user_agent, "Accept": "application/json"}
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    addr = data.get("address") or {}
                    building = addr.get("amenity") or addr.get("building") or addr.get("office") or ""
                    road = " ".join(x for x in [addr.get("house_number"), addr.get("road") or addr.get("street")] if x)
                    sub = addr.get("neighbourhood") or addr.get("suburb") or addr.get("quarter") or ""
                    city = addr.get("city") or addr.get("town") or addr.get("state_district") or "Mumbai"
                    primary_parts = [p for p in [building or road, sub] if p]
                    name = sanitize_text(", ".join(dict.fromkeys(primary_parts)) or city, 120)
                    area = sanitize_text(", ".join(x for x in [city, addr.get("state"), addr.get("postcode")] if x) or f"{lat:.4f}, {lng:.4f}", 160)
                    result = {
                        "name": name,
                        "area": area,
                        "lat": lat,
                        "lng": lng,
                        "source": "nominatim",
                        "ok": True,
                    }
                    cache.set_json(cache_key, result, ttl_seconds=3600)
                    return result
        except Exception:
            pass

    # Fallback: closest curated Mumbai landmark within 3.5 km
    nearest = min(
        ((haversine_km(lat, lng, loc["lat"], loc["lng"]), loc) for loc in MUMBAI_LOCATIONS),
        key=lambda x: x[0],
    )
    dist_km, loc = nearest
    if dist_km <= 3.5:
        result = {
            "name": f"Near {loc['name']}" if dist_km > 0.25 else loc["name"],
            "area": loc["area"],
            "lat": lat,
            "lng": lng,
            "source": "mumbai_landmark_fallback",
            "ok": True,
        }
    else:
        result = {
            "name": f"Pinned Location ({lat:.4f}, {lng:.4f})",
            "area": f"{lat:.4f}, {lng:.4f}",
            "lat": lat,
            "lng": lng,
            "source": "coordinates_fallback",
            "ok": False,
        }
    cache.set_json(cache_key, result, ttl_seconds=300)
    return result
