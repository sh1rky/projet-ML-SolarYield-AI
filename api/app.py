import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = BASE_DIR / "models" / "solar_model.joblib"
MODEL_PATH = Path(os.environ.get("SOLARYIELD_MODEL_PATH", DEFAULT_MODEL_PATH))

DEFAULT_FEATURES = [
    "solar_irradiation",
    "ambient_temperature",
    "module_temperature",
    "humidity",
    "hour_of_day",
]
RATED_CAPACITY_KW = 5.0
AVERAGE_HOME_POWER_KW = 1.2
MIN_IRRADIATION_FOR_GENERATION = 5.0
START_TIME = time.monotonic()

FIELD_RULES = {
    "solar_irradiation": {"minimum": 0.0, "maximum": 1200.0, "integer": False},
    "ambient_temperature": {"minimum": -10.0, "maximum": 50.0, "integer": False},
    "module_temperature": {"minimum": -10.0, "maximum": 80.0, "integer": False},
    "humidity": {"minimum": 0.0, "maximum": 100.0, "integer": False},
    "hour_of_day": {"minimum": 0.0, "maximum": 23.0, "integer": True},
}

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
app.json.sort_keys = False


def load_model_artifact() -> tuple[dict | None, str | None]:
    try:
        artifact = joblib.load(MODEL_PATH)
        if isinstance(artifact, dict):
            pipeline = artifact.get("pipeline")
            bundle = dict(artifact)
        else:
            pipeline = artifact
            bundle = {}

        if pipeline is None or not hasattr(pipeline, "predict"):
            raise ValueError("Artifact does not contain a valid prediction pipeline.")

        bundle.setdefault("model_name", type(pipeline).__name__)
        bundle.setdefault("feature_names", DEFAULT_FEATURES)
        bundle.setdefault("version", "unknown")
        bundle.setdefault("rated_capacity_kw", RATED_CAPACITY_KW)
        bundle["pipeline"] = pipeline
        return bundle, None
    except Exception as error:
        app.logger.error("Unable to load model from %s: %s", MODEL_PATH, error)
        return None, f"{type(error).__name__}: {error}"


MODEL_BUNDLE, MODEL_LOAD_ERROR = load_model_artifact()


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: list | None = None,
):
    payload = {"error": {"code": code, "message": message}}
    if details:
        payload["error"]["details"] = details
    return jsonify(payload), status_code


def validate_payload(payload: dict) -> tuple[dict, list, bool]:
    validation_errors = []
    cleaned = {}
    has_type_error = False

    for field, rules in FIELD_RULES.items():
        if field not in payload:
            validation_errors.append({"field": field, "issue": "missing"})
            has_type_error = True
            continue

        value = payload[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            validation_errors.append(
                {
                    "field": field,
                    "issue": "invalid_type",
                    "received": value,
                    "expected": "number",
                }
            )
            has_type_error = True
            continue

        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            validation_errors.append(
                {
                    "field": field,
                    "issue": "invalid_type",
                    "received": str(value),
                    "expected": "finite number",
                }
            )
            has_type_error = True
            continue

        if rules["integer"] and not numeric_value.is_integer():
            validation_errors.append(
                {
                    "field": field,
                    "issue": "invalid_type",
                    "received": value,
                    "expected": "integer between 0 and 23",
                }
            )
            has_type_error = True
            continue

        if numeric_value < rules["minimum"] or numeric_value > rules["maximum"]:
            validation_errors.append(
                {
                    "field": field,
                    "issue": "out_of_range",
                    "received": value,
                    "allowed": [rules["minimum"], rules["maximum"]],
                }
            )
            continue

        cleaned[field] = int(numeric_value) if rules["integer"] else numeric_value

    return cleaned, validation_errors, has_type_error


def get_capacity_kw() -> float:
    try:
        capacity = float(MODEL_BUNDLE.get("rated_capacity_kw", RATED_CAPACITY_KW))
    except (TypeError, ValueError, AttributeError):
        return RATED_CAPACITY_KW
    return capacity if capacity > 0 else RATED_CAPACITY_KW


def classify_efficiency(
    predicted_power_kw: float,
    irradiation: float,
    capacity_kw: float,
) -> tuple[str, float]:
    if irradiation < MIN_IRRADIATION_FOR_GENERATION or predicted_power_kw < 0.01:
        return "No Generation", 0.0

    performance_ratio = predicted_power_kw / (
        capacity_kw * irradiation / 1000.0
    )
    if performance_ratio >= 0.88:
        status = "Excellent"
    elif performance_ratio >= 0.80:
        status = "Good"
    elif performance_ratio >= 0.60:
        status = "Moderate"
    else:
        status = "Low"
    return status, performance_ratio


@app.get("/health")
def health():
    uptime = round(time.monotonic() - START_TIME, 1)
    if MODEL_BUNDLE is None:
        return (
            jsonify(
                {
                    "status": "degraded",
                    "model_loaded": False,
                    "model_path": str(MODEL_PATH),
                    "error": {
                        "code": "MODEL_UNAVAILABLE",
                        "message": MODEL_LOAD_ERROR
                        or "Model artifact is not loaded.",
                    },
                    "uptime_seconds": uptime,
                }
            ),
            503,
        )

    return (
        jsonify(
            {
                "status": "ok",
                "model_loaded": True,
                "model_name": MODEL_BUNDLE.get("model_name"),
                "model_version": MODEL_BUNDLE.get("version"),
                "features": MODEL_BUNDLE.get("feature_names", DEFAULT_FEATURES),
                "rated_capacity_kw": MODEL_BUNDLE.get(
                    "rated_capacity_kw", RATED_CAPACITY_KW
                ),
                "trained_at": MODEL_BUNDLE.get("trained_at"),
                "sklearn_version": MODEL_BUNDLE.get("sklearn_version"),
                "test_metrics": MODEL_BUNDLE.get("test_metrics"),
                "uptime_seconds": uptime,
            }
        ),
        200,
    )


@app.post("/predict")
def predict():
    if MODEL_BUNDLE is None:
        return error_response(
            503,
            "MODEL_UNAVAILABLE",
            "The prediction model is not loaded. Run the training pipeline first.",
        )

    payload = request.get_json(silent=True)
    if payload is None:
        return error_response(
            400,
            "INVALID_JSON",
            "Request body must be valid JSON with Content-Type application/json.",
        )
    if not isinstance(payload, dict):
        return error_response(
            400,
            "INVALID_JSON",
            "Request body must be a JSON object.",
        )

    cleaned, errors, has_type_error = validate_payload(payload)
    if errors:
        status_code = 400 if has_type_error else 422
        message = (
            "Missing or invalid fields."
            if has_type_error
            else "One or more fields are outside the accepted range."
        )
        return error_response(status_code, "VALIDATION_ERROR", message, errors)

    feature_names = list(MODEL_BUNDLE.get("feature_names", DEFAULT_FEATURES))
    try:
        features = pd.DataFrame([cleaned], columns=feature_names)
        raw_prediction = float(MODEL_BUNDLE["pipeline"].predict(features)[0])
        if not math.isfinite(raw_prediction):
            raise ValueError("Model returned a non-finite prediction.")

        irradiation = cleaned["solar_irradiation"]
        capacity_kw = get_capacity_kw()
        if irradiation < MIN_IRRADIATION_FOR_GENERATION:
            predicted_power_kw = 0.0
        else:
            predicted_power_kw = float(
                max(0.0, min(raw_prediction, capacity_kw))
            )
        predicted_power_kw = round(predicted_power_kw, 3)

        efficiency_status, performance_ratio = classify_efficiency(
            predicted_power_kw, irradiation, capacity_kw
        )
        estimated_homes = round(
            predicted_power_kw / AVERAGE_HOME_POWER_KW, 2
        )
    except Exception as error:
        app.logger.exception("Prediction failed")
        return error_response(
            500,
            "PREDICTION_ERROR",
            f"Model inference failed: {type(error).__name__}.",
        )

    return (
        jsonify(
            {
                "predicted_power_kw": predicted_power_kw,
                "efficiency_status": efficiency_status,
                "estimated_homes_powered": estimated_homes,
                "performance_ratio": round(performance_ratio, 3),
                "model": MODEL_BUNDLE.get("model_name"),
                "rated_capacity_kw": capacity_kw,
                "assumptions": {
                    "average_home_power_kw": AVERAGE_HOME_POWER_KW,
                    "prediction_clipped_to_capacity": True,
                    "zero_below_irradiation_wm2": MIN_IRRADIATION_FOR_GENERATION,
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )


@app.errorhandler(404)
def not_found(_error):
    return error_response(404, "NOT_FOUND", "The requested endpoint does not exist.")


@app.errorhandler(405)
def method_not_allowed(_error):
    return error_response(
        405, "METHOD_NOT_ALLOWED", "This HTTP method is not allowed for the endpoint."
    )


@app.errorhandler(500)
def internal_error(_error):
    return error_response(
        500, "INTERNAL_SERVER_ERROR", "An unexpected server error occurred."
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug)
