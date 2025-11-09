import json
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS
from recommendation import get_travel_recommendations, process_location_history

app = Flask(__name__)
CORS(app)


@app.route("/analyze", methods=["POST"])
def analyze_location_data():
    data = request.get_json()
    if not data or "file_path" not in data:
        return jsonify({"error": "Missing 'file_path' in request body"}), 400

    file_path = data["file_path"]

    try:
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Location history file not found at {file_path}")

        final_pois = process_location_history(file_path)

        if not final_pois:
            return jsonify({"message": "No significant travel or leisure POIs were identified based on the provided criteria."})

        return jsonify({"poi_count": len(final_pois), "pois": final_pois})

    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except json.JSONDecodeError:
        return jsonify({"error": f"Invalid JSON file at {file_path}. Please provide a valid Semantic Location History file."}), 400
    except Exception as e:
        return jsonify({"error": f"An unexpected error occurred: {e}"}), 500


@app.route("/recommend", methods=["POST"])
def recommend_destinations():
    """
    Analyzes location history and provides travel recommendations using Vertex AI.
    """
    data = request.get_json()
    if not data or "file_path" not in data:
        return jsonify({"error": "Missing 'file_path' in request body"}), 400

    file_path = data["file_path"]

    try:
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Location history file not found at {file_path}")

        # First, process the location history to get POIs
        pois = process_location_history(file_path)

        # Then, get recommendations based on these POIs
        recommendations = get_travel_recommendations(pois)

        return jsonify({"recommendations": recommendations})

    except Exception as e:
        return jsonify({"error": f"An unexpected error occurred: {e}"}), 500


@app.route("/travel_candidates", methods=["GET"])
def get_travel_candidates():
    """
    Returns travel candidates from Berlin from the generated JSON file.
    """
    file_path = "dataset/merged_travel_candidates.json"
    try:
        with open(file_path, "r") as f:
            candidates = json.load(f)
        return jsonify(candidates)
    except FileNotFoundError:
        return jsonify({"error": f"File not found: {file_path}"}), 404
    except json.JSONDecodeError:
        return jsonify({"error": f"Could not decode JSON from {file_path}"}), 500


if __name__ == "__main__":
    app.run(debug=True)