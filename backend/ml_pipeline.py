import json
import os
import joblib
import numpy as np
import pandas as pd
import shap
import tensorflow as tf
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.preprocessing import OrdinalEncoder, StandardScaler
from tensorflow import keras
from xgboost import XGBClassifier, XGBRegressor

from config import MODELS_DIR, RISK_LABELS
from data_processor import build_integrated_dataset, classify_risk
from db import save_historical_dataframe, save_metadata

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

FEATURE_COLS = [
    "rainfall_mm",
    "temp_c",
    "groundwater_level_m",
    "reservoir_storage_pct",
    "population_millions",
    "daily_consumption_mld",
    "rain_lag1",
    "rain_lag3_mean",
    "gw_lag1",
    "gw_change_12m",
    "reservoir_lag1",
    "aridity_index",
    "per_capita_demand_lpd",
    "rain_anomaly_pct",
    "next_month_sin",
    "next_month_cos",
    "state_encoded",
]

FEATURE_LABELS = {
    "rainfall_mm": "Monthly Rainfall (mm)",
    "temp_c": "Avg Temperature (°C)",
    "groundwater_level_m": "Groundwater Depth (m bgl)",
    "reservoir_storage_pct": "Reservoir Storage (%)",
    "population_millions": "Population (Millions)",
    "daily_consumption_mld": "Daily Water Consumption (MLD)",
    "rain_lag1": "Prior Month Rainfall (mm)",
    "rain_lag3_mean": "3-Month Avg Rainfall (mm)",
    "gw_lag1": "Prior Month Groundwater (m)",
    "gw_change_12m": "12-Month GW Depletion (m)",
    "reservoir_lag1": "Prior Month Reservoir (%)",
    "aridity_index": "Aridity Index",
    "per_capita_demand_lpd": "Per-Capita Demand (LPD)",
    "rain_anomaly_pct": "Rainfall Anomaly (%)",
    "next_month_sin": "Seasonal Cycle (Sin)",
    "next_month_cos": "Seasonal Cycle (Cos)",
    "state_encoded": "State Hydrological Zone",
}

SEQ_COLS = [
    "rainfall_mm",
    "temp_c",
    "groundwater_level_m",
    "reservoir_storage_pct",
    "daily_consumption_mld",
    "water_availability_index",
    "month_sin",
    "month_cos",
]

SEQ_LEN = 12


def _eval_regression_and_class(y_true_avail, y_pred_avail, y_true_cls, y_pred_cls):
    mae = float(mean_absolute_error(y_true_avail, y_pred_avail))
    rmse = float(np.sqrt(mean_squared_error(y_true_avail, y_pred_avail)))
    r2 = float(r2_score(y_true_avail, y_pred_avail))

    acc = float(accuracy_score(y_true_cls, y_pred_cls))
    prec = float(precision_score(y_true_cls, y_pred_cls, average="weighted", zero_division=0))
    rec = float(recall_score(y_true_cls, y_pred_cls, average="weighted", zero_division=0))
    f1 = float(f1_score(y_true_cls, y_pred_cls, average="weighted", zero_division=0))

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "r2": round(r2, 4),
        "accuracy": round(acc * 100.0, 2),
        "precision": round(prec * 100.0, 2),
        "recall": round(rec * 100.0, 2),
        "f1_score": round(f1 * 100.0, 2),
    }


def train_and_save_all(force_retrain: bool = False):
    artifacts_path = os.path.join(MODELS_DIR, "ml_artifacts.joblib")
    lstm_path = os.path.join(MODELS_DIR, "lstm_forecaster.keras")
    metrics_path = os.path.join(MODELS_DIR, "metrics_summary.json")

    if not force_retrain and os.path.exists(artifacts_path) and os.path.exists(lstm_path) and os.path.exists(metrics_path):
        print("Saved ML models found. Skipping retraining.")
        return

    print("Step 1/6: Loading & cleaning real IMD + CGWB datasets...")
    df, eda_audit = build_integrated_dataset(max_districts_per_state=4)

    print("Step 2/6: Persisting cleaned historical records to SQLite...")
    save_historical_dataframe(df)

    # Filter strictly to observed real-overlap window (1996-2015) with valid next-month targets
    obs_df = df[(df["is_historical_observed"] == 1) & (df["next_availability"].notna())].copy()
    obs_df["population_millions"] = obs_df["population"] / 1_000_000.0
    obs_df["next_month_sin"] = np.sin(2.0 * np.pi * obs_df["next_month"] / 12.0)
    obs_df["next_month_cos"] = np.cos(2.0 * np.pi * obs_df["next_month"] / 12.0)

    # Strict chronological split: Train <= 2011, Test 2012-2015 (zero future leakage)
    train_mask = obs_df["year"] <= 2011
    test_mask = (obs_df["year"] >= 2012) & (obs_df["year"] <= 2015)

    # Compute regional monthly rainfall baseline ONLY from training split (no test leakage!)
    rain_baseline = (
        obs_df[train_mask]
        .groupby(["state", "month"])["rainfall_mm"]
        .mean()
        .to_dict()
    )

    def _compute_rain_anomaly(row):
        base = rain_baseline.get((row["state"], row["month"]), 50.0)
        base = max(base, 10.0)
        return float(np.clip(((row["rainfall_mm"] - base) / base) * 100.0, -100.0, 250.0))

    obs_df["rain_anomaly_pct"] = obs_df.apply(_compute_rain_anomaly, axis=1)

    state_encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    obs_df["state_encoded"] = state_encoder.fit_transform(obs_df[["state"]]).ravel()

    train_df = obs_df[train_mask].copy()
    test_df = obs_df[test_mask].copy()

    X_train = train_df[FEATURE_COLS].values
    X_test = test_df[FEATURE_COLS].values

    y_train_avail = train_df["next_availability"].values
    y_test_avail = test_df["next_availability"].values

    y_train_cls = train_df["next_risk_class"].astype(int).values
    y_test_cls = test_df["next_risk_class"].astype(int).values

    y_train_rain = train_df["next_rainfall_mm"].values
    y_test_rain = test_df["next_rainfall_mm"].values

    y_train_gw = train_df["next_groundwater_level_m"].values
    y_test_gw = test_df["next_groundwater_level_m"].values

    print(f"Train samples (1996–2011): {len(train_df)}, Test samples (2012–2015): {len(test_df)}")

    # ------------------------------------------------------------------
    # Step 3/6: Train Random Forest Regressor & Classifier
    # ------------------------------------------------------------------
    print("Step 3/6: Training Random Forest models...")
    rf_avail = RandomForestRegressor(
        n_estimators=120, max_depth=14, min_samples_leaf=4, random_state=42, n_jobs=-1
    )
    rf_avail.fit(X_train, y_train_avail)

    rf_clf = RandomForestClassifier(
        n_estimators=120, max_depth=14, min_samples_leaf=4, class_weight="balanced", random_state=42, n_jobs=-1
    )
    rf_clf.fit(X_train, y_train_cls)

    rf_rain = RandomForestRegressor(
        n_estimators=80, max_depth=12, min_samples_leaf=5, random_state=42, n_jobs=-1
    )
    rf_rain.fit(X_train, y_train_rain)

    rf_gw = RandomForestRegressor(
        n_estimators=80, max_depth=12, min_samples_leaf=5, random_state=42, n_jobs=-1
    )
    rf_gw.fit(X_train, y_train_gw)

    rf_pred_avail = np.clip(rf_avail.predict(X_test), 0.0, 100.0)
    rf_pred_cls = rf_clf.predict(X_test)
    rf_metrics = _eval_regression_and_class(y_test_avail, rf_pred_avail, y_test_cls, rf_pred_cls)
    rf_metrics["rain_mae"] = round(float(mean_absolute_error(y_test_rain, np.clip(rf_rain.predict(X_test), 0, None))), 2)
    rf_metrics["gw_mae"] = round(float(mean_absolute_error(y_test_gw, np.clip(rf_gw.predict(X_test), 0.2, 60))), 3)

    # ------------------------------------------------------------------
    # Step 4/6: Train XGBoost Regressor & Classifier
    # ------------------------------------------------------------------
    print("Step 4/6: Training XGBoost models...")
    xgb_avail = XGBRegressor(
        n_estimators=180, max_depth=6, learning_rate=0.06, subsample=0.85,
        colsample_bytree=0.85, random_state=42, n_jobs=-1, tree_method="hist"
    )
    xgb_avail.fit(X_train, y_train_avail)

    xgb_clf = XGBClassifier(
        n_estimators=180, max_depth=6, learning_rate=0.06, subsample=0.85,
        colsample_bytree=0.85, random_state=42, n_jobs=-1, tree_method="hist",
        eval_metric="mlogloss"
    )
    xgb_clf.fit(X_train, y_train_cls)

    xgb_rain = XGBRegressor(
        n_estimators=140, max_depth=5, learning_rate=0.06, subsample=0.85,
        colsample_bytree=0.85, random_state=42, n_jobs=-1, tree_method="hist"
    )
    xgb_rain.fit(X_train, y_train_rain)

    xgb_gw = XGBRegressor(
        n_estimators=140, max_depth=5, learning_rate=0.06, subsample=0.85,
        colsample_bytree=0.85, random_state=42, n_jobs=-1, tree_method="hist"
    )
    xgb_gw.fit(X_train, y_train_gw)

    xgb_pred_avail = np.clip(xgb_avail.predict(X_test), 0.0, 100.0)
    xgb_pred_cls = xgb_clf.predict(X_test)
    xgb_metrics = _eval_regression_and_class(y_test_avail, xgb_pred_avail, y_test_cls, xgb_pred_cls)
    xgb_metrics["rain_mae"] = round(float(mean_absolute_error(y_test_rain, np.clip(xgb_rain.predict(X_test), 0, None))), 2)
    xgb_metrics["gw_mae"] = round(float(mean_absolute_error(y_test_gw, np.clip(xgb_gw.predict(X_test), 0.2, 60))), 3)

    # ------------------------------------------------------------------
    # Step 5/6: Build & Train TensorFlow/Keras LSTM Time-Series Forecaster
    # ------------------------------------------------------------------
    print("Step 5/6: Training TensorFlow/Keras LSTM time-series model...")
    tf.keras.utils.set_random_seed(42)

    seq_scaler = StandardScaler()
    seq_scaler.fit(train_df[SEQ_COLS].values)

    target_cols = ["next_availability", "next_rainfall_mm", "next_groundwater_level_m"]
    target_scaler = StandardScaler()
    target_scaler.fit(train_df[target_cols].values)

    X_seq_train, y_seq_train = [], []
    X_seq_test, y_seq_test_raw, y_seq_test_cls = [], [], []

    for (_, _), g in obs_df.groupby(["state", "district"], sort=False):
        g = g.sort_values(["year", "month"]).reset_index(drop=True)
        feat_scaled = seq_scaler.transform(g[SEQ_COLS].values)
        targ_raw = g[target_cols].values
        targ_scaled = target_scaler.transform(targ_raw)
        years_arr = g["year"].values
        cls_arr = g["next_risk_class"].astype(int).values

        for i in range(SEQ_LEN - 1, len(g)):
            window = feat_scaled[i - SEQ_LEN + 1 : i + 1]
            target_year = years_arr[i]
            if target_year <= 2011:
                X_seq_train.append(window)
                y_seq_train.append(targ_scaled[i])
            elif 2012 <= target_year <= 2015:
                X_seq_test.append(window)
                y_seq_test_raw.append(targ_raw[i])
                y_seq_test_cls.append(cls_arr[i])

    X_seq_train = np.array(X_seq_train, dtype=np.float32)
    y_seq_train = np.array(y_seq_train, dtype=np.float32)
    X_seq_test = np.array(X_seq_test, dtype=np.float32)
    y_seq_test_raw = np.array(y_seq_test_raw, dtype=np.float32)
    y_seq_test_cls = np.array(y_seq_test_cls, dtype=np.int32)

    lstm_model = keras.Sequential([
        keras.layers.Input(shape=(SEQ_LEN, len(SEQ_COLS))),
        keras.layers.LSTM(64, return_sequences=True),
        keras.layers.Dropout(0.2),
        keras.layers.LSTM(32),
        keras.layers.Dropout(0.15),
        keras.layers.Dense(32, activation="relu"),
        keras.layers.Dense(3, activation="linear"),
    ])
    lstm_model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=0.0015),
        loss="mse",
        metrics=["mae"],
    )

    early_stop = keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=4, restore_best_weights=True
    )
    history = lstm_model.fit(
        X_seq_train,
        y_seq_train,
        validation_split=0.12,
        epochs=18,
        batch_size=128,
        callbacks=[early_stop],
        verbose=1,
    )

    lstm_pred_scaled = lstm_model.predict(X_seq_test, batch_size=256, verbose=0)
    lstm_pred_raw = target_scaler.inverse_transform(lstm_pred_scaled)
    lstm_pred_avail = np.clip(lstm_pred_raw[:, 0], 0.0, 100.0)
    lstm_pred_rain = np.clip(lstm_pred_raw[:, 1], 0.0, None)
    lstm_pred_gw = np.clip(lstm_pred_raw[:, 2], 0.2, 60.0)
    lstm_pred_cls = np.array([classify_risk(v)[1] for v in lstm_pred_avail], dtype=np.int32)

    lstm_metrics = _eval_regression_and_class(
        y_seq_test_raw[:, 0], lstm_pred_avail, y_seq_test_cls, lstm_pred_cls
    )
    lstm_metrics["rain_mae"] = round(float(mean_absolute_error(y_seq_test_raw[:, 1], lstm_pred_rain)), 2)
    lstm_metrics["gw_mae"] = round(float(mean_absolute_error(y_seq_test_raw[:, 2], lstm_pred_gw)), 3)

    # ------------------------------------------------------------------
    # Step 6/6: SHAP Explainability & Persistence
    # ------------------------------------------------------------------
    print("Step 6/6: Computing SHAP feature importance and saving artifacts...")
    explainer = shap.TreeExplainer(xgb_avail)
    sample_idx = np.random.default_rng(42).choice(len(X_test), size=min(400, len(X_test)), replace=False)
    shap_vals = explainer.shap_values(X_test[sample_idx])
    mean_abs_shap = np.abs(shap_vals).mean(axis=0)

    shap_global = []
    total_shap = float(mean_abs_shap.sum()) or 1.0
    for col, sv, rf_imp in zip(FEATURE_COLS, mean_abs_shap, rf_avail.feature_importances_):
        shap_global.append({
            "feature": col,
            "label": FEATURE_LABELS.get(col, col),
            "shap_importance": round(float(sv), 4),
            "shap_share_pct": round(float(sv / total_shap * 100.0), 2),
            "rf_importance_pct": round(float(rf_imp * 100.0), 2),
        })
    shap_global.sort(key=lambda x: x["shap_importance"], reverse=True)

    metrics_summary = {
        "split_info": {
            "train_period": "1996–2011",
            "test_period": "2012–2015",
            "train_samples": int(len(train_df)),
            "test_samples": int(len(test_df)),
            "lstm_train_sequences": int(len(X_seq_train)),
            "lstm_test_sequences": int(len(X_seq_test)),
            "lstm_epochs_trained": int(len(history.history["loss"])),
        },
        "models": {
            "random_forest": {"name": "Random Forest", **rf_metrics},
            "xgboost": {"name": "XGBoost", **xgb_metrics},
            "lstm": {"name": "LSTM (TensorFlow/Keras)", **lstm_metrics},
        },
        "shap_global": shap_global,
        "eda_audit": eda_audit,
    }

    artifacts = {
        "rf_avail": rf_avail,
        "rf_clf": rf_clf,
        "rf_rain": rf_rain,
        "rf_gw": rf_gw,
        "xgb_avail": xgb_avail,
        "xgb_clf": xgb_clf,
        "xgb_rain": xgb_rain,
        "xgb_gw": xgb_gw,
        "seq_scaler": seq_scaler,
        "target_scaler": target_scaler,
        "state_encoder": state_encoder,
        "rain_baseline": rain_baseline,
    }

    joblib.dump(artifacts, artifacts_path, compress=3)
    lstm_model.save(lstm_path)
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_summary, f, indent=2)

    save_metadata("ml_metrics", metrics_summary)
    print("ML Pipeline complete! Metrics summary:")
    print(json.dumps(metrics_summary["models"], indent=2))
    return metrics_summary


class ModelService:
    """Singleton loader and inference engine for RF, XGBoost, LSTM, and SHAP."""

    def __init__(self):
        self.artifacts = None
        self.lstm_model = None
        self.explainer = None
        self.metrics_summary = None

    def load(self):
        artifacts_path = os.path.join(MODELS_DIR, "ml_artifacts.joblib")
        lstm_path = os.path.join(MODELS_DIR, "lstm_forecaster.keras")
        metrics_path = os.path.join(MODELS_DIR, "metrics_summary.json")

        if not (os.path.exists(artifacts_path) and os.path.exists(lstm_path)):
            train_and_save_all()

        self.artifacts = joblib.load(artifacts_path)
        self.lstm_model = keras.models.load_model(lstm_path)
        self.explainer = shap.TreeExplainer(self.artifacts["xgb_avail"])
        with open(metrics_path, "r", encoding="utf-8") as f:
            self.metrics_summary = json.load(f)

    def predict(self, state: str, district: str, year: int, month: int, inputs: dict, history_rows: list[dict]):
        if self.artifacts is None:
            self.load()

        rainfall_mm = float(inputs["rainfall_mm"])
        temp_c = float(inputs["temp_c"])
        groundwater_level_m = float(inputs["groundwater_level_m"])
        reservoir_storage_pct = float(inputs["reservoir_storage_pct"])
        population = max(1000, int(float(inputs["population"])))
        daily_consumption_mld = float(inputs["daily_consumption_mld"])

        # Derive strictly causal lag features from trailing history_rows
        if history_rows:
            hist_sorted = sorted(history_rows, key=lambda r: (r["year"], r["month"]))
            rain_lag1 = float(hist_sorted[-1]["rainfall_mm"])
            rain_lag3_mean = float(np.mean([r["rainfall_mm"] for r in hist_sorted[-2:]] + [rainfall_mm]))
            gw_lag1 = float(hist_sorted[-1]["groundwater_level_m"])
            gw_12_ago = float(hist_sorted[-12]["groundwater_level_m"]) if len(hist_sorted) >= 12 else float(hist_sorted[0]["groundwater_level_m"])
            gw_change_12m = groundwater_level_m - gw_12_ago
            reservoir_lag1 = float(hist_sorted[-1]["reservoir_storage_pct"])
        else:
            rain_lag1 = rainfall_mm
            rain_lag3_mean = rainfall_mm
            gw_lag1 = groundwater_level_m
            gw_change_12m = 0.0
            reservoir_lag1 = reservoir_storage_pct

        rain_base = max(10.0, self.artifacts["rain_baseline"].get((state, month), 50.0))
        rain_anomaly_pct = float(np.clip(((rainfall_mm - rain_base) / rain_base) * 100.0, -100.0, 250.0))
        next_m = 1 if month == 12 else month + 1
        next_month_sin = float(np.sin(2.0 * np.pi * next_m / 12.0))
        next_month_cos = float(np.cos(2.0 * np.pi * next_m / 12.0))
        aridity_index = rainfall_mm / (temp_c + 10.0)
        per_capita_demand_lpd = (daily_consumption_mld * 1_000_000.0) / population
        state_enc = float(self.artifacts["state_encoder"].transform(pd.DataFrame([[state]], columns=["state"]))[0, 0])

        row_vec = np.array([[
            rainfall_mm,
            temp_c,
            groundwater_level_m,
            reservoir_storage_pct,
            population / 1_000_000.0,
            daily_consumption_mld,
            rain_lag1,
            rain_lag3_mean,
            gw_lag1,
            gw_change_12m,
            reservoir_lag1,
            aridity_index,
            per_capita_demand_lpd,
            rain_anomaly_pct,
            next_month_sin,
            next_month_cos,
            state_enc,
        ]], dtype=np.float64)

        # 1. Random Forest predictions
        rf_avail = float(np.clip(self.artifacts["rf_avail"].predict(row_vec)[0], 2.0, 98.0))
        rf_probs = self.artifacts["rf_clf"].predict_proba(row_vec)[0]
        rf_rain = float(np.clip(self.artifacts["rf_rain"].predict(row_vec)[0], 0.0, 1800.0))
        rf_gw = float(np.clip(self.artifacts["rf_gw"].predict(row_vec)[0], 0.3, 55.0))
        rf_risk_label, _, rf_scarcity_prob = classify_risk(rf_avail)
        # Blend classifier high+critical probability with continuous scarcity curve
        rf_cls_stress = float((rf_probs[2] + rf_probs[3]) * 100.0) if len(rf_probs) >= 4 else rf_scarcity_prob
        rf_prob = round(0.65 * rf_scarcity_prob + 0.35 * rf_cls_stress, 2)

        # 2. XGBoost predictions
        xgb_avail = float(np.clip(self.artifacts["xgb_avail"].predict(row_vec)[0], 2.0, 98.0))
        xgb_probs = self.artifacts["xgb_clf"].predict_proba(row_vec)[0]
        xgb_rain = float(np.clip(self.artifacts["xgb_rain"].predict(row_vec)[0], 0.0, 1800.0))
        xgb_gw = float(np.clip(self.artifacts["xgb_gw"].predict(row_vec)[0], 0.3, 55.0))
        xgb_risk_label, _, xgb_scarcity_prob = classify_risk(xgb_avail)
        xgb_cls_stress = float((xgb_probs[2] + xgb_probs[3]) * 100.0) if len(xgb_probs) >= 4 else xgb_scarcity_prob
        xgb_prob = round(0.65 * xgb_scarcity_prob + 0.35 * xgb_cls_stress, 2)

        # 3. LSTM time-series sequence prediction (11 prior months + current scenario row)
        # Estimate instantaneous availability for current month input to anchor the 12th LSTM step
        cur_avail_est = float(np.clip(
            38.0 * (1.0 - np.exp(-((0.65 * rainfall_mm + 0.35 * rain_lag3_mean) / 165.0)))
            + 28.0 * (reservoir_storage_pct / 100.0)
            + 24.0 * np.exp(-max(0.0, groundwater_level_m - 2.0) / 13.5)
            + 10.0 - max(0.0, temp_c - 27.0) * 0.95 - max(0.0, (per_capita_demand_lpd / 150.0) - 0.9) * 11.0,
            2.0, 98.0
        ))
        cur_seq_row = [
            rainfall_mm,
            temp_c,
            groundwater_level_m,
            reservoir_storage_pct,
            daily_consumption_mld,
            cur_avail_est,
            float(np.sin(2.0 * np.pi * month / 12.0)),
            float(np.cos(2.0 * np.pi * month / 12.0)),
        ]

        seq_rows = []
        if history_rows:
            hist_tail = sorted(history_rows, key=lambda r: (r["year"], r["month"]))[-(SEQ_LEN - 1):]
            for r in hist_tail:
                seq_rows.append([
                    float(r["rainfall_mm"]),
                    float(r["temp_c"]),
                    float(r["groundwater_level_m"]),
                    float(r["reservoir_storage_pct"]),
                    float(r["daily_consumption_mld"]),
                    float(r["water_availability_index"]),
                    float(np.sin(2.0 * np.pi * r["month"] / 12.0)),
                    float(np.cos(2.0 * np.pi * r["month"] / 12.0)),
                ])
        while len(seq_rows) < SEQ_LEN - 1:
            seq_rows.insert(0, cur_seq_row)
        seq_rows.append(cur_seq_row)

        seq_arr = self.artifacts["seq_scaler"].transform(np.array(seq_rows, dtype=np.float32))
        seq_arr = seq_arr.reshape(1, SEQ_LEN, len(SEQ_COLS))
        lstm_raw = self.artifacts["target_scaler"].inverse_transform(
            self.lstm_model.predict(seq_arr, verbose=0)
        )[0]
        lstm_avail = float(np.clip(lstm_raw[0], 2.0, 98.0))
        lstm_rain = float(np.clip(lstm_raw[1], 0.0, 1800.0))
        lstm_gw = float(np.clip(lstm_raw[2], 0.3, 55.0))
        lstm_risk_label, _, lstm_prob = classify_risk(lstm_avail)

        # Live SHAP explanation for this exact input
        shap_local_vals = self.explainer.shap_values(row_vec)[0]
        shap_drivers = []
        for idx, col in enumerate(FEATURE_COLS):
            val = float(row_vec[0, idx])
            sv = float(shap_local_vals[idx])
            shap_drivers.append({
                "feature": col,
                "label": FEATURE_LABELS.get(col, col),
                "value": round(val, 2),
                "shap_impact": round(sv, 3),
                "direction": "increases_availability" if sv >= 0 else "increases_scarcity",
            })
        shap_drivers.sort(key=lambda d: abs(d["shap_impact"]), reverse=True)

        # Consensus ensemble summary
        consensus_avail = round((rf_avail + xgb_avail + lstm_avail) / 3.0, 2)
        consensus_risk, _, consensus_prob_base = classify_risk(consensus_avail)
        consensus_prob = round((rf_prob + xgb_prob + lstm_prob) / 3.0, 2)

        # Build human-readable explanation & recommendations
        neg_factors = [d for d in shap_drivers if d["shap_impact"] < -0.3][:3]
        pos_factors = [d for d in shap_drivers if d["shap_impact"] > 0.3][:2]

        explanation_parts = [
            f"For {district}, {state} ({year}-{month:02d}), the ensemble projects a water availability index of {consensus_avail}/100 ({consensus_risk} Risk, {consensus_prob}% scarcity probability)."
        ]
        if neg_factors:
            drivers_txt = ", ".join(f"{d['label']} ({d['value']}, impact {d['shap_impact']:+.2f})" for d in neg_factors)
            explanation_parts.append(f"Primary stress drivers reducing availability: {drivers_txt}.")
        if pos_factors:
            pos_txt = ", ".join(f"{d['label']} ({d['value']}, impact {d['shap_impact']:+.2f})" for d in pos_factors)
            explanation_parts.append(f"Mitigating buffers supporting supply: {pos_txt}.")

        recommendations = _generate_recommendations(
            consensus_risk, rainfall_mm, groundwater_level_m, reservoir_storage_pct, daily_consumption_mld, population
        )

        return {
            "models": {
                "random_forest": {
                    "name": "Random Forest",
                    "predicted_availability": round(rf_avail, 2),
                    "scarcity_probability": rf_prob,
                    "risk_category": rf_risk_label,
                    "predicted_future_rainfall_mm": round(rf_rain, 1),
                    "expected_groundwater_level_m": round(rf_gw, 2),
                },
                "xgboost": {
                    "name": "XGBoost",
                    "predicted_availability": round(xgb_avail, 2),
                    "scarcity_probability": xgb_prob,
                    "risk_category": xgb_risk_label,
                    "predicted_future_rainfall_mm": round(xgb_rain, 1),
                    "expected_groundwater_level_m": round(xgb_gw, 2),
                },
                "lstm": {
                    "name": "LSTM (Time-Series)",
                    "predicted_availability": round(lstm_avail, 2),
                    "scarcity_probability": lstm_prob,
                    "risk_category": lstm_risk_label,
                    "predicted_future_rainfall_mm": round(lstm_rain, 1),
                    "expected_groundwater_level_m": round(lstm_gw, 2),
                },
            },
            "consensus": {
                "predicted_availability": consensus_avail,
                "scarcity_probability": consensus_prob,
                "risk_category": consensus_risk,
                "predicted_future_rainfall_mm": round((rf_rain + xgb_rain + lstm_rain) / 3.0, 1),
                "expected_groundwater_level_m": round((rf_gw + xgb_gw + lstm_gw) / 3.0, 2),
            },
            "shap_drivers": shap_drivers[:10],
            "explanation": " ".join(explanation_parts),
            "recommendations": recommendations,
        }


def _generate_recommendations(risk, rainfall_mm, gw_m, res_pct, consumption_mld, population):
    recs = []
    if risk in ("Critical", "High"):
        recs.append("Activate drought contingency allocation and prioritize potable municipal supply over water-intensive cropping.")
    if gw_m > 10.0:
        recs.append(f"Groundwater table is deep ({gw_m:.1f} m bgl); enforce borewell extraction limits and deploy artificial aquifer recharge (check dams & percolation tanks).")
    if res_pct < 45.0:
        recs.append(f"Reservoir storage is stressed ({res_pct:.1f}%); implement micro-irrigation (drip/sprinkler) subsidies and evaporation-retardation covers.")
    if rainfall_mm < 50.0:
        recs.append("Low seasonal precipitation detected; mandate urban rainwater harvesting and greywater recycling for industrial cooling.")
    per_cap = (consumption_mld * 1_000_000.0) / max(population, 1)
    if per_cap > 160.0:
        recs.append(f"High per-capita demand ({per_cap:.0f} LPD); introduce tiered water tariffs and smart leak-detection metering in urban distribution.")
    if not recs:
        recs.append("Maintain seasonal watershed monitoring, desilt local tanks ahead of monsoon, and preserve sustainable groundwater recharge buffers.")
    return recs


if __name__ == "__main__":
    train_and_save_all(force_retrain=True)
