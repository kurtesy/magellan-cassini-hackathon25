import json
from geopy.distance import great_circle
import pandas as pd
from scipy.spatial import cKDTree
import vertexai
from vertexai.generative_models import GenerativeModel

vertexai.init(project="dh-central-sf-tech-dev-8113", location="us-central1")

def get_destination_category(destination_name: str) -> str:
    """Gets the travel category for a given destination using Vertex AI."""
    model = GenerativeModel(model_name="gemini-2.5-flash")
    prompt = f"""
    Based on the destination name, choose the best category from ["adventure", "relaxation", "culture", "photography", "wellness", "learning"].
    Return only the category name.
    Destination: {destination_name}
    """
    return model.generate_content(prompt).text.strip().lower()

def generate_travel_candidates_from_berlin():
    """
    Generates a list of travel destinations from Berlin with distance
    and carbon footprint estimations for different modes of transport.
    """
    # Coordinates for Berlin
    berlin_coords = (52.52, 13.40)

    # Carbon footprint estimates (grams of CO2e per passenger-km)
    carbon_factors = {
        "flight": 250,  # Average for short to long-haul
        "train": 35,   # Average for national rail
        "car": 170,    # Single occupant, average petrol car
    }

    try:
        # Load global destinations from the JSON file
        with open("dataset/global_destinations.json", "r") as f:
            destinations = json.load(f)

        # Load eco index data
        with open("dataset/eco_index_dataset.json", "r") as f:
            eco_data = json.load(f)
        eco_df = pd.DataFrame(eco_data)

        # Prepare a KD-tree for fast nearest-neighbor lookup of eco_index
        eco_coords = eco_df[['latitude', 'longitude']].to_numpy()
        eco_tree = cKDTree(eco_coords)

        travel_candidates = []

        for dest in destinations:
            dest_coords = (dest.get("LATITUDE"), dest.get("LONGITUDE"))
            dest_name = dest.get("NAME")

            if not all(dest_coords) or not dest_name:
                continue

            # Calculate distance from Berlin
            try:
                distance_km = great_circle(berlin_coords, dest_coords).kilometers
            except ValueError:
                # Handle invalid coordinates
                continue

            # Calculate carbon footprint for each mode
            footprints = {
                mode: (factor * distance_km) / 1000  # Convert to kg
                for mode, factor in carbon_factors.items()
            }

            # Find the nearest eco_index
            _, idx = eco_tree.query(dest_coords, k=1)
            eco_index = eco_df.iloc[idx]['eco_index']

            # Get destination category
            category = get_destination_category(dest_name)

            travel_candidates.append(
                {
                    "destination": dest_name,
                    "country": dest.get("ADM0NAME"),
                    "distance_km": round(distance_km, 2),
                    "carbon_footprint_kg": {
                        "flight": round(footprints["flight"], 2),
                        "train": round(footprints["train"], 2),
                        "car": round(footprints["car"], 2),
                    },
                    "eco_index": round(eco_index, 2),
                    "category": category,
                }
            )

        # Sort candidates by distance
        sorted_candidates = sorted(travel_candidates, key=lambda x: x["distance_km"])

        return pd.DataFrame(sorted_candidates)

    except FileNotFoundError:
        print("Error: 'dataset/global_destinations.json' not found.")
        return pd.DataFrame()


if __name__ == "__main__":
    candidates_df = generate_travel_candidates_from_berlin()
    if not candidates_df.empty:
        print("Generated travel candidates from Berlin:")
        # Save to JSON
        candidates_df.to_json("dataset/travel_candidates_from_berlin.json", orient="records", indent=4)
        print("Saved results to 'dataset/travel_candidates_from_berlin.json'")
