import json
from pathlib import Path
from collections import defaultdict
import vertexai
from vertexai.generative_models import GenerativeModel

import pandas as pd
from geopy.distance import great_circle
from geopy.geocoders import Nominatim
from generate_candidates import get_global_destinations


# --- Configuration Thresholds ---
MIN_DURATION_MS = 3600000  # 1 hour
MIN_VISIT_CONFIDENCE = 0.70  # 70%
TRAVEL_DISTANCE_KM = 100  # 100 km from home
LOCAL_MAX_VISITS = 10  # Max visits for a place to be "local leisure"

# Initialize the geolocator
geolocator = Nominatim(user_agent="poi_analyzer")

# Initialize Vertex AI
vertexai.init(project="magellan-models", location="us-central1")


def get_place_details(coordinates: dict) -> dict:
    """
    Enriches POI data by reverse geocoding coordinates to find place categories.

    Args:
        coordinates: A dictionary with "lat" and "lon" keys.

    Returns:
        A dictionary with inferred details like name, address, and categories.
    """
    try:
        location = geolocator.reverse(
            (coordinates["lat"], coordinates["lon"]), exactly_one=True, timeout=10
        )
        address = location.raw.get("address", {})
        name = location.address
        categories = [] 

        # Infer categories from address components
        poi_type = address.get("railway") or address.get("amenity") or address.get("shop") or address.get("tourism") or address.get("leisure")
        if poi_type:
            categories.append(poi_type)
            # A more specific name might be available in one of these tags
            name = address.get(poi_type, name)
        if "park" in address or "forest" in address or "nature_reserve" in address:
            categories.append("nature")

        return {
            "name": name,
            "address": location.address,
            "categories": categories,
            "city": address.get("city") or address.get("town") or address.get("village"),
            "region": address.get("state") or address.get("region"),
        }
    except Exception:
        return {"name": "Unknown", "address": "N/A", "categories": ["unknown"], "city": None, "region": None}


def process_location_history(file_path: str) -> list:
    """
    Processes Google Semantic Location History to extract travel and leisure POIs.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        history = json.load(f)

    # 1. Ingest and Parse Data
    visit_data = [
        obj for obj in history.get("semanticSegments", [])
        if "visit" in obj
    ]

    if not visit_data:
        return []
            
    all_visits = visit_data

    # 2. Identify & Filter Routine Locations (Home & Work)
    home_candidates = defaultdict(int)
    work_candidates = defaultdict(int)
    
    df = pd.DataFrame([
        {
            'placeId': v.get('visit', {}).get('topCandidate', {}).get('placeId'),
            'startTimestamp': v.get('startTime'),
            'latLng': v.get('visit', {}).get('topCandidate', {}).get('placeLocation', {}).get('latLng'),
            'topCandidate': v.get('visit', {}).get('topCandidate', {}),
            'startTime': v.get('startTime'),
            'endTime': v.get('endTime'),
        }
        for v in all_visits
    ])
    df['startTimestamp'] = pd.to_datetime(df['startTimestamp'], format='ISO8601', errors='coerce', utc=True)
    df['year'] = pd.to_datetime(df['startTimestamp']).dt.year
    df['month'] = pd.to_datetime(df['startTimestamp']).dt.month
    df['day'] = pd.to_datetime(df['startTimestamp']).dt.day
    
    df = df.dropna(subset=['placeId', 'startTimestamp', 'latLng'])
    df = df[df["year"] >= 2025]
    
    primary_locations = {}
    all_visits = df.to_dict(orient='records')
    import pdb; pdb.set_trace()
    for visit in all_visits:
        top_candidate = visit.get("topCandidate", {})
        pid = top_candidate.get("placeId")
        if pid and "home" not in primary_locations and 'placeLocation' in top_candidate:
            lat, lon = map(lambda x: float(x[:-1]), top_candidate['placeLocation']['latLng'].split(','))
            primary_locations["home"] = {
                "lat": lat,
                "lon": lon,
            }
        if len(primary_locations) == 1: # Found home, can break early
            break

    # 3. Extract & Aggregate Significant Visits
    potential_pois = {}
    for visit in all_visits:
        visit_data = visit.get("visit")
        if not visit_data:
            continue

        top_candidate = visit_data.get("topCandidate", {})
        pid = top_candidate.get("placeId")
        start_time_str = visit.get("startTime")
        end_time_str = visit.get("endTime")

        if not all([pid, start_time_str, end_time_str]):
            continue

        start_dt = pd.to_datetime(start_time_str)
        end_dt = pd.to_datetime(end_time_str)
        visit_duration = (end_dt - start_dt).total_seconds() * 1000


        # Filter 2: Is it a significant visit?
        if visit_duration < MIN_DURATION_MS:
            continue

        # Filter 3: Is Google confident about this visit?
        if visit_data.get("probability", 0) < MIN_VISIT_CONFIDENCE:
            continue

        # --- This is a Potential POI ---
        if pid not in potential_pois:
            lat, lon = map(lambda x: float(x[:-1]), top_candidate['placeLocation']['latLng'].split(','))
            place_details = get_place_details({"lat": lat, "lon": lon})

            potential_pois[pid] = {
                "name": place_details["name"],
                "placeId": pid,
                "address": place_details["address"],
                "coordinates": {
                    "lat": lat,
                    "lon": lon,
                },
                "categories": [],  # To be filled in Step 4
                "visit_count": 1,
                "total_duration_ms": visit_duration,
            }
        else:
            potential_pois[pid]["visit_count"] += 1
            potential_pois[pid]["total_duration_ms"] += visit_duration

    # 4. Enrich & Categorize POIs (Using placeholder)
    for pid, data in potential_pois.items():
        data["categories"] = get_place_details(data["coordinates"])

    # 5. Final POI List Generation (Filter for "Travel")
    final_poi_list = []
    home_coords = (
        (primary_locations["home"]["lat"], primary_locations["home"]["lon"])
        if "home" in primary_locations
        else None
    )

    if not home_coords: # If home is not identified, cannot filter by distance. Return all potential POIs.
        return list(potential_pois.values())

    for pid, data in potential_pois.items():
        poi_coords = (data["coordinates"]["lat"], data["coordinates"]["lon"])
        distance_from_home = great_circle(home_coords, poi_coords).kilometers

        # Rule 1: It's far away, so it's a "travel" POI.
        if distance_from_home > TRAVEL_DISTANCE_KM:
            final_poi_list.append(data)
        # Rule 2: It's local, but visited infrequently (local exploration).
        elif data["visit_count"] <= LOCAL_MAX_VISITS:
            final_poi_list.append(data)

    print(f"Identified {len(final_poi_list)} travel/leisure POIs from location history.")
    return final_poi_list


def get_travel_recommendations(pois: list) -> list:
    """
    Generates travel recommendations based on past points of interest using Vertex AI.

    Args:
        pois: A list of dictionaries, where each dictionary is a POI.

    Returns:
        A list of recommended destinations.
    """
    if not pois:
        return []

    # Create a summary of user's travel history for the prompt
    visited_cities = set()
    visited_categories = defaultdict(int)
    for poi in pois:
        if poi.get("city"):
            visited_cities.add(poi["city"])
        if poi.get("categories"):
            for category in poi["categories"].get("categories", []):
                visited_categories[category] += 1

    # Generate candidate destinations
    candidate_destinations = json.loads(get_global_destinations())
    candidate_names = [dest.get("NAME") for dest in candidate_destinations if dest.get("NAME")]

    prompt = f"""
    Based on the user's travel history, recommend 10 new travel destinations.
    The user has visited cities like: {', '.join(list(visited_cities)[:5])}.
    The user has shown interest in categories like: {', '.join(list(visited_categories.keys())[:5])}.
    Here is a list of candidate destinations to consider: {', '.join(candidate_names[:100])}

    Return a JSON object with a key "recommendations" which is a list of 10 destination names.
    Example: {{"recommendations": ["Paris", "Tokyo", "New York"]}}
    """

    model = GenerativeModel(model_name="gemini-1.0-pro-001")
    response = model.generate_content(prompt)

    try:
        # Assuming the model returns a JSON string as requested
        recommendations = json.loads(response.text)
        return recommendations.get("recommendations", [])
    except (json.JSONDecodeError, AttributeError):
        # Fallback if the model doesn't return valid JSON
        # Basic parsing of the text response
        return [line.strip() for line in response.text.split('\n') if line.strip()]