"""
main.py

Academic data analysis project: US Used Car Market.

Provides two public functions:
  - fetch_car_data()       : retrieves vehicle model records from the NHTSA API.
  - simulate_market_data() : generates synthetic used-car listings from a
                             models DataFrame using NumPy-based economic logic.

API reference: https://vpic.nhtsa.dot.gov/api/
"""

import numpy as np
import pandas as pd
import requests


# ---------------------------------------------------------------------------
# Constants – NHTSA API
# ---------------------------------------------------------------------------

# Base URL for the NHTSA vPIC (Vehicle Product Information Catalog) API
NHTSA_BASE_URL = "https://vpic.nhtsa.dot.gov/api/vehicles"


# ---------------------------------------------------------------------------
# Constants – market simulation
# ---------------------------------------------------------------------------

# Listing year range (inclusive)
YEAR_MIN: int = 2010
YEAR_MAX: int = 2025

# Reference point: the "current" year used to compute vehicle age
REFERENCE_YEAR: int = 2026

# Average kilometres driven per year and its standard deviation
AVG_ANNUAL_KM: float = 18_000.0
STD_ANNUAL_KM: float = 4_500.0

# Annual depreciation rate applied exponentially: price × (1 - rate)^age
DEPRECIATION_RATE: float = 0.16

# Relative price noise: ± this fraction of the depreciated value (σ)
PRICE_NOISE_SIGMA: float = 0.08

# Mileage noise added on top of age-based mileage (km, σ)
MILEAGE_NOISE_SIGMA: float = 5_000.0

# Realistic floor / ceiling values after clipping
MILEAGE_MIN_KM: float = 500.0
MILEAGE_MAX_KM: float = 400_000.0
PRICE_MIN_USD: float = 1_500.0
PRICE_MAX_USD: float = 350_000.0

# Base new-car MSRP (USD) per make – drives the price distribution.
# Makes absent from this mapping fall back to PRICE_DEFAULT_BASE.
PRICE_DEFAULT_BASE: float = 32_000.0
MAKE_BASE_PRICES: dict[str, float] = {
    "Acura":        45_000,
    "Alfa Romeo":   48_000,
    "Aston Martin": 185_000,
    "Audi":         60_000,
    "Bentley":      230_000,
    "BMW":          65_000,
    "Buick":        38_000,
    "Cadillac":     58_000,
    "Chevrolet":    36_000,
    "Chrysler":     34_000,
    "Dodge":        38_000,
    "Ferrari":      280_000,
    "Fiat":         24_000,
    "Ford":         38_000,
    "GMC":          45_000,
    "Honda":        32_000,
    "Hyundai":      29_000,
    "Infiniti":     52_000,
    "Jaguar":       75_000,
    "Jeep":         42_000,
    "Kia":          27_000,
    "Lamborghini":  260_000,
    "Land Rover":   90_000,
    "Lexus":        58_000,
    "Lincoln":      55_000,
    "Maserati":     115_000,
    "Mazda":        30_000,
    "McLaren":      220_000,
    "Mercedes-Benz": 75_000,
    "Mini":         36_000,
    "Mitsubishi":   26_000,
    "Nissan":       30_000,
    "Porsche":      100_000,
    "Ram":          45_000,
    "Rolls-Royce":  340_000,
    "Subaru":       30_000,
    "Tesla":        55_000,
    "Toyota":       34_000,
    "Volkswagen":   35_000,
    "Volvo":        50_000,
    # Non-US makes occasionally present in the NHTSA database
    "Skoda":        28_000,
    "Dacia":        18_000,
}


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def fetch_car_data(make: str, model: str = "") -> pd.DataFrame:
    """
    Fetch vehicle model data for a given make (and optional model) from
    the NHTSA vPIC public API, then return a cleaned pandas DataFrame.

    Args:
        make  (str): Vehicle manufacturer name, e.g. "Toyota" or "Skoda".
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
    # Build the endpoint; append the model segment only when provided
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
    response.raise_for_status()  # Raise HTTPError on 4xx / 5xx responses

    payload = response.json()

    # NHTSA wraps its payload inside a "Results" list
    results = payload.get("Results", [])

    if not results:
        print(f"[WARNING] No data returned for make='{make}', model='{model}'.")
        return pd.DataFrame()

    # --- Build DataFrame ---
    df = pd.DataFrame(results)

    # --- Basic data cleaning ---
    # 1. Drop columns where every value is NaN
    df.dropna(axis="columns", how="all", inplace=True)

    # 2. Drop rows where every value is NaN
    df.dropna(axis="index", how="all", inplace=True)

    # 3. Strip leading/trailing whitespace from all string columns
    str_columns = df.select_dtypes(include=["object", "str"]).columns
    df[str_columns] = df[str_columns].apply(lambda col: col.str.strip())

    # 4. Reset index to keep it contiguous after row drops
    df.reset_index(drop=True, inplace=True)

    return df


def simulate_market_data(
    models_df: pd.DataFrame,
    num_listings: int = 500,
    seed: int | None = None,
) -> pd.DataFrame:
    """
    Generate a synthetic used-car market dataset from a validated models
    DataFrame, using NumPy-based economic and statistical modelling.

    Economic logic
    --------------
    Vehicle age is the primary driver of both mileage and price:

    * **Mileage** grows linearly with age, scaled by a per-car annual
      kilometre draw.  Independent Gaussian noise is layered on top to
      model irregular usage patterns (e.g., low-mileage collectors vs.
      high-mileage fleet vehicles).

    * **Price** follows an exponential depreciation curve anchored to the
      make's approximate new-car MSRP.  Multiplicative Gaussian noise
      simulates market variance (condition, trim level, regional demand).

    Both outputs are clipped to physically and economically plausible bounds
    and rounded to integers for realism.

    Args:
        models_df    (pd.DataFrame): A non-empty DataFrame as returned by
                                     ``fetch_car_data()``.  Must contain at
                                     least the columns ``Make_Name`` and
                                     ``Model_Name``.
        num_listings (int):          Number of synthetic listings to generate.
                                     Defaults to 500.
        seed         (int | None):   NumPy random seed for reproducibility.
                                     Pass ``None`` (default) for a random run.

    Returns:
        pd.DataFrame: A DataFrame with ``num_listings`` rows and the columns:
                      ``Make_ID``, ``Make_Name``, ``Model_ID``, ``Model_Name``,
                      ``Year``, ``Mileage_km``, ``Price_USD``.

    Raises:
        ValueError: If ``models_df`` is empty or missing required columns.
    """
    # --- Input validation ---
    required_columns = {"Make_Name", "Model_Name"}
    if models_df.empty:
        raise ValueError("models_df must not be empty.")
    missing = required_columns - set(models_df.columns)
    if missing:
        raise ValueError(
            f"models_df is missing required column(s): {missing}"
        )
    if num_listings < 1:
        raise ValueError("num_listings must be a positive integer.")

    # Initialise the NumPy random generator (isolated from the global state)
    rng = np.random.default_rng(seed)

    # ------------------------------------------------------------------ #
    # 1. Sample model rows (with replacement) to form the listing base
    # ------------------------------------------------------------------ #
    sample_indices = rng.integers(
        low=0,
        high=len(models_df),
        size=num_listings,
    )
    listings = models_df.iloc[sample_indices].reset_index(drop=True)

    # ------------------------------------------------------------------ #
    # 2. Generate model years (uniform distribution across the range)
    # ------------------------------------------------------------------ #
    years: np.ndarray = rng.integers(
        low=YEAR_MIN,
        high=YEAR_MAX + 1,   # Upper bound is exclusive in NumPy
        size=num_listings,
    )

    # Vehicle age in full years relative to the reference year
    ages: np.ndarray = REFERENCE_YEAR - years  # shape: (num_listings,)

    # ------------------------------------------------------------------ #
    # 3. Generate mileage (age-driven linear model + Gaussian noise)
    # ------------------------------------------------------------------ #
    # Draw a unique annual-km rate for each vehicle to capture driver variance
    annual_km: np.ndarray = rng.normal(
        loc=AVG_ANNUAL_KM,
        scale=STD_ANNUAL_KM,
        size=num_listings,
    )

    # Age-proportional base mileage
    base_mileage: np.ndarray = ages * np.abs(annual_km)

    # Additional independent noise (e.g., odometer rounding, partial years)
    mileage_noise: np.ndarray = rng.normal(
        loc=0.0,
        scale=MILEAGE_NOISE_SIGMA,
        size=num_listings,
    )

    mileage_km: np.ndarray = np.clip(
        base_mileage + mileage_noise,
        MILEAGE_MIN_KM,
        MILEAGE_MAX_KM,
    ).round().astype(int)

    # ------------------------------------------------------------------ #
    # 4. Generate prices (exponential depreciation + multiplicative noise)
    # ------------------------------------------------------------------ #
    # Vectorised look-up of the base MSRP for each sampled make
    make_names: pd.Series = listings["Make_Name"]
    base_prices: np.ndarray = np.array(
        [
            MAKE_BASE_PRICES.get(name, PRICE_DEFAULT_BASE)
            for name in make_names
        ],
        dtype=float,
    )

    # Exponential depreciation: value_retained = (1 - rate)^age
    retention_factors: np.ndarray = np.power(
        1.0 - DEPRECIATION_RATE,
        ages.astype(float),
    )
    depreciated_prices: np.ndarray = base_prices * retention_factors

    # Multiplicative noise: price × (1 + ε), ε ~ N(0, σ)
    # Using multiplicative rather than additive noise preserves proportional
    # variance across cheap and expensive models
    price_noise: np.ndarray = rng.normal(
        loc=0.0,
        scale=PRICE_NOISE_SIGMA,
        size=num_listings,
    )
    final_prices: np.ndarray = np.clip(
        depreciated_prices * (1.0 + price_noise),
        PRICE_MIN_USD,
        PRICE_MAX_USD,
    ).round().astype(int)

    # ------------------------------------------------------------------ #
    # 5. Assemble the output DataFrame
    # ------------------------------------------------------------------ #
    listings = listings.copy()  # Avoid SettingWithCopyWarning
    listings["Year"] = years
    listings["Mileage_km"] = mileage_km
    listings["Price_USD"] = final_prices

    # Reorder so identifier columns come first
    output_columns = [
        "Make_ID", "Make_Name", "Model_ID", "Model_Name",
        "Year", "Mileage_km", "Price_USD",
    ]
    # Keep only columns that are actually present (Make_ID / Model_ID may be
    # absent on some API responses)
    output_columns = [c for c in output_columns if c in listings.columns]

    return listings[output_columns].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Entry-point smoke tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # ── Step 1: fetch real model data ────────────────────────────────────
    test_make = "Toyota"

    print(f"[1/2] Fetching NHTSA vehicle data for make='{test_make}' …")
    car_df = fetch_car_data(make=test_make)

    if car_df.empty:
        # Fallback for makes not present in the NHTSA database
        print("      No results found. Falling back to 'Ford' …")
        test_make = "Ford"
        car_df = fetch_car_data(make=test_make)

    if car_df.empty:
        print("[ERROR] Could not retrieve model data. Aborting.")
        raise SystemExit(1)

    print(f"      ✓ Retrieved {len(car_df)} model(s) for '{test_make}'.")
    print(f"      Columns : {list(car_df.columns)}")
    print(f"      Head(3) :\n{car_df.head(3)}\n")

    # ── Step 2: generate synthetic listings ──────────────────────────────
    num_sim = 500
    print(f"[2/2] Simulating {num_sim} used-car listings …")

    market_df = simulate_market_data(
        models_df=car_df,
        num_listings=num_sim,
        seed=42,          # Fixed seed for reproducible output during testing
    )

    print(f"      ✓ Generated {len(market_df)} listing(s).")
    print(f"      Columns : {list(market_df.columns)}")
    print(f"\n      First 5 rows:\n{market_df.head()}\n")

    # Basic sanity check on the simulated distributions
    print("      Descriptive statistics (numeric columns):")
    print(market_df[["Year", "Mileage_km", "Price_USD"]].describe().round(1))