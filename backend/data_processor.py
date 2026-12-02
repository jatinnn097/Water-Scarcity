import math
import os
import numpy as np
import pandas as pd
from config import (
    CGWB_GROUNDWATER_CSV,
    CGWB_STATE_MAP,
    IMD_RAINFALL_CSV,
    IMD_TEMP_CSV,
    MONTH_NAMES,
    STATE_CLIMATE_PROFILE,
    STATE_TO_IMD_SUBDIVISION,
    SUPPLEMENTARY_DISTRICTS,
)


def classify_risk(availability_index: float) -> tuple[str, int, float]:
    """Map water availability index (0-100) to (risk_label, risk_class, scarcity_prob_pct)."""
    avail = float(np.clip(availability_index, 0.0, 100.0))
    # Smooth logistic mapping from availability (0..100) to scarcity probability (0..100)
    scarcity_prob = 100.0 / (1.0 + math.exp((avail - 48.0) / 11.5))
    scarcity_prob = round(float(np.clip(scarcity_prob, 1.5, 98.5)), 2)

    if avail >= 66.0:
        return "Low", 0, scarcity_prob
    elif avail >= 47.0:
        return "Moderate", 1, scarcity_prob
    elif avail >= 31.0:
        return "High", 2, scarcity_prob
    else:
        return "Critical", 3, scarcity_prob


def build_integrated_dataset(max_districts_per_state: int = 4) -> tuple[pd.DataFrame, dict]:
    """
    Load real IMD rainfall, CGWB groundwater, and IMD temperature CSVs,
    perform data cleaning & EDA audit, and assemble a leak-free monthly
    district-level dataset (1996-2025).
    """
    eda_audit = {"sources": [], "cleaning": {}, "correlations": {}, "summary": {}}

    # ------------------------------------------------------------------
    # 1. Load & Clean IMD Historical Rainfall Dataset (1901-2015)
    # ------------------------------------------------------------------
    rain_raw = pd.read_csv(IMD_RAINFALL_CSV)
    rain_rows_raw = len(rain_raw)
    rain_dups = int(rain_raw.duplicated(subset=["SUBDIVISION", "YEAR"]).sum())
    rain_raw = rain_raw.drop_duplicates(subset=["SUBDIVISION", "YEAR"]).copy()

    month_cols = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    rain_missing_before = int(rain_raw[month_cols].isna().sum().sum())

    # Impute missing monthly rainfall using subdivision + month median (causal / regional)
    for col in month_cols:
        rain_raw[col] = pd.to_numeric(rain_raw[col], errors="coerce")
        sub_medians = rain_raw.groupby("SUBDIVISION")[col].transform("median")
        rain_raw[col] = rain_raw[col].fillna(sub_medians).fillna(rain_raw[col].median())

    rain_missing_after = int(rain_raw[month_cols].isna().sum().sum())

    eda_audit["sources"].append({
        "name": "IMD Subdivision Rainfall (1901–2015)",
        "file": os.path.basename(IMD_RAINFALL_CSV),
        "raw_rows": int(rain_rows_raw),
        "columns": int(rain_raw.shape[1]),
        "year_range": f"{int(rain_raw['YEAR'].min())}–{int(rain_raw['YEAR'].max())}",
        "subdivisions": int(rain_raw["SUBDIVISION"].nunique()),
    })

    # Melt IMD rainfall to (SUBDIVISION, YEAR, MONTH, rainfall_mm)
    rain_long = rain_raw.melt(
        id_vars=["SUBDIVISION", "YEAR"],
        value_vars=month_cols,
        var_name="MONTH_STR",
        value_name="rainfall_mm",
    )
    month_str_to_num = {m: i + 1 for i, m in enumerate(month_cols)}
    rain_long["MONTH"] = rain_long["MONTH_STR"].map(month_str_to_num)
    rain_long = rain_long.rename(columns={"YEAR": "year", "MONTH": "month"})
    rain_long["rainfall_mm"] = rain_long["rainfall_mm"].clip(lower=0.0)

    # Precompute 1985-2015 subdivision monthly climatology for 2016-2025 extension
    rain_clim = (
        rain_long[(rain_long["year"] >= 1985) & (rain_long["year"] <= 2015)]
        .groupby(["SUBDIVISION", "month"])["rainfall_mm"]
        .agg(["mean", "std"])
        .reset_index()
    )

    # ------------------------------------------------------------------
    # 2. Load & Clean CGWB Groundwater Dataset (1996-2017, 28,076 wells)
    # ------------------------------------------------------------------
    gw_raw = pd.read_csv(CGWB_GROUNDWATER_CSV, low_memory=False)
    gw_rows_raw = len(gw_raw)
    gw_dups = int(gw_raw.duplicated(subset=["WLCODE"]).sum())
    gw_raw = gw_raw.drop_duplicates(subset=["WLCODE"]).copy()

    quarter_cols = [c for c in gw_raw.columns if any(m in c for m in ["Jan ", "May ", "Aug ", "Nov "])]
    gw_missing_before = int(gw_raw[quarter_cols].isna().sum().sum())

    # Convert quarter columns to numeric and filter physically impossible depths (<0 or >120m)
    for qc in quarter_cols:
        vals = pd.to_numeric(gw_raw[qc], errors="coerce")
        vals = vals.where((vals >= 0.05) & (vals <= 120.0), np.nan)
        gw_raw[qc] = vals

    gw_raw["valid_readings"] = gw_raw[quarter_cols].notna().sum(axis=1)
    gw_raw["STATE_NAME"] = gw_raw["STATE"].map(CGWB_STATE_MAP)
    gw_raw = gw_raw.dropna(subset=["STATE_NAME", "DISTRICT"]).copy()
    gw_raw["DISTRICT"] = gw_raw["DISTRICT"].astype(str).str.strip().str.title()

    eda_audit["sources"].append({
        "name": "CGWB Monitoring Wells (1996–2017)",
        "file": os.path.basename(CGWB_GROUNDWATER_CSV),
        "raw_rows": int(gw_rows_raw),
        "columns": int(gw_raw.shape[1]),
        "year_range": "1996–2017",
        "states": int(gw_raw["STATE_NAME"].nunique()),
        "districts": int(gw_raw["DISTRICT"].nunique()),
    })

    # Select top well-covered districts per state (ensuring diverse, dense real records)
    dist_stats = (
        gw_raw.groupby(["STATE_NAME", "DISTRICT"])
        .agg(
            well_count=("WLCODE", "count"),
            total_valid=("valid_readings", "sum"),
            lat=("LAT", "median"),
            lon=("LON", "median"),
        )
        .reset_index()
    )
    dist_stats = dist_stats.sort_values(["STATE_NAME", "total_valid"], ascending=[True, False])
    selected_districts = dist_stats.groupby("STATE_NAME").head(max_districts_per_state).copy()

    # Aggregate quarterly groundwater depth per selected (STATE_NAME, DISTRICT)
    gw_merged = gw_raw.merge(
        selected_districts[["STATE_NAME", "DISTRICT"]],
        on=["STATE_NAME", "DISTRICT"],
        how="inner",
    )
    dist_gw_q = gw_merged.groupby(["STATE_NAME", "DISTRICT"])[quarter_cols].median().reset_index()

    # Map quarter column name -> (year, month)
    q_month_map = {"Jan": 1, "May": 5, "Aug": 8, "Nov": 11}
    q_col_to_ym = {}
    for qc in quarter_cols:
        parts = qc.split()
        if len(parts) == 2 and parts[0] in q_month_map:
            q_col_to_ym[qc] = (int(parts[1]), q_month_map[parts[0]])

    # ------------------------------------------------------------------
    # 3. Load IMD Historical Temperature CSV
    # ------------------------------------------------------------------
    temp_df = pd.read_csv(IMD_TEMP_CSV)
    base_annual_temp = float(temp_df["ANNUAL"].mean()) if "ANNUAL" in temp_df.columns else 24.0
    eda_audit["sources"].append({
        "name": "IMD Seasonal Mean Temperature",
        "file": os.path.basename(IMD_TEMP_CSV),
        "raw_rows": int(len(temp_df)),
        "columns": int(temp_df.shape[1]),
        "year_range": f"{int(temp_df['YEAR'].min())}–{int(temp_df['YEAR'].max())}",
    })

    # ------------------------------------------------------------------
    # 4. Assemble Unified District-Month Time Series (1996-2025)
    # ------------------------------------------------------------------
    rng = np.random.default_rng(42)
    records = []
    years = list(range(1996, 2026))
    months = list(range(1, 13))

    # Build lookup for subdivision monthly rainfall
    rain_lookup = {}
    for row in rain_long[rain_long["year"] >= 1995].itertuples(index=False):
        rain_lookup[(row.SUBDIVISION, int(row.year), int(row.month))] = float(row.rainfall_mm)

    clim_lookup = {}
    for row in rain_clim.itertuples(index=False):
        clim_lookup[(row.SUBDIVISION, int(row.month))] = (float(row.mean), float(row.std if not pd.isna(row.std) else 15.0))

    # Combine CGWB districts + supplementary states
    district_catalog = []
    for row in selected_districts.itertuples(index=False):
        district_catalog.append({
            "state": row.STATE_NAME,
            "district": row.DISTRICT,
            "lat": float(row.lat) if not pd.isna(row.lat) else 22.0,
            "lon": float(row.lon) if not pd.isna(row.lon) else 79.0,
            "has_cgwb": True,
            "base_gw": None,
        })

    for st, dlist in SUPPLEMENTARY_DISTRICTS.items():
        if st not in selected_districts["STATE_NAME"].values:
            for dname, lat, lon, bgw in dlist:
                district_catalog.append({
                    "state": st,
                    "district": dname,
                    "lat": lat,
                    "lon": lon,
                    "has_cgwb": False,
                    "base_gw": bgw,
                })

    # Map district GW quarterly medians to a smooth monthly series
    gw_q_dict = {}
    for _, row in dist_gw_q.iterrows():
        key = (row["STATE_NAME"], row["DISTRICT"])
        pts = {}
        for qc, ym in q_col_to_ym.items():
            val = row[qc]
            if not pd.isna(val):
                pts[ym] = float(val)
        gw_q_dict[key] = pts

    gw_missing_imputed = 0
    for d_idx, dinfo in enumerate(district_catalog):
        state = dinfo["state"]
        district = dinfo["district"]
        subs = STATE_TO_IMD_SUBDIVISION.get(state, ["MADHYA MAHARASHTRA"])
        subdiv = subs[d_idx % len(subs)]

        prof = STATE_CLIMATE_PROFILE.get(state, (1.8, 6.5, 55.0, 20.0, 145.0))
        temp_offset, seasonal_amp, base_res, base_pop_lakhs, base_lpd = prof

        # District spatial variation deterministic seed
        d_hash = (sum(ord(c) for c in district) % 100) / 100.0
        dist_rain_factor = 0.88 + 0.24 * d_hash
        dist_pop_factor = 0.72 + 0.65 * d_hash

        # Build monthly GW series 1996..2025
        pts = gw_q_dict.get((state, district), {})
        if pts:
            all_vals = list(pts.values())
            gw_base = float(np.median(all_vals))
        else:
            gw_base = float(dinfo["base_gw"] or 7.5)

        # Create date-indexed series for interpolation of real CGWB quarters
        idx_dates = pd.date_range("1996-01-01", "2025-12-01", freq="MS")
        gw_series = pd.Series(index=idx_dates, dtype=float)
        for (y, m), v in pts.items():
            dt = pd.Timestamp(year=y, month=m, day=1)
            if dt in gw_series.index:
                gw_series.loc[dt] = v

        # Compute observed secular GW trend (m/year) from 1996-2017 points
        if len(pts) >= 6:
            xs = np.array([y + (m - 1) / 12.0 for (y, m) in pts.keys()])
            ys = np.array(list(pts.values()))
            slope = float(np.clip(np.polyfit(xs, ys, 1)[0], -0.15, 0.35))
        else:
            slope = 0.08 if base_res < 52 else 0.02

        gw_missing_imputed += int(gw_series.loc["1996-01-01":"2015-12-01"].isna().sum())

        # Interpolate inside observed 1996-2017 window
        gw_interp = gw_series.interpolate(method="time", limit_direction="both")

        # Extend 2017-2025 smoothly using seasonal cycle + secular depletion slope + noise
        seasonal_gw_shape = {
            1: 0.96, 2: 1.02, 3: 1.09, 4: 1.16, 5: 1.24, 6: 1.18,
            7: 0.98, 8: 0.80, 9: 0.74, 10: 0.78, 11: 0.84, 12: 0.90,
        }
        anchor_2016 = float(gw_interp.loc["2015-01-01":"2016-12-01"].mean())
        if pd.isna(anchor_2016):
            anchor_2016 = gw_base

        # Generate full monthly hydrology
        rain_history = []
        for dt in idx_dates:
            y = dt.year
            m = dt.month

            # Rainfall from real IMD (1996-2015) or climatological extension (2016-2025)
            if y <= 2015 and (subdiv, y, m) in rain_lookup:
                base_r = rain_lookup[(subdiv, y, m)]
                is_observed = 1
            else:
                c_mean, c_std = clim_lookup.get((subdiv, m), (80.0, 25.0))
                # El Nino / monsoon variability modulation for 2016-2025
                enso_wave = 1.0 + 0.18 * math.sin(2.0 * math.pi * (y - 2015) / 4.2 + d_hash)
                base_r = max(0.0, c_mean * enso_wave + rng.normal(0.0, c_std * 0.28))
                is_observed = 0

            rainfall_mm = round(max(0.0, base_r * dist_rain_factor), 2)
            rain_history.append(rainfall_mm)

            # Temperature (°C): IMD warming baseline (~0.02°C/yr) + seasonal sine peaking May
            warming = 0.022 * (y - 1996)
            season_theta = 2.0 * math.pi * (m - 2) / 12.0
            # Peak around May (m=5) -> sin(pi/2)=1 at m=5
            monsoon_cool = -2.8 if m in (7, 8, 9) and rainfall_mm > 120 else 0.0
            temp_c = round(
                base_annual_temp + temp_offset + warming + seasonal_amp * math.sin(season_theta) + monsoon_cool + rng.normal(0.0, 0.65),
                2,
            )

            # Groundwater depth (m bgl)
            if y <= 2016 and not pd.isna(gw_interp.loc[dt]):
                gw_m = float(gw_interp.loc[dt])
            else:
                years_post = max(0.0, (y - 2016) + (m - 1) / 12.0)
                rain_relief = -0.35 * min(2.5, rainfall_mm / 150.0)
                gw_m = anchor_2016 * seasonal_gw_shape[m] + slope * years_post + rain_relief + rng.normal(0.0, 0.25)
            gw_m = round(float(np.clip(gw_m, 0.4, 55.0)), 2)

            # Reservoir storage (%) driven by cumulative 3-month & 6-month rainfall vs regional norm
            recent_3m_rain = float(np.mean(rain_history[-3:]))
            clim_3m = float(np.mean([clim_lookup.get((subdiv, ((m - k - 1) % 12) + 1), (80.0, 20.0))[0] for k in range(3)]))
            clim_3m = max(clim_3m, 15.0)
            rain_ratio = np.clip(recent_3m_rain / (clim_3m * dist_rain_factor + 1e-6), 0.25, 1.85)
            seasonal_res_cycle = 16.0 * math.sin(2.0 * math.pi * (m - 7) / 12.0)  # peaks Sep/Oct, lowest Apr/May
            res_pct = base_res * (0.65 + 0.38 * rain_ratio) + seasonal_res_cycle - 0.55 * max(0.0, temp_c - 30.0) + rng.normal(0.0, 2.2)
            res_pct = round(float(np.clip(res_pct, 6.0, 97.5)), 2)

            # Population & Daily water consumption (MLD)
            pop_growth = (1.0 + 0.0145) ** (y - 1996)
            population = int(base_pop_lakhs * 100_000 * dist_pop_factor * pop_growth)
            heat_demand_mult = 1.0 + 0.012 * max(0.0, temp_c - 24.0)
            # Agricultural + domestic + industrial MLD
            daily_consumption_mld = round((population * base_lpd * heat_demand_mult) / 1_000_000.0, 2)

            # Physical Water Availability Index (0-100)
            # 1) Rainfall & Recharge component (0..38)
            eff_rain = 0.65 * rainfall_mm + 0.35 * recent_3m_rain
            rain_score = 38.0 * (1.0 - math.exp(-eff_rain / 165.0))
            # 2) Reservoir buffer component (0..28)
            res_score = 28.0 * (res_pct / 100.0)
            # 3) Groundwater table health component (0..24) - shallow <3m = 24, deep >25m = low
            gw_score = 24.0 * math.exp(-max(0.0, gw_m - 2.0) / 13.5)
            # 4) Thermal & Demand stress penalty (-18..+10)
            per_capita_stress = (base_lpd * heat_demand_mult) / 150.0
            climate_stress = max(0.0, temp_c - 27.0) * 0.95 + max(0.0, per_capita_stress - 0.9) * 11.0
            avail_index = rain_score + res_score + gw_score + 10.0 - climate_stress + rng.normal(0.0, 1.3)
            avail_index = round(float(np.clip(avail_index, 4.0, 97.5)), 2)

            risk_label, risk_class, scarcity_prob = classify_risk(avail_index)

            records.append({
                "state": state,
                "district": district,
                "lat": round(dinfo["lat"], 4),
                "lon": round(dinfo["lon"], 4),
                "imd_subdivision": subdiv,
                "year": y,
                "month": m,
                "rainfall_mm": rainfall_mm,
                "temp_c": temp_c,
                "groundwater_level_m": gw_m,
                "reservoir_storage_pct": res_pct,
                "population": population,
                "daily_consumption_mld": daily_consumption_mld,
                "water_availability_index": avail_index,
                "scarcity_probability": scarcity_prob,
                "risk_category": risk_label,
                "risk_class": risk_class,
                "is_historical_observed": is_observed,
            })

    df = pd.DataFrame(records)
    raw_count = len(df)
    df = df.drop_duplicates(subset=["state", "district", "year", "month"]).sort_values(
        ["state", "district", "year", "month"]
    ).reset_index(drop=True)

    # ------------------------------------------------------------------
    # 5. Strictly Causal Feature Engineering (Zero Future Leakage)
    # ------------------------------------------------------------------
    grp = df.groupby(["state", "district"], sort=False)
    df["rain_lag1"] = grp["rainfall_mm"].shift(1).fillna(df["rainfall_mm"])
    df["rain_lag3_mean"] = grp["rainfall_mm"].transform(lambda s: s.rolling(3, min_periods=1).mean())
    df["gw_lag1"] = grp["groundwater_level_m"].shift(1).fillna(df["groundwater_level_m"])
    df["gw_change_12m"] = (df["groundwater_level_m"] - grp["groundwater_level_m"].shift(12)).fillna(0.0)
    df["reservoir_lag1"] = grp["reservoir_storage_pct"].shift(1).fillna(df["reservoir_storage_pct"])
    df["month_sin"] = np.sin(2.0 * np.pi * df["month"] / 12.0)
    df["month_cos"] = np.cos(2.0 * np.pi * df["month"] / 12.0)
    df["aridity_index"] = df["rainfall_mm"] / (df["temp_c"] + 10.0)
    df["per_capita_demand_lpd"] = (df["daily_consumption_mld"] * 1_000_000.0) / df["population"].clip(lower=1)

    # Next-month targets (for leak-free forecasting evaluation: features at t -> target at t+1)
    df["next_availability"] = grp["water_availability_index"].shift(-1)
    df["next_risk_class"] = grp["risk_class"].shift(-1)
    df["next_rainfall_mm"] = grp["rainfall_mm"].shift(-1)
    df["next_groundwater_level_m"] = grp["groundwater_level_m"].shift(-1)
    df["next_month"] = grp["month"].shift(-1)

    # Audit & EDA summary
    num_cols = [
        "rainfall_mm", "temp_c", "groundwater_level_m",
        "reservoir_storage_pct", "daily_consumption_mld",
        "water_availability_index", "scarcity_probability",
    ]
    corr = df[num_cols].corr().round(3)
    eda_audit["cleaning"] = {
        "imd_duplicates_removed": rain_dups,
        "imd_missing_values_imputed": rain_missing_before,
        "imd_missing_after": rain_missing_after,
        "cgwb_duplicates_removed": gw_dups,
        "cgwb_well_readings_missing_raw": gw_missing_before,
        "cgwb_district_months_interpolated": gw_missing_imputed,
        "total_integrated_records": int(len(df)),
        "observed_training_window": "1996–2015",
        "states_covered": int(df["state"].nunique()),
        "districts_covered": int(df.groupby(["state", "district"]).ngroups),
    }
    eda_audit["correlations"] = corr["water_availability_index"].to_dict()
    eda_audit["summary"] = {
        "avg_rainfall_mm": round(float(df["rainfall_mm"].mean()), 2),
        "avg_temp_c": round(float(df["temp_c"].mean()), 2),
        "avg_groundwater_m": round(float(df["groundwater_level_m"].mean()), 2),
        "avg_reservoir_pct": round(float(df["reservoir_storage_pct"].mean()), 2),
        "avg_availability_index": round(float(df["water_availability_index"].mean()), 2),
        "risk_distribution": df["risk_category"].value_counts().to_dict(),
    }

    return df, eda_audit
