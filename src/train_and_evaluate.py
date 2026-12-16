import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.tree import DecisionTreeRegressor

SEED = 42
RATED_CAPACITY_KW = 5.0
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "solar_power_data.csv"
OUTPUTS_DIR = BASE_DIR / "outputs"
PLOTS_DIR = OUTPUTS_DIR / "plots"
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "solar_model.joblib"

FEATURES = [
    "solar_irradiation",
    "ambient_temperature",
    "module_temperature",
    "humidity",
    "hour_of_day",
]
TARGET = "power_output_kw"
COLUMNS = FEATURES + [TARGET]


def load_dataset() -> tuple[pd.DataFrame, dict]:
    if not DATA_PATH.exists():
        raise SystemExit(
            f"Dataset not found at {DATA_PATH}. "
            "Run `python data/generate_dataset.py` first."
        )

    raw = pd.read_csv(DATA_PATH)
    missing_columns = [column for column in COLUMNS if column not in raw.columns]
    if missing_columns:
        raise SystemExit(f"Missing required columns: {', '.join(missing_columns)}")

    original_rows = len(raw)
    data = raw[COLUMNS].copy()
    for column in COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    rows_with_missing = int(data.isna().any(axis=1).sum())
    data = data.dropna(subset=COLUMNS)
    duplicate_rows = int(data.duplicated().sum())
    data = data.drop_duplicates().reset_index(drop=True)
    if len(data) < 10:
        raise SystemExit("Not enough valid rows to train a model.")

    data["hour_of_day"] = data["hour_of_day"].round().astype(int)

    quality = {
        "original_rows": original_rows,
        "rows_with_missing_values_dropped": rows_with_missing,
        "duplicate_rows_removed": duplicate_rows,
        "final_rows": int(len(data)),
        "columns": len(COLUMNS),
        "missing_values_after_cleaning": int(data.isna().sum().sum()),
        "dtypes": {column: str(dtype) for column, dtype in data.dtypes.items()},
    }

    print("=" * 78)
    print("DATA QUALITY REPORT")
    print("=" * 78)
    print(f"File: {DATA_PATH}")
    print(f"Shape after cleaning: {data.shape[0]:,} rows x {data.shape[1]} columns")
    print(f"Rows dropped for missing values: {rows_with_missing}")
    print(f"Duplicate rows removed: {quality['duplicate_rows_removed']}")
    print("\nData types:")
    print(data.dtypes.to_string())
    print("\nMissing values per column:")
    print(data.isna().sum().to_string())
    print("\nFeature ranges:")
    print(data[COLUMNS].agg(["min", "max"]).to_string())
    print("=" * 78)

    return data, quality


def save_summary_statistics(data: pd.DataFrame) -> Path:
    summary = data.describe().T
    summary["missing_values"] = data.isna().sum()
    summary["dtype"] = data.dtypes.astype(str)
    summary.index.name = "column"
    path = OUTPUTS_DIR / "summary_statistics.csv"
    summary.to_csv(path)
    return path


def generate_eda_plots(data: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "savefig.dpi": 180,
            "figure.facecolor": "#f8fafc",
            "axes.facecolor": "#ffffff",
            "axes.titleweight": "bold",
        }
    )

    correlation = data[COLUMNS].corr(numeric_only=True)
    fig, ax = plt.subplots(figsize=(9.5, 7.5))
    sns.heatmap(
        correlation,
        annot=True,
        fmt=".3f",
        cmap="vlag",
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=0.6,
        linecolor="white",
        cbar_kws={"shrink": 0.8, "label": "Pearson correlation"},
        ax=ax,
    )
    ax.set_title("SolarYield AI - Feature Correlation Matrix", pad=16, fontsize=15)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "correlation_heatmap.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(17, 10))
    axes = axes.flatten()
    accent = "#f59e0b"
    teal = "#0f766e"

    axes[0].scatter(
        data["solar_irradiation"],
        data[TARGET],
        s=13,
        alpha=0.55,
        color=accent,
        edgecolors="none",
    )
    axes[0].set_title("Irradiation vs Power")
    axes[0].set_xlabel("Solar irradiation (W/m2)")
    axes[0].set_ylabel("Power output (kW)")

    axes[1].scatter(
        data["ambient_temperature"],
        data[TARGET],
        s=13,
        alpha=0.45,
        color=teal,
        edgecolors="none",
    )
    axes[1].set_title("Ambient Temperature vs Power")
    axes[1].set_xlabel("Ambient temperature (C)")
    axes[1].set_ylabel("Power output (kW)")

    scatter = axes[2].scatter(
        data["module_temperature"],
        data[TARGET],
        s=13,
        alpha=0.65,
        c=data["solar_irradiation"],
        cmap="plasma",
        edgecolors="none",
    )
    axes[2].set_title("Module Temperature vs Power")
    axes[2].set_xlabel("Module temperature (C)")
    axes[2].set_ylabel("Power output (kW)")
    fig.colorbar(scatter, ax=axes[2], label="Irradiation (W/m2)")

    axes[3].scatter(
        data["humidity"],
        data[TARGET],
        s=13,
        alpha=0.45,
        color="#2563eb",
        edgecolors="none",
    )
    axes[3].set_title("Humidity vs Power")
    axes[3].set_xlabel("Relative humidity (%)")
    axes[3].set_ylabel("Power output (kW)")

    sns.boxplot(
        data=data,
        x="hour_of_day",
        y=TARGET,
        color="#fbbf24",
        linewidth=0.7,
        fliersize=2,
        ax=axes[4],
    )
    axes[4].set_title("Power by Hour of Day")
    axes[4].set_xlabel("Hour of day")
    axes[4].set_ylabel("Power output (kW)")
    axes[4].set_xticks(range(0, 24, 3))
    axes[4].tick_params(axis="x", rotation=0)

    sns.histplot(
        data[TARGET],
        bins=40,
        kde=True,
        color="#0ea5e9",
        edgecolor="white",
        ax=axes[5],
    )
    axes[5].set_title("Power Output Distribution")
    axes[5].set_xlabel("Power output (kW)")
    axes[5].set_ylabel("Frequency")

    fig.suptitle(
        "SolarYield AI - Feature Relationships and Target Distribution",
        fontsize=16,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "feature_relationships.png", bbox_inches="tight")
    plt.close(fig)


def build_models() -> dict[str, Pipeline]:
    return {
        "Linear Regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("regressor", LinearRegression()),
            ]
        ),
        "Polynomial Regression (degree 2)": Pipeline(
            [
                ("polynomial", PolynomialFeatures(degree=2, include_bias=False)),
                ("scaler", StandardScaler()),
                ("regressor", LinearRegression()),
            ]
        ),
        "Decision Tree": Pipeline(
            [
                (
                    "regressor",
                    DecisionTreeRegressor(
                        max_depth=10,
                        min_samples_leaf=5,
                        random_state=SEED,
                    ),
                )
            ]
        ),
    }


def evaluate_models(
    models: dict[str, Pipeline],
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> tuple[pd.DataFrame, dict[str, np.ndarray], str]:
    predictions: dict[str, np.ndarray] = {}
    rows = []

    for name, pipeline in models.items():
        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)
        predictions[name] = y_pred
        mae = mean_absolute_error(y_test, y_pred)
        mse = mean_squared_error(y_test, y_pred)
        rows.append(
            {
                "model": name,
                "mae_kw": mae,
                "mse_kw2": mse,
                "rmse_kw": float(np.sqrt(mse)),
                "r2": r2_score(y_test, y_pred),
            }
        )

    results = pd.DataFrame(rows)
    results = results.sort_values("rmse_kw", kind="stable").reset_index(drop=True)
    results.insert(0, "rank", np.arange(1, len(results) + 1))
    best_model_name = str(results.iloc[0]["model"])
    return results, predictions, best_model_name


def extract_model_parameters(models: dict[str, Pipeline]) -> pd.DataFrame:
    parameter_rows = []

    for model_name, pipeline in models.items():
        regressor = pipeline.named_steps["regressor"]
        if "polynomial" in pipeline.named_steps:
            feature_names = pipeline.named_steps["polynomial"].get_feature_names_out(
                FEATURES
            )
            values = regressor.coef_
            kind = "standardized_coefficient"
        elif hasattr(regressor, "coef_"):
            feature_names = np.asarray(FEATURES)
            values = regressor.coef_
            kind = "standardized_coefficient"
        else:
            feature_names = np.asarray(FEATURES)
            values = regressor.feature_importances_
            kind = "feature_importance"

        model_rows = [
            {
                "model": model_name,
                "feature": str(feature),
                "value": float(value),
                "kind": kind,
            }
            for feature, value in zip(feature_names, values)
        ]
        model_rows.sort(key=lambda row: abs(row["value"]), reverse=True)
        for rank, row in enumerate(model_rows, start=1):
            row["rank"] = rank
        parameter_rows.extend(model_rows)

    parameters = pd.DataFrame(parameter_rows)[
        ["model", "rank", "feature", "value", "kind"]
    ]
    return parameters


def create_residual_plot(
    best_model_name: str,
    y_test: pd.Series,
    y_pred: np.ndarray,
    metrics: dict,
) -> None:
    residuals = y_test.to_numpy() - y_pred
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.scatter(
        y_pred,
        residuals,
        s=18,
        alpha=0.55,
        color="#0f766e",
        edgecolors="none",
    )
    ax.axhline(0, color="#dc2626", linestyle="--", linewidth=1.4)
    ax.set_title(
        f"Residual Analysis - {best_model_name}",
        fontsize=15,
        pad=14,
    )
    ax.set_xlabel("Predicted power output (kW)")
    ax.set_ylabel("Residual: actual - predicted (kW)")
    ax.text(
        0.02,
        0.97,
        f"MAE = {metrics['mae_kw']:.4f} kW\n"
        f"RMSE = {metrics['rmse_kw']:.4f} kW\n"
        f"R2 = {metrics['r2']:.4f}",
        transform=ax.transAxes,
        va="top",
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": "#f8fafc",
            "edgecolor": "#cbd5e1",
        },
    )
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "residual_plot.png", bbox_inches="tight")
    plt.close(fig)


def save_model_artifact(
    best_model_name: str,
    best_pipeline: Pipeline,
    best_metrics: dict,
    data_quality: dict,
    train_rows: int,
    test_rows: int,
    trained_at: str,
    intercepts: dict,
) -> None:
    artifact = {
        "version": "1.0.0",
        "pipeline": best_pipeline,
        "model_name": best_model_name,
        "feature_names": FEATURES,
        "target_name": TARGET,
        "rated_capacity_kw": RATED_CAPACITY_KW,
        "test_metrics": best_metrics,
        "model_intercepts": intercepts,
        "training_rows": train_rows,
        "test_rows": test_rows,
        "trained_at": trained_at,
        "sklearn_version": sklearn.__version__,
        "random_state": SEED,
        "data_quality": data_quality,
    }
    joblib.dump(artifact, MODEL_PATH)


def main() -> None:
    for directory in (OUTPUTS_DIR, PLOTS_DIR, MODELS_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    data, data_quality = load_dataset()
    summary_path = save_summary_statistics(data)
    generate_eda_plots(data)

    X = data[FEATURES]
    y = data[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=SEED,
        shuffle=True,
    )

    models = build_models()
    results, predictions, best_model_name = evaluate_models(
        models, X_train, X_test, y_train, y_test
    )

    print("\nMODEL COMPARISON (test set, sorted by RMSE)")
    print(results.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"\nBest model: {best_model_name}")

    comparison_path = OUTPUTS_DIR / "model_comparison.csv"
    results.to_csv(comparison_path, index=False)

    parameters = extract_model_parameters(models)
    importance_path = OUTPUTS_DIR / "feature_importance.csv"
    parameters.to_csv(importance_path, index=False)

    intercepts = {
        name: float(pipeline.named_steps["regressor"].intercept_)
        for name, pipeline in models.items()
        if hasattr(pipeline.named_steps["regressor"], "intercept_")
    }

    print("\nModel intercepts:")
    for name, intercept in intercepts.items():
        print(f"{name}: {intercept:.6f}")

    print("\nTop extracted parameters / importances:")
    for name in models:
        model_parameters = parameters[parameters["model"] == name].head(6)
        print(f"\n{name}:")
        print(
            model_parameters[["rank", "feature", "value"]].to_string(
                index=False, float_format=lambda value: f"{value:.6f}"
            )
        )

    best_metrics = (
        results[results["model"] == best_model_name]
        .iloc[0]
        .drop(labels=["rank", "model"])
        .to_dict()
    )
    best_metrics = {key: float(value) for key, value in best_metrics.items()}
    best_pipeline = models[best_model_name]
    best_predictions = predictions[best_model_name]
    trained_at = datetime.now(timezone.utc).isoformat()

    create_residual_plot(best_model_name, y_test, best_predictions, best_metrics)
    save_model_artifact(
        best_model_name=best_model_name,
        best_pipeline=best_pipeline,
        best_metrics=best_metrics,
        data_quality=data_quality,
        train_rows=int(len(X_train)),
        test_rows=int(len(X_test)),
        trained_at=trained_at,
        intercepts=intercepts,
    )

    metrics_payload = {
        "best_model": best_model_name,
        "selection_metric": "rmse_kw",
        "best_model_metrics": best_metrics,
        "model_intercepts": intercepts,
        "model_comparison": results.to_dict(orient="records"),
        "feature_names": FEATURES,
        "target_name": TARGET,
        "rated_capacity_kw": RATED_CAPACITY_KW,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "trained_at": trained_at,
        "sklearn_version": sklearn.__version__,
        "random_state": SEED,
        "data_quality": data_quality,
    }
    metrics_path = OUTPUTS_DIR / "metrics.json"
    with metrics_path.open("w", encoding="utf-8") as file:
        json.dump(metrics_payload, file, indent=2, ensure_ascii=False)

    print("\nOUTPUT FILES")
    print(f"Summary statistics : {summary_path.relative_to(BASE_DIR)}")
    print(f"Model comparison    : {comparison_path.relative_to(BASE_DIR)}")
    print(f"Feature importances : {importance_path.relative_to(BASE_DIR)}")
    print(f"Metrics JSON        : {metrics_path.relative_to(BASE_DIR)}")
    print(f"Correlation heatmap : {(PLOTS_DIR / 'correlation_heatmap.png').relative_to(BASE_DIR)}")
    print(f"Feature relationships: {(PLOTS_DIR / 'feature_relationships.png').relative_to(BASE_DIR)}")
    print(f"Residual plot       : {(PLOTS_DIR / 'residual_plot.png').relative_to(BASE_DIR)}")
    print(f"Trained artifact    : {MODEL_PATH.relative_to(BASE_DIR)}")
    print("\nNext step: start the API with `python api/app.py`.")


if __name__ == "__main__":
    main()
