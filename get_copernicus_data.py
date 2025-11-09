import cdsapi
import xarray as xr

GH_VARS = ["carbon_dioxide", "carbon_monoxide", "methane", "total_column_carbon_monoxide"]
POLLUTANT_VARS = ["particulate_matter_10um", "no2_surface", "o3_surface", 'total_aerosol_optical_depth_550nm', 'pm2p5_concentration', 'pm10_concentration',
                  "total_column_carbon_monoxide",
        "total_column_nitrogen_dioxide",
        "total_column_ozone",
        "total_column_sulphur_dioxide",
        "methane"]
VARIABLES = POLLUTANT_VARS + GH_VARS


def convert_grib_to_json(grib_file: str, json_file: str):
    """
    Reads a GRIB file, converts its content to a JSON-serializable
    dictionary, and writes it to a JSON file.

    Args:
        grib_file: Path to the input GRIB file.
        json_file: Path for the output JSON file.
    """
    try:
        # Open the GRIB file using xarray and the cfgrib engine
        print(f"Reading GRIB file: {grib_file}...")
        dataset = xr.open_dataset(grib_file, engine="cfgrib")

        # Convert the xarray Dataset to a dictionary.
        dataframe = dataset.to_dataframe()

        # Reduce data size by aggregating lat/lon into brackets
        adf = aggregate_by_lat_long(dataframe, bracket_size=5)
        print(adf.head())
        
        # Write the dictionary to a JSON file
        print(f"Writing data to JSON file: {json_file}...")
        adf.to_json(json_file, orient="records")

        print("Conversion successful!")

    except FileNotFoundError:
        print(f"Error: The file '{grib_file}' was not found. Please run get_copernicus_data.py first.")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")


def get_copernicus_data(file_name: str, dataset: str = "cams-global-greenhouse-gas-forecasts", _date: str = "2025-11-08/2025-11-08", vars: list = GH_VARS,
                        area: list = [90, -180, -90, 180]):
    request = {
        "date": [_date],
        "time": ["00:00"],
        "leadtime_hour": ["120"],
        "type": ["forecast"],
        "data_format": "grib",
        "variable": vars,
        "level": ["0"],
    }

    client = cdsapi.Client()
    result = client.retrieve(dataset, request).download(file_name)
    print(result)
    
def aggregate_by_lat_long(df, bracket_size=5):
    """
    Aggregates the dataframe by grouping latitude and longitude into brackets.

    Args:
        df: Input dataframe with MultiIndex (latitude, longitude).
        bracket_size: Size of the bracket for grouping lat/lon.

    Returns:
        Aggregated dataframe.
    """
    # Reset index to access latitude and longitude as columns
    df_reset = df.reset_index()
    # Create bracketed lat/lon columns
    df_reset['lat_bracket'] = (df_reset['latitude'] // bracket_size) * bracket_size
    df_reset['lon_bracket'] = (df_reset['longitude'] // bracket_size) * bracket_size
    # Group by bracketed lat/lon and aggregate (mean)
    agg_df = df_reset.groupby(['lat_bracket', 'lon_bracket']).mean(numeric_only=True)
    return agg_df


if __name__ == "__main__":
    # dataset = "cams-global-greenhouse-gas-forecasts"
    dataset = "cams-global-atmospheric-composition-forecasts"

    file_name = f"{dataset}.grib"
    get_copernicus_data(file_name=file_name, dataset=dataset, _date="2025-11-08/2025-11-08", vars=POLLUTANT_VARS)

    output_file = f"dataset/{dataset}.json"
    convert_grib_to_json(file_name, output_file)