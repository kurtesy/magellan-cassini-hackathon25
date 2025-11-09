import json
import pandas as pd
from sklearn.preprocessing import MinMaxScaler

"""
Sample data point from Copernicus dataset:
{
    "latitude": 90,
    "longitude": 357.4,
    "number": 0,
    "surface": 0,
    "aod550": 0.0593323298,
    "tcco": 0.0009513113,
    "tcno2": 0.0000025643,
    "gtco3": 0.0064867525,
    "tcso2": 0.0000075038,
    "pm10": 5e-10
  }
"""

pollutant_vars_mapping = {
    "tcco": "carbon_monoxide",
    "pm10": "pm2p5_concentration",
    "tcno2": "no2_surface",
    "aod550": "total_aerosol_optical_depth_550nm",
}


variables = list(pollutant_vars_mapping.values())

scaler = MinMaxScaler()
# Load Copernicus data :
df = pd.read_json("dataset/cams-global-atmospheric-composition-forecasts.json")
df = df.rename(columns=pollutant_vars_mapping)

# Normalize pollutant values
normed = pd.DataFrame(scaler.fit_transform(df[variables]), columns=variables)

# Invert “bad” pollutants (so low = good)
eco_index = (
    (1 - normed['carbon_monoxide']) * 0.4 +
    (1 - normed['pm2p5_concentration']) * 0.3 +
    (1 - normed['no2_surface']) * 0.2 +
    (1 - normed['total_aerosol_optical_depth_550nm']) * 0.1
)

df['eco_index'] = eco_index * 10  # scale 0–10
print(df.head())

# Match to cities from global_destinations.json
with open("dataset/global_destinations.json") as f:
    destinations = json.load(f)

dest_df = pd.DataFrame(destinations)
print(dest_df.head())

# Create a lookup dictionary with coordinates rounded to 1 decimal place
city_lookup = {
    (round(lat, 1), round(lon, 1)): name
    for lat, lon, name in zip(dest_df['LATITUDE'], dest_df['LONGITUDE'], dest_df['NAME'])
}

def get_city_from_lookup(lat, lon):
    return city_lookup.get((round(lat, 1), round(lon, 1)))

df['city'] = [get_city_from_lookup(lat, lon) for lat, lon in zip(df['latitude'], df['longitude'])]

# Save consolidated data set :
df.to_csv("dataset/eco_index_dataset.csv", index=False)
df.to_json("dataset/eco_index_dataset.json", index=False, orient="records")