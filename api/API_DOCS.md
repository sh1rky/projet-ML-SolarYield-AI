# SolarYield AI - REST API Documentation

The Flask API serves the trained photovoltaic power-output model.

- **Base URL:** `http://127.0.0.1:5000`
- **Content type:** `application/json`
- **Model artifact:** `models/solar_model.joblib`
- **Reference system:** 5.0 kWp photovoltaic array
- **Household assumption:** 1.2 kW average demand per home
- **CORS:** enabled for all origins in this local development setup

The model is loaded once when the API starts. After retraining, restart the API
to load the new artifact.

## Startup

From the project root:

```bash
.venv/bin/python api/app.py
```

Optional environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `5000` | HTTP port |
| `FLASK_DEBUG` | `0` | Set to `1` to enable Flask debug mode |
| `SOLARYIELD_MODEL_PATH` | `models/solar_model.joblib` | Alternate model artifact path |

## GET /health

Returns the API and model status.

### Success response - HTTP 200

```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "Polynomial Regression (degree 2)",
  "model_version": "1.0.0",
  "features": [
    "solar_irradiation",
    "ambient_temperature",
    "module_temperature",
    "humidity",
    "hour_of_day"
  ],
  "rated_capacity_kw": 5.0,
  "trained_at": "2026-12-01T11:29:12.675967+00:00",
  "sklearn_version": "1.9.1",
  "test_metrics": {
    "mae_kw": 0.010345622989085963,
    "mse_kw2": 0.00046006998978880475,
    "rmse_kw": 0.02144924217283223,
    "r2": 0.9995519671938119
  },
  "uptime_seconds": 34.2
}
```

### Model unavailable - HTTP 503

The API still starts if the artifact cannot be loaded, allowing the dashboard to
distinguish an offline server from a missing model.

```json
{
  "status": "degraded",
  "model_loaded": false,
  "model_path": "/home/vanitas/proj/models/solar_model.joblib",
  "error": {
    "code": "MODEL_UNAVAILABLE",
    "message": "FileNotFoundError: ..."
  },
  "uptime_seconds": 2.1
}
```

## POST /predict

Predicts the electrical output of the reference 5 kWp array.

### Request schema

| Field | Type | Unit | Required | Accepted range |
|---|---|---|---:|---:|
| `solar_irradiation` | finite number | W/m² | yes | 0 - 1200 |
| `ambient_temperature` | finite number | °C | yes | −10 - 50 |
| `module_temperature` | finite number | °C | yes | −10 - 80 |
| `humidity` | finite number | % | yes | 0 - 100 |
| `hour_of_day` | integer | hour | yes | 0 - 23 |

Booleans, numeric strings, `NaN` and infinite values are rejected. Unknown extra
fields are ignored. The request must use `Content-Type: application/json`.

### Example request

```json
{
  "solar_irradiation": 850,
  "ambient_temperature": 27.5,
  "module_temperature": 48.2,
  "humidity": 40,
  "hour_of_day": 12
}
```

### Success response - HTTP 200

```json
{
  "predicted_power_kw": 3.668,
  "efficiency_status": "Good",
  "estimated_homes_powered": 3.06,
  "performance_ratio": 0.863,
  "model": "Polynomial Regression (degree 2)",
  "rated_capacity_kw": 5.0,
  "assumptions": {
    "average_home_power_kw": 1.2,
    "prediction_clipped_to_capacity": true,
    "zero_below_irradiation_wm2": 5.0
  },
  "timestamp": "2026-12-01T11:30:08.036899+00:00"
}
```

### Response fields

| Field | Type | Description |
|---|---|---|
| `predicted_power_kw` | number | Predicted AC power, rounded to 3 decimals and clipped to `[0, 5.0]` kW |
| `efficiency_status` | string | Performance classification from the table below |
| `estimated_homes_powered` | number | `predicted_power_kw / 1.2`, rounded to 2 decimals |
| `performance_ratio` | number | `predicted_power_kw / (5.0 × irradiation / 1000)`, rounded to 3 decimals; `0.0` when there is no generation |
| `model` | string | Name of the loaded model |
| `rated_capacity_kw` | number | Reference array capacity |
| `assumptions` | object | Deployment assumptions and guards |
| `timestamp` | string | UTC ISO-8601 response timestamp |

A prediction is forced to `0.0 kW` when `solar_irradiation < 5 W/m²`.

### Efficiency status

The performance ratio measures output against the theoretical output for the
same irradiance at 5 kWp:

```text
performance_ratio = predicted_power_kw / (5.0 × solar_irradiation / 1000)
```

| Status | Rule |
|---|---|
| `No Generation` | Irradiation < 5 W/m² or prediction < 0.01 kW |
| `Excellent` | Performance ratio ≥ 0.88 |
| `Good` | 0.80 ≤ performance ratio < 0.88 |
| `Moderate` | 0.60 ≤ performance ratio < 0.80 |
| `Low` | Performance ratio < 0.60 |

### Nighttime example

Request:

```json
{
  "solar_irradiation": 0,
  "ambient_temperature": 16,
  "module_temperature": 15,
  "humidity": 80,
  "hour_of_day": 23
}
```

Response excerpt:

```json
{
  "predicted_power_kw": 0.0,
  "efficiency_status": "No Generation",
  "estimated_homes_powered": 0.0,
  "performance_ratio": 0.0
}
```

## Error responses

All errors use a consistent JSON object:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are outside the accepted range.",
    "details": [
      {
        "field": "humidity",
        "issue": "out_of_range",
        "received": 140,
        "allowed": [0.0, 100.0]
      }
    ]
  }
}
```

Possible error codes:

| Code | HTTP | Meaning |
|---|---:|---|
| `INVALID_JSON` | 400 | Missing/invalid JSON body or wrong content type |
| `VALIDATION_ERROR` | 400 | Missing field, wrong type, non-finite number or non-integer hour |
| `VALIDATION_ERROR` | 422 | Numeric value outside the accepted range |
| `NOT_FOUND` | 404 | Unknown endpoint |
| `METHOD_NOT_ALLOWED` | 405 | Wrong HTTP method |
| `MODEL_UNAVAILABLE` | 503 | Model artifact not loaded |
| `PREDICTION_ERROR` | 500 | Unexpected inference failure |
| `INTERNAL_SERVER_ERROR` | 500 | Unhandled server error |

Example out-of-range response - HTTP 422:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are outside the accepted range.",
    "details": [
      {
        "field": "humidity",
        "issue": "out_of_range",
        "received": 140,
        "allowed": [0.0, 100.0]
      }
    ]
  }
}
```

Example missing field response - HTTP 400:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Missing or invalid fields.",
    "details": [
      {
        "field": "humidity",
        "issue": "missing"
      }
    ]
  }
}
```

## curl test commands

### Health

```bash
curl -s http://127.0.0.1:5000/health | python3 -m json.tool
```

### Valid prediction

```bash
curl -s -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "solar_irradiation": 850,
    "ambient_temperature": 27.5,
    "module_temperature": 48.2,
    "humidity": 40,
    "hour_of_day": 12
  }' | python3 -m json.tool
```

### Nighttime prediction

```bash
curl -s -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "solar_irradiation": 0,
    "ambient_temperature": 16,
    "module_temperature": 15,
    "humidity": 80,
    "hour_of_day": 23
  }' | python3 -m json.tool
```

### Out-of-range value, including HTTP status

```bash
curl -s -i -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "solar_irradiation": 850,
    "ambient_temperature": 27,
    "module_temperature": 48,
    "humidity": 140,
    "hour_of_day": 12
  }'
```

Expected: `HTTP/1.1 422 UNPROCESSABLE ENTITY`.

### Missing field

```bash
curl -s -i -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "solar_irradiation": 850,
    "ambient_temperature": 27,
    "module_temperature": 48,
    "hour_of_day": 12
  }'
```

Expected: `HTTP/1.1 400 BAD REQUEST`.

### Malformed JSON

```bash
curl -s -i -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{bad json'
```

Expected: `HTTP/1.1 400 BAD REQUEST`.

### Model unavailable (degraded-mode test)

With the normal artifact present, run a temporary instance on port 5001:

```bash
PORT=5001 SOLARYIELD_MODEL_PATH=/tmp/missing-model.joblib \
  .venv/bin/python api/app.py
```

Then:

```bash
curl -s -i http://127.0.0.1:5001/health
curl -s -i -X POST http://127.0.0.1:5001/predict \
  -H "Content-Type: application/json" \
  -d '{"solar_irradiation":850,"ambient_temperature":27,"module_temperature":48,"humidity":40,"hour_of_day":12}'
```

Both endpoints return HTTP 503 with `MODEL_UNAVAILABLE`.

## Production notes

This API is configured for local development:

- The Flask development server is not a production WSGI server. Use Gunicorn or
  another production server for deployment.
- CORS currently allows every origin. Restrict `origins` to the actual frontend
  domain in production.
- Bind the service behind a reverse proxy with TLS and authentication if it is
  exposed beyond localhost.
- Add request rate limiting, structured logging, monitoring and automated tests
  before public deployment.
- Only load model artifacts created by this trusted project pipeline.
