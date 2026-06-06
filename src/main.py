"""
main.py

Academic data analysis project: US Used Car Market.
Fetches vehicle model data from the public NHTSA vPIC API and loads it
into a cleaned pandas DataFrame.

API reference: https://vpic.nhtsa.dot.gov/api/
"""

import requests
import pandas as pd


# Base URL for the NHTSA vPIC (Vehicle Product Information Catalog) API
NHTSA_BASE_URL = "https://vpic.nhtsa.dot.gov/api/vehicles"


def fetch_car_data(make: str, model: str = "") -> pd.DataFrame:
    """
    Fetch vehicle model data for a given make (and optional model) from
    the NHTSA vPIC public API, then return a cleaned pandas DataFrame.

    Args:
        make  (str): Vehicle manufacturer name, e.g. "Toyota" or "Honda".
        model (str): Optional model name to narrow the search. Defaults to
                     an empty string (returns all models for the make).

    Returns:
        pd.DataFrame: Cleaned DataFrame containing the retrieved vehicle
                      records, or an empty DataFrame if the request fails
                      or no data is returned.

    Raises:
        requests.exceptions.RequestException: Propagated on network-level
            failures so the caller can decide how to handle them.
    """
    # Build the endpoint URL; append model segments only when provided
    if model:
        endpoint = (
            f"{NHTSA_BASE_URL}/GetModelsForMakeYear"
            f"/make/{make}/modelYear/2020"
            f"?format=json"
        )
    else:
        endpoint = f"{NHTSA_BASE_URL}/GetModelsForMake/{make}?format=json"

    # --- HTTP request ---
    response = requests.get(endpoint, timeout=10)
    response.raise_for_status()  # Raise HTTPError for 4xx / 5xx status codes

    payload = response.json()

    # The NHTSA API wraps results inside a "Results" key
    results = payload.get("Results", [])

    if not results:
        print(f"[WARNING] No data returned for make='{make}', model='{model}'.")
        return pd.DataFrame()

    # --- Build DataFrame ---
    df = pd.DataFrame(results)

    # --- Basic data cleaning ---
    # 1. Drop columns where every single value is NaN
    df.dropna(axis="columns", how="all", inplace=True)

    # 2. Drop rows where every single value is NaN
    df.dropna(axis="index", how="all", inplace=True)

    # 3. Strip leading/trailing whitespace from string columns
    str_columns = df.select_dtypes(include=["object", "str"]).columns
    df[str_columns] = df[str_columns].apply(lambda col: col.str.strip())

    # 4. Reset the index after dropping rows so it is contiguous
    df.reset_index(drop=True, inplace=True)

    return df


if __name__ == "__main__":
    # --- Smoke test: fetch data for "Honda" ---
    test_make = "Honda"
    test_model = ""  # Leave empty to retrieve all models for the make

    print(f"Fetching NHTSA vehicle data for make='{test_make}' ...")
    car_df = fetch_car_data(make=test_make, model=test_model)

    if car_df.empty:
        # Fallback: try "Ford" if Honda yields no results in the NHTSA database
        print("No results for Honda. Falling back to 'Ford' ...")
        test_make = "Ford"
        car_df = fetch_car_data(make=test_make, model=test_model)

    if not car_df.empty:
        print(f"\nDataFrame shape: {car_df.shape}")
        print(f"Columns: {list(car_df.columns)}\n")
        print("First 5 rows:")
        print(car_df.head())
    else:
        print("Could not retrieve data for either make.")