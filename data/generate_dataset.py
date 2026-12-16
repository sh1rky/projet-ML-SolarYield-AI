from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
LATITUDE_DEG = 48.85
RATED_CAPACITY_KW = 5.0
CLEAR_SKY_IRRADIANCE = 1100.0
TEMPERATURE_COEFFICIENT = -0.0045
SYSTEM_EFFICIENCY = 0.97
SAMPLE_SIZE = 2000
OUTPUT_PATH = Path(__file__).resolve().with_name("solar_power_data.csv")

FEATURE_COLUMNS = [
    "solar_irradiation",
    "ambient_temperature",
    "module_temperature",
    "humidity",
    "hour_of_day",
]
TARGET_COLUMN = "power_output_kw"
COLUMNS = FEATURE_COLUMNS + [TARGET_COLUMN]


def build_hourly_year(seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    timestamps = pd.date_range("2025-01-01", "2025-12-31", freq="h")
    day_of_year = (timestamps - timestamps[0]).days.to_numpy() + 1
    hour = timestamps.hour.to_numpy()
    solar_hour = hour + 0.5

    latitude = np.deg2rad(LATITUDE_DEG)
    declination = np.deg2rad(23.45) * np.sin(
        2.0 * np.pi * (284.0 + day_of_year) / 365.0
    )
    hour_angle = np.deg2rad(15.0 * (solar_hour - 12.0))
    sin_elevation = (
        np.sin(latitude) * np.sin(declination)
        + np.cos(latitude) * np.cos(declination) * np.cos(hour_angle)
    )
    daylight = sin_elevation > 0
    clear_sky = CLEAR_SKY_IRRADIANCE * np.power(
        np.maximum(sin_elevation, 0.0), 1.15
    )

    daily_cloud = rng.beta(2.0, 5.0, size=365)[day_of_year - 1]
    cloud_phase = rng.uniform(0.0, 2.0 * np.pi, size=365)[day_of_year - 1]
    cloud_cover = np.clip(
        daily_cloud
        + 0.10 * np.sin(2.0 * np.pi * solar_hour / 24.0 + cloud_phase)
        + rng.normal(0.0, 0.05, size=len(timestamps)),
        0.0,
        1.0,
    )
    transmission = 1.0 - 0.80 * cloud_cover

    irradiation = clear_sky * transmission + rng.normal(
        0.0, 12.0, size=len(timestamps)
    )
    irradiation = np.where(daylight, np.clip(irradiation, 0.0, 1100.0), 0.0)

    seasonal_temperature = 12.0 + 10.0 * np.sin(
        2.0 * np.pi * (day_of_year - 105.0) / 365.0
    )
    diurnal_temperature = 5.0 * np.sin(
        2.0 * np.pi * (solar_hour - 9.0) / 24.0
    )
    ambient_temperature = np.clip(
        seasonal_temperature
        + diurnal_temperature * (0.7 + 0.3 * transmission)
        + rng.normal(0.0, 1.2, size=len(timestamps)),
        -10.0,
        50.0,
    )

    wind_factor = np.clip(rng.normal(1.0, 0.08, size=len(timestamps)), 0.8, 1.2)
    module_temperature = np.clip(
        ambient_temperature
        + 0.03125 * irradiation * wind_factor
        + rng.normal(0.0, 0.8, size=len(timestamps)),
        -10.0,
        80.0,
    )

    humidity = np.clip(
        72.0
        - 1.1 * (ambient_temperature - 12.0)
        - 0.018 * irradiation
        + 12.0 * cloud_cover
        + rng.normal(0.0, 3.0, size=len(timestamps)),
        15.0,
        98.0,
    )

    dc_power = (
        RATED_CAPACITY_KW
        * (irradiation / 1000.0)
        * (1.0 + TEMPERATURE_COEFFICIENT * (module_temperature - 25.0))
        * SYSTEM_EFFICIENCY
    )
    noise_scale = np.maximum(0.006, 0.015 * dc_power)
    power = np.clip(
        dc_power + rng.normal(0.0, noise_scale, size=len(timestamps)),
        0.0,
        RATED_CAPACITY_KW,
    )
    power = np.where(irradiation < 5.0, 0.0, power)

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "solar_irradiation": np.round(irradiation, 2),
            "ambient_temperature": np.round(ambient_temperature, 2),
            "module_temperature": np.round(module_temperature, 2),
            "humidity": np.round(humidity, 1),
            "hour_of_day": hour.astype(np.int64),
            TARGET_COLUMN: np.round(power, 3),
        }
    )


def generate_dataset(seed: int = SEED, sample_size: int = SAMPLE_SIZE) -> pd.DataFrame:
    hourly = build_hourly_year(seed)
    rng = np.random.default_rng(seed + 1)
    indices = np.sort(rng.choice(len(hourly), size=sample_size, replace=False))
    sampled = hourly.iloc[indices].reset_index(drop=True)
    return sampled[COLUMNS]


def main() -> None:
    dataset = generate_dataset()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(OUTPUT_PATH, index=False)

    correlations = (
        dataset.corr(numeric_only=True)[TARGET_COLUMN]
        .sort_values(ascending=False)
        .round(3)
    )
    night_rows = int((dataset["solar_irradiation"] == 0.0).sum())

    print("SolarYield AI dataset generated")
    print(f"Path: {OUTPUT_PATH}")
    print(f"Rows: {len(dataset):,} | Columns: {len(dataset.columns)}")
    print(f"Missing values: {int(dataset.isna().sum().sum())}")
    print(f"Night rows (irradiation = 0): {night_rows}")
    print(f"Hours represented: {dataset['hour_of_day'].nunique()}")
    print(f"Peak output: {dataset[TARGET_COLUMN].max():.3f} kW")
    print("\nCorrelation with power output:")
    print(correlations.to_string())
    print("\nPreview:")
    print(dataset.head().to_string(index=False))


if __name__ == "__main__":
    main()
