# AquaPredict – Smart Water Scarcity Prediction System

AquaPredict is a full-stack Machine Learning web application that forecasts regional water scarcity across India using real historical meteorological and hydrogeological datasets (IMD & CGWB).

## Project Structure

```text
aquapredict/
├── backend/
│   ├── app.py               # Flask REST API
│   ├── config.py            # Paths, IMD/CGWB state mappings, climate profiles
│   ├── data_processor.py    # Data cleaning, deduplication, EDA audit, feature engineering
│   ├── ml_pipeline.py       # RF, XGBoost, TensorFlow/Keras LSTM, SHAP explainability
│   ├── pdf_report.py        # ReportLab PDF report generator
│   ├── geo_builder.py       # India 2019 GeoJSON -> simplified SVG map builder
│   ├── db.py                # SQLite database layer (aquapredict.db)
│   └── saved_models/        # Persisted trained models (.joblib, .keras, metrics_summary.json)
├── data/
│   ├── imd_rainfall_1901_2015.csv
│   ├── cgwb_groundwater.csv
│   ├── imd_temp_1901_2017.csv
│   ├── india_states_2019.geojson
│   └── india_states_simplified.json
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── api.js
    │   ├── components/RiskBadge.jsx
    │   └── pages/
    │       ├── DashboardPage.jsx
    │       ├── PredictionPage.jsx
    │       ├── IndiaMapPage.jsx
    │       ├── AnalyticsPage.jsx
    │       └── ReportsPage.jsx
    └── package.json
```

## Datasets Used

1. **IMD Subdivision Rainfall (1901–2015)**: Monthly rainfall across 36 Indian meteorological subdivisions (`4,116` rows).
2. **CGWB Monitoring Wells (1996–2017)**: Quarterly depth-to-water-level measurements across `28,076` monitoring stations in `24` states and `522` districts.
3. **IMD Mean Seasonal Temperature**: Historical India temperature baseline.
4. **External CSV Upload**: Built-in `/api/upload-csv` endpoint to clean and ingest custom IMD/CGWB/India-WRIS CSV files.

## Machine Learning Pipeline

- **Zero-Leakage Chronological Split**: Trained on `1996–2011` (`22,080` samples) and evaluated on unseen future years `2012–2015` (`5,520` samples). Scalers and regional rainfall baselines are fit strictly on training data.
- **Models Implemented**:
  1. **Random Forest** (`RandomForestRegressor` & `RandomForestClassifier`)
  2. **XGBoost** (`XGBRegressor` & `XGBClassifier`)
  3. **LSTM Time-Series Forecaster** (2-layer TensorFlow/Keras LSTM over 12-month sliding sequences)
- **Explainability**: `shap.TreeExplainer` provides global feature importance rankings and per-prediction local driver explanations.

## Running Locally

### 1. Backend (Flask + ML)
```powershell
cd backend
.\venv\Scripts\python.exe app.py
```
Runs at `http://127.0.0.1:5000`. (Models are already trained and saved in `backend/saved_models/`; run `ml_pipeline.py` only if you want to retrain.)

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Runs at `http://localhost:5173` (proxying `/api` to Flask on port `5000`).
