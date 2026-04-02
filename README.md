# CropYield AI (SIH Project)

A Flask-based decision support web application for farmers to:

- predict crop yield from farming inputs + environmental signals,
- optimize farming practices for higher production,
- track prediction and optimization history,
- manage farmer accounts and location-aware data.

This project combines local ML modeling (scikit-learn), CSV dataset ingestion, SQLite storage, and optional real-time external APIs (weather, soil, NDVI).

## Table of Contents

1. Overview
2. Key Features
3. Tech Stack
4. Project Structure
5. How It Works (Flow)
6. Installation and Setup
7. Running the Project
8. Configuration
9. Database Schema (Core Tables)
10. API/Route Reference
11. ML Pipeline Details
12. Dataset Handling
13. Troubleshooting
14. Security and Production Notes
15. Future Improvements

## 1. Overview

The app is designed around a farmer workflow:

1. Register/Login.
2. Enter crop and practice details.
3. System fetches/updates environmental inputs (rainfall, temperature, soil index, NDVI).
4. ML model predicts yield and production.
5. Optimization engine suggests better practices and expected improvement.
6. Results are stored in history tables for dashboard analytics.

## 2. Key Features

- Farmer authentication with hashed passwords (`Werkzeug` password hashing).
- Dashboard with quick stats and recent activity.
- Crop yield prediction page (`/predict`).
- Farming practice optimization page (`/optimize`).
- Prediction and optimization history pages.
- SQLite persistence (`prototype_app.db`).
- Multi-crop support using CSV files in `datasets/`.
- Optional external integrations:
  - OpenWeatherMap (temperature/rainfall)
  - Sentinel Hub (NDVI)
  - OpenLandMap (soil data placeholder index)
- Graceful fallback to random/sample values when APIs are unavailable.

## 3. Tech Stack

- Backend: Flask
- ML/Data: scikit-learn, pandas, numpy, scipy
- DB: SQLite
- Geocoding: geopy (Nominatim)
- Frontend: Jinja2 templates + static CSS/JS

## 4. Project Structure

```text
version_5/
  app.py                    # Flask app entry point + routes
  backend.py                # DBMS layer: schema + CRUD/auth/history
  pipeline.py               # End-to-end prediction and optimization orchestration
  crop_yield_model.py       # Model training, prediction, scoring, optimization logic
  api_service.py            # External API integration + api_inputs table handling
  datasets.py               # CSV ingestion and dataset retrieval from DB/files
  config.py                 # Paths, crop list, API key placeholders
  requirements.txt          # Python dependencies
  prototype_app.db          # SQLite database file
  datasets/                 # Per-crop CSV files
  templates/                # Jinja HTML templates
  static/                   # CSS, JS, icons, PWA files
```

## 5. How It Works (Flow)

### Prediction Flow

1. User submits farming inputs on `/predict`.
2. App gets farmer coordinates from DB.
3. `run_api_service(...)` refreshes API inputs (or fallback values).
4. `Pipeline.predict(...)`:
   - loads crop dataset,
   - trains/loads in-memory model for that crop,
   - builds feature vector,
   - predicts yield (`kg/ha`),
   - computes production (`tonnes`) and score.
5. Result is saved to `prediction_history` and shown in UI.

### Optimization Flow

1. User submits current practices on `/optimize`.
2. Same API refresh step as prediction.
3. `Pipeline.optimize(...)`:
   - computes current yield/score,
   - searches better values (fertilizer, water, sowing day, methods/types),
   - computes optimized yield/production/score,
   - returns improvement percentage.
4. Result is saved to `optimization_history` and shown in UI.

## 6. Installation and Setup

### Prerequisites

- Python 3.10+ (project also works on newer versions if dependencies install)
- Internet (optional, for real API/geocoding calls)

### Install dependencies

From project root:

```powershell
python -m pip install -r requirements.txt
python -m pip install requests geopy
```

Notes:

- `requests` and `geopy` are used by the code and should be installed.
- If `python` maps to a different interpreter, use the full interpreter path.

## 7. Running the Project

From project root:

```powershell
python app.py
```

Expected output includes:

- Running on `http://127.0.0.1:5000`

Then open your browser:

- `http://127.0.0.1:5000`

## 8. Configuration

File: `config.py`

```python
OPENWEATHER_API_KEY = None
SENTINEL_CLIENT_ID = None
SENTINEL_CLIENT_SECRET = None
```

- Keep these as `None` to use fallback/random values.
- Set real credentials to enable live weather/NDVI fetching.

Optional environment variable used by Flask app:

- `FLASK_SECRET` (fallback default exists in code, but set your own in real use).

## 9. Database Schema (Core Tables)

Main tables created automatically at startup:

- `farmers`: farmer account and location.
- `crops`: crop metadata.
- `prediction_history`: detailed prediction records.
- `optimization_history`: detailed optimization records.
- `predictions` and `optimizations`: additional legacy/current run tables.
- `api_inputs` (created by `api_service.py`): cached environmental inputs per farmer.
- `crop_datasets` (created by `datasets.py`): dataset rows loaded from CSV.

DB file location:

- `prototype_app.db` in project root.

## 10. API/Route Reference

### Public routes

- `GET /` : Home page with system stats.
- `GET, POST /login` : Farmer login.
- `GET, POST /register` : Farmer registration.
- `GET /logout` : Logout.

### Auth-required routes

- `GET /dashboard` : Farmer dashboard.
- `GET, POST /predict` : Yield prediction.
- `GET, POST /optimize` : Practice optimization.
- `GET /prediction_history` : Prediction history table.
- `GET /optimization_history` : Optimization history table.

### Error handlers

- `404` -> `templates/404.html`
- `500` -> `templates/500.html`

## 11. ML Pipeline Details

- Models are trained per crop and cached in memory (`Pipeline.models`).
- If crop data is unavailable, synthetic data is generated as fallback.
- Features include rainfall, temperature, fertilizer, soil index, NDVI, water quantity, sowing day, and categorical practice fields.
- Core model: `RandomForestRegressor`.
- Scoring combines:
  - predicted yield,
  - model cross-validation quality,
  - environmental factors,
  - farming practice quality.

## 12. Dataset Handling

- Place CSV files in `datasets/`.
- Loader normalizes common columns and can compute `Yield` from `Production/Area` when missing.
- If data is missing for a crop at inference time, the system attempts scan/load and then synthetic fallback.

Current dataset files include crops like Rice, Maize, Banana, Mango, Groundnut, etc.

## 13. Troubleshooting

### `ModuleNotFoundError`

Install dependencies with the exact Python interpreter used to run the app:

```powershell
python -m pip install -r requirements.txt requests geopy
```

### App starts but predictions look generic

Possible reasons:

- API keys not configured (fallback values used).
- Crop dataset missing columns or sparse data.
- Synthetic fallback path used.

### Geocoding/API timeouts

- Ensure internet access.
- External services may rate-limit requests.
- Fallback values are used automatically when calls fail.

### SQLite issues

- Ensure write permissions in project folder.
- Delete/recreate `prototype_app.db` only if you intentionally want a fresh DB.

## 14. Security and Production Notes

Current app mode is development-oriented (`debug=True` in `app.py`).

For production:

- set `debug=False`,
- use a production WSGI server (e.g., gunicorn/waitress),
- set a strong `FLASK_SECRET`,
- move API keys to environment variables,
- add CSRF protection and stronger input hardening,
- enforce HTTPS and secure cookie/session settings.

## 15. Future Improvements

- Proper OpenLandMap GeoTIFF parsing for exact per-coordinate soil values.
- Background task queue for API refresh and model retraining.
- Unit/integration tests for routes and pipeline.
- Role-based admin panel for dataset management.
- Better model explainability (feature importance charts).
- Docker and CI/CD setup.

---

If you want, I can also add:

- a quick `make`-style command script for run/setup,
- a `requirements-dev.txt` + testing setup,
- a production deployment guide for Windows/Linux.
