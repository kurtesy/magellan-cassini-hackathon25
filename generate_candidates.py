import geopandas as gpd
import requests
import io
import json


def get_global_destinations() -> str:
    """
    Generates a list of major cities and tourist spots globally.

    Returns:
        A JSON string with a list of cities and their details.
    """
    try:
        # URL for the Natural Earth populated places dataset (110m scale)
        url = "https://naturalearth.s3.amazonaws.com/110m_cultural/ne_110m_populated_places.zip"

        # Set a user-agent to avoid HTTP 406 error
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36"
        }

        # Download the file using requests
        response = requests.get(url, headers=headers)
        response.raise_for_status()  # Raise an exception for bad status codes

        # Read the file content into geopandas
        cities = gpd.read_file(io.BytesIO(response.content))

        # Columns to keep, matching user request
        # Note: Natural Earth uses uppercase column names.
        columns_to_keep = [
            "LATITUDE",
            "LONGITUDE",
            "NAME",
            "MEGANAME",
            "ADM0NAME",
            "ADM1NAME",
            "SOV0NAME",
            "SCALERANK",
        ]

        # Filter for existing columns to avoid errors
        existing_columns = [col for col in columns_to_keep if col in cities.columns]
        cities_filtered = cities[existing_columns]

        # Sort by importance (lower SCALERANK is more important)
        if "SCALERANK" in cities_filtered.columns:
            cities_filtered = cities_filtered.sort_values(by="SCALERANK")

        # Convert to JSON
        return cities_filtered.to_json(orient="records")

    except Exception as e:
        print(f"An error occurred while fetching global destinations: {e}")
        return "[]"


if __name__ == "__main__":
    # Example: Generate a list of global candidate cities/tourist spots
    destinations_json_str = get_global_destinations()
    destinations = json.loads(destinations_json_str)

    if destinations:
        print("Generated JSON data for global destinations:")
        # Print formatted JSON
        with open("dataset/global_destinations.json", "w") as f:
            f.write(json.dumps(destinations, indent=2))
