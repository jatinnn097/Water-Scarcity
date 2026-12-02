import json
import sqlite3
from config import DB_PATH


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS historical_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state TEXT NOT NULL,
            district TEXT NOT NULL,
            lat REAL,
            lon REAL,
            imd_subdivision TEXT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            rainfall_mm REAL NOT NULL,
            temp_c REAL NOT NULL,
            groundwater_level_m REAL NOT NULL,
            reservoir_storage_pct REAL NOT NULL,
            population INTEGER NOT NULL,
            daily_consumption_mld REAL NOT NULL,
            water_availability_index REAL NOT NULL,
            scarcity_probability REAL NOT NULL,
            risk_category TEXT NOT NULL,
            risk_class INTEGER NOT NULL,
            is_historical_observed INTEGER NOT NULL DEFAULT 1,
            UNIQUE(state, district, year, month)
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_hist_state_dist_ym
        ON historical_records(state, district, year, month)
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS predictions_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            state TEXT NOT NULL,
            district TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            inputs_json TEXT NOT NULL,
            predictions_json TEXT NOT NULL,
            shap_json TEXT NOT NULL,
            consensus_risk TEXT NOT NULL,
            consensus_availability REAL NOT NULL,
            consensus_probability REAL NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS metadata_store (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def save_historical_dataframe(df):
    init_db()
    conn = get_connection()
    cols = [
        "state", "district", "lat", "lon", "imd_subdivision", "year", "month",
        "rainfall_mm", "temp_c", "groundwater_level_m", "reservoir_storage_pct",
        "population", "daily_consumption_mld", "water_availability_index",
        "scarcity_probability", "risk_category", "risk_class", "is_historical_observed",
    ]
    df_to_save = df[cols].copy()
    conn.execute("DELETE FROM historical_records")
    df_to_save.to_sql("historical_records", conn, if_exists="append", index=False)
    conn.commit()
    conn.close()


def save_metadata(key: str, data: dict):
    init_db()
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO metadata_store (key, value_json, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = CURRENT_TIMESTAMP
        """,
        (key, json.dumps(data)),
    )
    conn.commit()
    conn.close()


def get_metadata(key: str):
    init_db()
    conn = get_connection()
    row = conn.execute("SELECT value_json FROM metadata_store WHERE key = ?", (key,)).fetchone()
    conn.close()
    if row:
        return json.loads(row["value_json"])
    return None


def log_prediction(state, district, year, month, inputs, predictions, shap_data, risk, avail, prob):
    init_db()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO predictions_history
        (state, district, year, month, inputs_json, predictions_json, shap_json,
         consensus_risk, consensus_availability, consensus_probability)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            state, district, int(year), int(month),
            json.dumps(inputs), json.dumps(predictions), json.dumps(shap_data),
            risk, float(avail), float(prob),
        ),
    )
    pred_id = cur.lastrowid
    conn.commit()
    conn.close()
    return pred_id
