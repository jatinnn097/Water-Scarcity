import io
import json
import os
import pandas as pd
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

from config import MONTH_NAMES
from data_processor import classify_risk
from db import get_connection, get_metadata, init_db, log_prediction
from geo_builder import build_india_svg_map
from ml_pipeline import ModelService
from pdf_report import generate_prediction_pdf

app = Flask(__name__)
CORS(app)

model_service = ModelService()


def _ensure_ready():
    init_db()
    if model_service.artifacts is None:
        model_service.load()


@app.route("/api/health", methods=["GET"])
def health():
    _ensure_ready()
    return jsonify({
        "status": "ok",
        "models_loaded": model_service.artifacts is not None,
        "lstm_loaded": model_service.lstm_model is not None,
    })


@app.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    _ensure_ready()
    conn = get_connection()

    # Latest full year in DB (2025)
    latest_year_row = conn.execute("SELECT MAX(year) as max_y FROM historical_records").fetchone()
    latest_year = int(latest_year_row["max_y"]) if latest_year_row and latest_year_row["max_y"] else 2025

    kpi_row = conn.execute(
        """
        SELECT
            COUNT(DISTINCT state || '|' || district) AS total_regions,
            COUNT(DISTINCT state) AS total_states,
            ROUND(AVG(rainfall_mm), 2) AS avg_rainfall,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater,
            ROUND(SUM(daily_consumption_mld) / 12.0, 1) AS total_demand_mld,
            ROUND(AVG(water_availability_index), 2) AS avg_availability
        FROM historical_records
        WHERE year = ?
        """,
        (latest_year,),
    ).fetchone()

    high_risk_row = conn.execute(
        """
        SELECT COUNT(*) AS high_risk_count FROM (
            SELECT state, district, AVG(water_availability_index) AS avg_avail
            FROM historical_records
            WHERE year = ?
            GROUP BY state, district
            HAVING avg_avail < 47.0
        )
        """,
        (latest_year,),
    ).fetchone()

    # Annual trends (1996..2025)
    annual_rows = conn.execute(
        """
        SELECT
            year,
            ROUND(AVG(rainfall_mm) * 12.0, 1) AS annual_rainfall_mm,
            ROUND(AVG(rainfall_mm), 1) AS avg_monthly_rainfall_mm,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater_m,
            ROUND(AVG(daily_consumption_mld), 1) AS avg_consumption_mld,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir_pct
        FROM historical_records
        GROUP BY year
        ORDER BY year ASC
        """
    ).fetchall()

    # Region-wise (State) risk breakdown for latest year
    state_rows = conn.execute(
        """
        SELECT
            state,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(scarcity_probability), 1) AS avg_scarcity_prob,
            ROUND(AVG(rainfall_mm) * 12.0, 1) AS annual_rainfall_mm,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater_m,
            ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir_pct
        FROM historical_records
        WHERE year = ?
        GROUP BY state
        ORDER BY avg_scarcity_prob DESC
        """,
        (latest_year,),
    ).fetchall()

    # Monthly availability vs demand seasonal profile (next 12 months projection based on recent 3y + trend)
    monthly_rows = conn.execute(
        """
        SELECT
            month,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(scarcity_probability), 1) AS avg_scarcity_prob,
            ROUND(AVG(rainfall_mm), 1) AS avg_rainfall_mm,
            ROUND(AVG(daily_consumption_mld), 1) AS avg_demand_mld
        FROM historical_records
        WHERE year >= ?
        GROUP BY month
        ORDER BY month ASC
        """,
        (latest_year - 2,),
    ).fetchall()

    conn.close()

    state_risk_chart = []
    for r in state_rows:
        risk_cat, _, _ = classify_risk(r["avg_availability"])
        state_risk_chart.append({
            "state": r["state"],
            "avg_availability": r["avg_availability"],
            "scarcity_probability": r["avg_scarcity_prob"],
            "annual_rainfall_mm": r["annual_rainfall_mm"],
            "avg_groundwater_m": r["avg_groundwater_m"],
            "avg_reservoir_pct": r["avg_reservoir_pct"],
            "risk_category": risk_cat,
        })

    monthly_forecast = []
    for r in monthly_rows:
        m_idx = int(r["month"]) - 1
        # Apply slight 2026 climate demand projection
        proj_avail = round(max(5.0, float(r["avg_availability"]) - 0.8), 2)
        proj_demand = round(float(r["avg_demand_mld"]) * 1.022, 1)
        monthly_forecast.append({
            "month": MONTH_NAMES[m_idx],
            "month_num": int(r["month"]),
            "predicted_availability": proj_avail,
            "historical_availability": r["avg_availability"],
            "scarcity_probability": r["avg_scarcity_prob"],
            "avg_rainfall_mm": r["avg_rainfall_mm"],
            "predicted_demand_mld": proj_demand,
        })

    metrics_meta = model_service.metrics_summary or get_metadata("ml_metrics") or {}

    return jsonify({
        "kpis": {
            "total_regions": int(kpi_row["total_regions"]),
            "total_states": int(kpi_row["total_states"]),
            "high_risk_regions": int(high_risk_row["high_risk_count"]),
            "avg_rainfall_mm": float(kpi_row["avg_rainfall"]),
            "avg_groundwater_m": float(kpi_row["avg_groundwater"]),
            "predicted_demand_mld": round(float(kpi_row["total_demand_mld"]) * 1.025, 1),
            "current_availability_index": float(kpi_row["avg_availability"]),
            "reference_year": latest_year,
        },
        "annual_trends": [dict(r) for r in annual_rows],
        "state_risk_summary": state_risk_chart,
        "monthly_predictions": monthly_forecast,
        "ml_performance": metrics_meta.get("models", {}),
        "split_info": metrics_meta.get("split_info", {}),
        "shap_global": metrics_meta.get("shap_global", []),
        "eda_audit": metrics_meta.get("eda_audit", {}),
    })


@app.route("/api/regions", methods=["GET"])
def get_regions():
    _ensure_ready()
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT state, district FROM historical_records ORDER BY state ASC, district ASC"
    ).fetchall()
    conn.close()

    by_state = {}
    for r in rows:
        by_state.setdefault(r["state"], []).append(r["district"])

    return jsonify({
        "states": sorted(by_state.keys()),
        "districts_by_state": by_state,
    })


@app.route("/api/region-defaults", methods=["GET"])
def get_region_defaults():
    _ensure_ready()
    state = request.args.get("state", "Maharashtra")
    district = request.args.get("district", "")
    year = int(request.args.get("year", 2025))
    month = int(request.args.get("month", 5))

    conn = get_connection()
    if not district:
        drow = conn.execute(
            "SELECT district FROM historical_records WHERE state = ? LIMIT 1", (state,)
        ).fetchone()
        district = drow["district"] if drow else ""

    # Try exact year & month first
    row = conn.execute(
        """
        SELECT * FROM historical_records
        WHERE state = ? AND district = ? AND year = ? AND month = ?
        """,
        (state, district, year, month),
    ).fetchone()

    source_note = "Exact Historical Record"
    if not row:
        # Use latest available record for that state/district/month + population/temp projection
        row = conn.execute(
            """
            SELECT * FROM historical_records
            WHERE state = ? AND district = ? AND month = ?
            ORDER BY year DESC LIMIT 1
            """,
            (state, district, month),
        ).fetchone()
        if row:
            source_note = f"Projected from {row['year']} {MONTH_NAMES[month - 1]} Baseline"

    conn.close()
    if not row:
        return jsonify({"error": "Region not found"}), 404

    year_diff = max(0, year - int(row["year"]))
    pop = int(float(row["population"]) * ((1.0145) ** year_diff))
    consumption = round(float(row["daily_consumption_mld"]) * ((1.0155) ** year_diff), 2)
    temp_c = round(float(row["temp_c"]) + 0.022 * year_diff, 2)
    gw_m = round(float(row["groundwater_level_m"]) + 0.06 * year_diff, 2)

    return jsonify({
        "state": state,
        "district": district,
        "year": year,
        "month": month,
        "source_note": source_note,
        "inputs": {
            "rainfall_mm": float(row["rainfall_mm"]),
            "temp_c": temp_c,
            "groundwater_level_m": gw_m,
            "reservoir_storage_pct": float(row["reservoir_storage_pct"]),
            "population": pop,
            "daily_consumption_mld": consumption,
        },
    })


@app.route("/api/predict", methods=["POST"])
def run_prediction():
    _ensure_ready()
    data = request.get_json(force=True) or {}
    state = data.get("state", "Rajasthan")
    district = data.get("district", "Jaipur")
    year = int(data.get("year", 2026))
    month = int(data.get("month", 5))
    inputs = data.get("inputs", {})

    # Fetch trailing 12-month history for LSTM sequence & causal lags
    conn = get_connection()
    hist_rows = conn.execute(
        """
        SELECT year, month, rainfall_mm, temp_c, groundwater_level_m,
               reservoir_storage_pct, daily_consumption_mld, water_availability_index
        FROM historical_records
        WHERE state = ? AND district = ?
          AND (year < ? OR (year = ? AND month < ?))
        ORDER BY year DESC, month DESC
        LIMIT 13
        """,
        (state, district, year, year, month),
    ).fetchall()

    if len(hist_rows) < 12:
        hist_rows = conn.execute(
            """
            SELECT year, month, rainfall_mm, temp_c, groundwater_level_m,
                   reservoir_storage_pct, daily_consumption_mld, water_availability_index
            FROM historical_records
            WHERE state = ? AND district = ?
            ORDER BY year DESC, month DESC
            LIMIT 13
            """,
            (state, district),
        ).fetchall()
    conn.close()

    history_list = [dict(r) for r in hist_rows]
    result = model_service.predict(state, district, year, month, inputs, history_list)

    pred_id = log_prediction(
        state=state,
        district=district,
        year=year,
        month=month,
        inputs=inputs,
        predictions=result["models"],
        shap_data=result["shap_drivers"],
        risk=result["consensus"]["risk_category"],
        avail=result["consensus"]["predicted_availability"],
        prob=result["consensus"]["scarcity_probability"],
    )

    return jsonify({
        "prediction_id": pred_id,
        "state": state,
        "district": district,
        "year": year,
        "month": month,
        "inputs": inputs,
        **result,
    })


@app.route("/api/predictions/recent", methods=["GET"])
def recent_predictions():
    _ensure_ready()
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT id, created_at, state, district, year, month, inputs_json, predictions_json,
               shap_json, consensus_risk, consensus_availability, consensus_probability
        FROM predictions_history
        ORDER BY id DESC
        LIMIT 20
        """
    ).fetchall()
    conn.close()

    items = []
    for r in rows:
        items.append({
            "prediction_id": r["id"],
            "created_at": r["created_at"],
            "state": r["state"],
            "district": r["district"],
            "year": r["year"],
            "month": r["month"],
            "inputs": json.loads(r["inputs_json"]),
            "models": json.loads(r["predictions_json"]),
            "shap_drivers": json.loads(r["shap_json"]),
            "consensus": {
                "risk_category": r["consensus_risk"],
                "predicted_availability": r["consensus_availability"],
                "scarcity_probability": r["consensus_probability"],
            },
        })
    return jsonify({"predictions": items})


@app.route("/api/map-data", methods=["GET"])
def get_map_data():
    _ensure_ready()
    year = int(request.args.get("year", 2025))
    month = request.args.get("month", "all")

    svg_map = build_india_svg_map()
    conn = get_connection()

    if month != "all":
        m_num = int(month)
        state_stats = conn.execute(
            """
            SELECT
                state,
                ROUND(AVG(rainfall_mm), 1) AS avg_rainfall,
                ROUND(AVG(temp_c), 1) AS avg_temp,
                ROUND(AVG(groundwater_level_m), 2) AS avg_gw,
                ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir,
                ROUND(AVG(daily_consumption_mld), 1) AS avg_consumption,
                ROUND(AVG(water_availability_index), 2) AS avg_availability,
                ROUND(AVG(scarcity_probability), 1) AS scarcity_probability,
                COUNT(DISTINCT district) AS district_count
            FROM historical_records
            WHERE year = ? AND month = ?
            GROUP BY state
            """,
            (year, m_num),
        ).fetchall()
        dist_stats = conn.execute(
            """
            SELECT
                state, district, lat, lon,
                rainfall_mm AS avg_rainfall,
                groundwater_level_m AS avg_gw,
                reservoir_storage_pct AS avg_reservoir,
                water_availability_index AS avg_availability,
                scarcity_probability,
                risk_category
            FROM historical_records
            WHERE year = ? AND month = ?
            ORDER BY scarcity_probability DESC
            """,
            (year, m_num),
        ).fetchall()
    else:
        state_stats = conn.execute(
            """
            SELECT
                state,
                ROUND(AVG(rainfall_mm) * 12.0, 1) AS avg_rainfall,
                ROUND(AVG(temp_c), 1) AS avg_temp,
                ROUND(AVG(groundwater_level_m), 2) AS avg_gw,
                ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir,
                ROUND(AVG(daily_consumption_mld), 1) AS avg_consumption,
                ROUND(AVG(water_availability_index), 2) AS avg_availability,
                ROUND(AVG(scarcity_probability), 1) AS scarcity_probability,
                COUNT(DISTINCT district) AS district_count
            FROM historical_records
            WHERE year = ?
            GROUP BY state
            """,
            (year,),
        ).fetchall()
        dist_stats = conn.execute(
            """
            SELECT
                state, district,
                ROUND(AVG(lat), 3) AS lat,
                ROUND(AVG(lon), 3) AS lon,
                ROUND(AVG(rainfall_mm) * 12.0, 1) AS avg_rainfall,
                ROUND(AVG(groundwater_level_m), 2) AS avg_gw,
                ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir,
                ROUND(AVG(water_availability_index), 2) AS avg_availability,
                ROUND(AVG(scarcity_probability), 1) AS scarcity_probability
            FROM historical_records
            WHERE year = ?
            GROUP BY state, district
            ORDER BY scarcity_probability DESC
            """,
            (year,),
        ).fetchall()

    conn.close()

    districts_by_state = {}
    for d in dist_stats:
        dd = dict(d)
        dd["risk_category"] = dd.get("risk_category") or classify_risk(dd["avg_availability"])[0]
        districts_by_state.setdefault(dd["state"], []).append(dd)

    stats_by_state = {}
    for s in state_stats:
        sd = dict(s)
        risk_cat, _, _ = classify_risk(sd["avg_availability"])
        sd["risk_category"] = risk_cat
        sd["districts"] = districts_by_state.get(sd["state"], [])
        # Simple next-month forecast delta indicator
        sd["predicted_next_availability"] = round(max(4.0, sd["avg_availability"] - (1.2 if risk_cat in ("High", "Critical") else 0.4)), 2)
        sd["predicted_next_risk"] = classify_risk(sd["predicted_next_availability"])[0]
        stats_by_state[sd["state"]] = sd

    return jsonify({
        "map": svg_map,
        "state_stats": stats_by_state,
        "year": year,
        "month": month,
    })


@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    _ensure_ready()
    state = request.args.get("state", "All")
    district = request.args.get("district", "All")
    year_from = int(request.args.get("year_from", 1996))
    year_to = int(request.args.get("year_to", 2025))

    conn = get_connection()
    where = ["year >= ? AND year <= ?"]
    params = [year_from, year_to]
    if state != "All":
        where.append("state = ?")
        params.append(state)
    if district != "All":
        where.append("district = ?")
        params.append(district)
    where_sql = " AND ".join(where)

    annual_series = conn.execute(
        f"""
        SELECT
            year,
            ROUND(AVG(rainfall_mm) * 12.0, 1) AS annual_rainfall_mm,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater_m,
            ROUND(AVG(daily_consumption_mld), 1) AS avg_consumption_mld,
            ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir_pct,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(scarcity_probability), 1) AS scarcity_probability
        FROM historical_records
        WHERE {where_sql}
        GROUP BY year
        ORDER BY year ASC
        """,
        tuple(params),
    ).fetchall()

    seasonal_rows = conn.execute(
        f"""
        SELECT
            month,
            ROUND(AVG(rainfall_mm), 1) AS avg_rainfall_mm,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater_m,
            ROUND(AVG(scarcity_probability), 1) AS avg_scarcity_prob,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(temp_c), 1) AS avg_temp_c
        FROM historical_records
        WHERE {where_sql}
        GROUP BY month
        ORDER BY month ASC
        """,
        tuple(params),
    ).fetchall()

    state_comparison = conn.execute(
        """
        SELECT
            state,
            ROUND(AVG(rainfall_mm) * 12.0, 1) AS annual_rainfall_mm,
            ROUND(AVG(groundwater_level_m), 2) AS avg_groundwater_m,
            ROUND(AVG(daily_consumption_mld), 1) AS avg_consumption_mld,
            ROUND(AVG(water_availability_index), 2) AS avg_availability,
            ROUND(AVG(scarcity_probability), 1) AS scarcity_probability
        FROM historical_records
        WHERE year >= ? AND year <= ?
        GROUP BY state
        ORDER BY scarcity_probability DESC
        """,
        (year_from, year_to),
    ).fetchall()

    conn.close()

    seasonal_patterns = []
    for r in seasonal_rows:
        d = dict(r)
        d["month_name"] = MONTH_NAMES[int(r["month"]) - 1]
        seasonal_patterns.append(d)

    return jsonify({
        "filters": {"state": state, "district": district, "year_from": year_from, "year_to": year_to},
        "annual_series": [dict(r) for r in annual_series],
        "seasonal_patterns": seasonal_patterns,
        "state_comparison": [dict(r) for r in state_comparison],
    })


@app.route("/api/report/pdf", methods=["POST"])
def download_pdf_report():
    _ensure_ready()
    payload = request.get_json(force=True) or {}
    state = payload.get("state", "Maharashtra")
    district = payload.get("district", "")

    conn = get_connection()
    if district:
        hist = conn.execute(
            """
            SELECT
                year,
                ROUND(AVG(rainfall_mm), 1) AS avg_rainfall,
                ROUND(AVG(groundwater_level_m), 2) AS avg_gw,
                ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir,
                ROUND(AVG(water_availability_index), 1) AS avg_availability
            FROM historical_records
            WHERE state = ? AND district = ?
            GROUP BY year
            ORDER BY year ASC
            """,
            (state, district),
        ).fetchall()
    else:
        hist = conn.execute(
            """
            SELECT
                year,
                ROUND(AVG(rainfall_mm), 1) AS avg_rainfall,
                ROUND(AVG(groundwater_level_m), 2) AS avg_gw,
                ROUND(AVG(reservoir_storage_pct), 1) AS avg_reservoir,
                ROUND(AVG(water_availability_index), 1) AS avg_availability
            FROM historical_records
            WHERE state = ?
            GROUP BY year
            ORDER BY year ASC
            """,
            (state,),
        ).fetchall()
    conn.close()

    pdf_bytes = generate_prediction_pdf(payload, [dict(r) for r in hist])
    filename = f"AquaPredict_Report_{state.replace(' ', '_')}_{district.replace(' ', '_')}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/api/upload-csv", methods=["POST"])
def upload_custom_csv():
    """
    Supports CSV dataset upload (IMD/CGWB/India-WRIS format) with Pandas
    missing-value cleaning, deduplication, and optional SQLite ingestion.
    """
    _ensure_ready()
    if "file" not in request.files:
        return jsonify({"error": "No CSV file uploaded under field 'file'"}), 400

    f = request.files["file"]
    if not f.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a valid .csv file"}), 400

    df = pd.read_csv(f)
    raw_rows = int(len(df))
    dups = int(df.duplicated().sum())
    df = df.drop_duplicates()
    missing_before = int(df.isna().sum().sum())

    for col in df.select_dtypes(include="number").columns:
        df[col] = df[col].fillna(df[col].median())
    for col in df.select_dtypes(exclude="number").columns:
        df[col] = df[col].fillna("Unknown")

    required_cols = {"state", "district", "year", "month", "rainfall_mm", "temp_c", "groundwater_level_m", "reservoir_storage_pct", "population", "daily_consumption_mld"}
    lower_map = {c.lower().strip(): c for c in df.columns}
    ingested_rows = 0

    if required_cols.issubset(set(lower_map.keys())):
        import numpy as np
        conn = get_connection()
        for _, row in df.iterrows():
            r_mm = float(row[lower_map["rainfall_mm"]])
            t_c = float(row[lower_map["temp_c"]])
            gw_m = float(row[lower_map["groundwater_level_m"]])
            res_p = float(row[lower_map["reservoir_storage_pct"]])
            pop = int(row[lower_map["population"]])
            cons = float(row[lower_map["daily_consumption_mld"]])
            per_cap = (cons * 1_000_000.0) / max(pop, 1)
            avail = float(np.clip(
                38.0 * (1.0 - np.exp(-r_mm / 165.0))
                + 28.0 * (res_p / 100.0)
                + 24.0 * np.exp(-max(0.0, gw_m - 2.0) / 13.5)
                + 10.0 - max(0.0, t_c - 27.0) * 0.95 - max(0.0, (per_cap / 150.0) - 0.9) * 11.0,
                4.0, 97.5
            ))
            risk_cat, risk_cls, prob = classify_risk(avail)
            conn.execute(
                """
                INSERT OR REPLACE INTO historical_records
                (state, district, lat, lon, imd_subdivision, year, month,
                 rainfall_mm, temp_c, groundwater_level_m, reservoir_storage_pct,
                 population, daily_consumption_mld, water_availability_index,
                 scarcity_probability, risk_category, risk_class, is_historical_observed)
                VALUES (?, ?, 22.0, 79.0, 'CUSTOM_CSV', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    str(row[lower_map["state"]]).strip(),
                    str(row[lower_map["district"]]).strip(),
                    int(row[lower_map["year"]]),
                    int(row[lower_map["month"]]),
                    r_mm, t_c, gw_m, res_p, pop, cons,
                    round(avail, 2), prob, risk_cat, risk_cls,
                ),
            )
            ingested_rows += 1
        conn.commit()
        conn.close()

    return jsonify({
        "filename": f.filename,
        "raw_rows": raw_rows,
        "duplicates_removed": dups,
        "missing_values_imputed": missing_before,
        "columns": list(df.columns),
        "ingested_to_db": ingested_rows,
        "preview": df.head(5).to_dict(orient="records"),
    })


if __name__ == "__main__":
    _ensure_ready()
    app.run(host="127.0.0.1", port=5000, debug=False)
