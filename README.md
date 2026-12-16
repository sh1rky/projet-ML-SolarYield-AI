# SolarYield AI — Photovoltaic Power Output Predictor

An end-to-end regression project that predicts the electrical power output of a
5 kWp photovoltaic array from five environmental sensor readings. It includes a
reproducible synthetic dataset, exploratory data analysis, comparison of three
scikit-learn models, residual analysis, a serialized pipeline, a Flask REST API,
and a responsive vanilla JavaScript dashboard.

## Highlights

- 2,000-row physics-based solar dataset generated offline with a fixed seed.
- EDA plots and summary statistics saved automatically.
- Linear Regression, degree-2 Polynomial Regression, and Decision Tree compared.
- Best model selected by test RMSE and saved as a complete preprocessing +
  prediction pipeline with Joblib.
- Flask API with `/health` and `/predict`, input validation, CORS, and clear JSON
  error contracts.
- Modern solar dashboard with five live sliders, four one-click scenarios,
  animated output gauge, household estimate, and offline/error states.
- Complete French technical report with actual model metrics and figures.

## Project structure

```text
proj/
├── README.md
├── requirements.txt
├── setup.bat            # Windows: one-time offline install
├── run.bat              # Windows: start API + dashboard
├── diagnose.bat         # Windows: troubleshoot the launcher
├── start_api.bat        # Windows: start only the API
├── start_dashboard.bat  # Windows: start only the dashboard
├── offline/             # bundled portable Python + libraries (no internet)
│   ├── python-3.14.10-embed-amd64.zip
│   ├── requirements-windows.txt
│   └── wheels/
├── data/
│   ├── generate_dataset.py
│   └── solar_power_data.csv
├── src/
│   └── train_and_evaluate.py
├── models/
│   └── solar_model.joblib
├── outputs/
│   ├── summary_statistics.csv
│   ├── model_comparison.csv
│   ├── feature_importance.csv
│   ├── metrics.json
│   └── plots/
│       ├── correlation_heatmap.png
│       ├── feature_relationships.png
│       └── residual_plot.png
├── api/
│   ├── app.py
│   └── API_DOCS.md
├── web/
│   ├── index.html
│   ├── style.css
│   └── app.js
└── report/
    └── rapport_projet.md
```

Generated files are committed/delivered in this workspace so the project can be
inspected immediately. They can be regenerated at any time.

## Tech stack

- Python, NumPy, Pandas
- Matplotlib, Seaborn
- Scikit-learn, Joblib
- Flask, flask-cors
- HTML5, CSS3, vanilla JavaScript (Fetch API)

Tested with Python 3.14.4 and:

| Package | Installed version |
|---|---:|
| Pandas | 3.1.2 |
| NumPy | 2.5.5 |
| scikit-learn | 1.9.1 |
| Matplotlib | 3.11.2 |
| Seaborn | 0.13.2 |
| Joblib | 1.6.0 |
| Flask | 3.1.3 |
| flask-cors | 6.0.5 |

`requirements.txt` uses compatible version ranges so the project can also run on
other recent Python versions.

## Quickstart

Run all commands from the project root.

### Windows (offline, no internet, one click)

Everything needed is bundled in `offline/` (portable Python 3.14 + all the
libraries as wheels). No internet, no Python installation, no manual downloads.

**Important:** copy the whole `proj` folder to a **local disk** on the Windows PC
(for example `C:\SolarYield`). Do **not** run it straight from a network drive or
a `\\wsl.localhost\...` path — Windows `cmd` cannot use those as a working
directory, which is a common cause of "API offline".

Step by step:

1. Copy the `proj` folder to the Windows PC, e.g. `C:\SolarYield`.
2. Double-click **`setup.bat`** — run **once**. It extracts the portable Python
   and installs every library from `offline\wheels`. Wait for the line
   **`Setup complete.`**
3. Double-click **`run.bat`** — every time you want to use the app. It starts
   the API and the dashboard and opens your browser at
   <http://127.0.0.1:5500>.
4. The dashboard badge should read **API online**. Move the sliders or click a
   preset to get a prediction.
5. To stop, close the two console windows titled **SolarYield API** and
   **SolarYield Dashboard**.

If something goes wrong:

- Files you may need:
  - `setup.bat` — installer (run once).
  - `run.bat` — launcher (run every time). It re-runs setup automatically if the
    portable Python is missing.
  - `diagnose.bat` — prints Python version, installed libraries, model status,
    used ports and API health. Run this first when the dashboard says offline.
  - `start_api.bat` / `start_dashboard.bat` — start only the API or only the
    dashboard (advanced / manual debugging).
- If Windows shows a "Windows protected your PC" popup when double-clicking,
  choose **More info → Run anyway** (the scripts are plain text you can open
  and read).
- If port 5000 is busy, close whatever uses it and run `run.bat` again.
- Re-running `setup.bat` is safe; it only repairs/updates the local install.

### 1. Create and activate a virtual environment (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

If your Linux distribution reports that `ensurepip` is unavailable:

```bash
sudo apt install python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Alternatively, create the environment without pip and bootstrap pip:

```bash
python3 -m venv --without-pip .venv
curl -fsSL https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py
.venv/bin/python /tmp/get-pip.py
source .venv/bin/activate
python -m pip install --upgrade pip
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Generate the dataset

```bash
python data/generate_dataset.py
```

This writes `data/solar_power_data.csv` with 2,000 clean observations. The
generator is deterministic when run with the default seed.

### 4. Train and evaluate the models

```bash
python src/train_and_evaluate.py
```

This produces:

- `outputs/summary_statistics.csv`
- `outputs/model_comparison.csv`
- `outputs/feature_importance.csv`
- `outputs/metrics.json`
- `outputs/plots/correlation_heatmap.png`
- `outputs/plots/feature_relationships.png`
- `outputs/plots/residual_plot.png`
- `models/solar_model.joblib`

Expected reference result with seed 42: the degree-2 Polynomial Regression wins
with MAE ≈ 0.0103 kW, RMSE ≈ 0.0214 kW, and R² ≈ 0.9996 on the 400-row test
set. Exact values can vary slightly across library versions.

### 5. Start the Flask API

```bash
python api/app.py
```

Or without activating the environment:

```bash
.venv/bin/python api/app.py
```

The API listens on `http://127.0.0.1:5000`.

Optional environment variables:

```bash
PORT=5001 python api/app.py
FLASK_DEBUG=1 python api/app.py
SOLARYIELD_MODEL_PATH=/path/to/model.joblib python api/app.py
```

### 6. Serve the dashboard

In a second terminal:

```bash
source .venv/bin/activate
python -m http.server 5500 --directory web
```

Open <http://localhost:5500>.

Do not open `web/index.html` directly with `file://` unless necessary. Serving
the folder over HTTP gives the most reliable CORS and browser behavior.

If the API runs on a different host or port, open the dashboard with an `api`
query parameter:

```text
http://localhost:5500/?api=http://127.0.0.1:5001
```

## Verification steps

### Dataset integrity

```bash
.venv/bin/python - <<'PY'
import pandas as pd

data = pd.read_csv("data/solar_power_data.csv")
assert data.shape == (2000, 6), data.shape
assert data.isna().sum().sum() == 0
assert set(data.columns) == {
    "solar_irradiation",
    "ambient_temperature",
    "module_temperature",
    "humidity",
    "hour_of_day",
    "power_output_kw",
}
assert (data.loc[data["solar_irradiation"] == 0, "power_output_kw"] == 0).all()
print("Dataset checks passed")
PY
```

### Model artifact

```bash
.venv/bin/python - <<'PY'
import joblib
import pandas as pd

artifact = joblib.load("models/solar_model.joblib")
features = artifact["feature_names"]
night = pd.DataFrame([[0, 15, 14, 80, 23]], columns=features)
noon = pd.DataFrame([[900, 28, 54, 40, 12]], columns=features)
print(artifact["model_name"])
print("Night prediction:", artifact["pipeline"].predict(night)[0])
print("Noon prediction:", artifact["pipeline"].predict(noon)[0])
PY
```

The nighttime prediction should be near zero and the noon prediction should be
in the 2–5 kW range.

### API

```bash
curl -s http://127.0.0.1:5000/health | python3 -m json.tool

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

Expected status codes:

| Test | Status |
|---|---:|
| Valid prediction | 200 |
| Missing field / wrong type | 400 |
| Value outside accepted range | 422 |
| Model unavailable | 503 |
| Unknown route | 404 |

See [`api/API_DOCS.md`](api/API_DOCS.md) for the full contract and additional
`curl` commands.

### Dashboard

1. Open <http://localhost:5500>.
2. Confirm the API status pill shows **API online**.
3. Move each slider and verify the readout and prediction update.
4. Test the four presets: Peak Clear Noon, Cloudy Morning, Extreme Heatwave,
   and Nighttime.
5. Stop the Flask API and trigger a prediction. Confirm the offline banner
   appears with the command needed to restart the server.
6. Restart the API and use the Retry button.

## API summary

### `GET /health`

Returns service status, model name, feature list, sklearn version, training
timestamp, test metrics, and uptime. Returns HTTP 503 with a degraded status if
the artifact cannot be loaded.

### `POST /predict`

Request:

```json
{
  "solar_irradiation": 850,
  "ambient_temperature": 27.5,
  "module_temperature": 48.2,
  "humidity": 40,
  "hour_of_day": 12
}
```

Response:

```json
{
  "predicted_power_kw": 3.668,
  "efficiency_status": "Good",
  "estimated_homes_powered": 3.06,
  "performance_ratio": 0.863,
  "model": "Polynomial Regression (degree 2)",
  "rated_capacity_kw": 5.0
}
```

Input ranges:

| Field | Range |
|---|---:|
| `solar_irradiation` | 0–1200 W/m² |
| `ambient_temperature` | −10–50 °C |
| `module_temperature` | −10–80 °C |
| `humidity` | 0–100 % |
| `hour_of_day` | 0–23 (integer) |

Deployment assumptions:

- Reference array capacity: **5.0 kWp**.
- Average household consumption: **1.2 kW**.
- Predictions are clipped to `[0, 5.0]` kW.
- Output is forced to zero when irradiation is below 5 W/m².
- Efficiency statuses: `No Generation`, `Low`, `Moderate`, `Good`, `Excellent`.

## Using the Kaggle “Solar Power Generation Data” instead

The bundled dataset guarantees an offline, deterministic demo. To use a real
Kaggle dataset such as [Solar Power Generation
Data](https://www.kaggle.com/datasets/anikannal/solar-power-generation-data):

1. Download and extract the Kaggle CSV files.
2. Merge generation and sensor files on timestamp and plant identifier. If
   multiple source rows share the same timestamp, select one plant and aggregate
   duplicate readings (for example, by mean).
3. Map the columns to the schema expected by this project:

   | Kaggle column | Project column |
   |---|---|
   | `IRRADIATION` | `solar_irradiation` |
   | `AMBIENT_TEMPERATURE` | `ambient_temperature` |
   | `MODULE_TEMPERATURE` | `module_temperature` |
   | humidity column, if available | `humidity` |
   | `AC_POWER` | `power_output_kw` |

4. Extract the hour from the timestamp:

   ```python
   data["hour_of_day"] = pd.to_datetime(data["DATE_TIME"]).dt.hour
   ```

5. Verify and normalize units. The bundled model is calibrated for a 5 kWp
   system. If the Kaggle plant has a different capacity, either rescale the
   target to the 5 kWp reference, or retrain with the actual capacity and update
   the API assumptions.
6. The common Kaggle variant does not include humidity. Use a humidity column
   from your merged/raw data if one exists; otherwise add a documented constant
   or obtain humidity from another source. Do not invent a feature silently.
7. Save the prepared frame as `data/solar_power_data.csv` with exactly these
   six columns, then rerun:

   ```bash
   python src/train_and_evaluate.py
   python api/app.py
   ```

Kaggle data is noisier than the synthetic data. Expect lower R², higher RMSE,
missing measurements, and outliers. Validate with a chronological split before
using the model operationally.

## Model and training details

- Features: `solar_irradiation`, `ambient_temperature`, `module_temperature`,
  `humidity`, `hour_of_day`.
- Target: `power_output_kw`.
- Split: 80/20 train/test, `random_state=42`.
- Linear Regression: standard scaling + linear model.
- Polynomial Regression: degree-2 expansion (20 terms), standard scaling,
  linear model.
- Decision Tree: `max_depth=10`, `min_samples_leaf=5`, `random_state=42`.
- Selection metric: lowest test RMSE.
- Saved artifact: complete best pipeline plus metadata in
  `models/solar_model.joblib`.

## Troubleshooting

### `No module named sklearn` or `No module named flask`

Activate the project environment and install dependencies:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### `ensurepip is not available` when creating `.venv`

Install `python3-venv` with your package manager, or follow the pip bootstrap
fallback in the Quickstart section.

### `Unable to load model from ...`

Train the model first:

```bash
python src/train_and_evaluate.py
```

Then restart the API so it loads the new artifact.

### Port already in use

Use another API port:

```bash
PORT=5001 python api/app.py
```

Then open the dashboard with:

```text
http://localhost:5500/?api=http://127.0.0.1:5001
```

For the dashboard HTTP server, choose another port in the
`python -m http.server` command.

### Dashboard shows “API offline”

- Confirm the Flask process is running.
- Check <http://127.0.0.1:5000/health> in a browser or with `curl`.
- Make sure you opened the dashboard through the HTTP server, not `file://`.
- If you use a non-default API URL, add the `?api=...` query parameter.

### Joblib version warning

If a model was trained with a very different scikit-learn version, retrain it in
the current environment and restart the API.

## Deliverables

- Dataset: [`data/solar_power_data.csv`](data/solar_power_data.csv)
- Training script: [`src/train_and_evaluate.py`](src/train_and_evaluate.py)
- API: [`api/app.py`](api/app.py) and [`api/API_DOCS.md`](api/API_DOCS.md)
- Dashboard: [`web/index.html`](web/index.html)
- French technical report:
  [`report/rapport_projet.md`](report/rapport_projet.md)
- Metrics and plots: [`outputs/`](outputs/)

## Limitations

The delivered dataset is synthetic. Its very high R² is a best-case result and
does not represent field conditions. Real deployments require validation on
measured data, careful handling of sensor failures, chronological testing, and
monitoring for data drift.
