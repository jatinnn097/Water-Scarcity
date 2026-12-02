import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckCircle2, FileSpreadsheet, Filter, Upload } from 'lucide-react';
import { api } from '../api';

export default function AnalyticsPage({ regions }) {
  const states = regions?.states || [];
  const districtsByState = regions?.districts_by_state || {};

  const [state, setState] = useState('All');
  const [district, setDistrict] = useState('All');
  const [yearFrom, setYearFrom] = useState(1996);
  const [yearTo, setYearTo] = useState(2025);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  const [uploadStatus, setUploadStatus] = useState(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    setDistrict('All');
  }, [state]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getAnalytics({ state, district, year_from: yearFrom, year_to: yearTo })
      .then((res) => {
        if (active) setAnalytics(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [state, district, yearFrom, yearTo]);

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const res = await api.uploadCsv(file);
      setUploadStatus(res);
    } catch (err) {
      setUploadStatus({ error: err.message });
    } finally {
      setUploading(false);
    }
  };

  const districts = state === 'All' ? [] : districtsByState[state] || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Historical Hydrological Analytics</h2>
          <p className="text-sm text-slate-500">
            Explore multi-decade IMD rainfall, CGWB groundwater depletion, seasonal scarcity cycles, and state-wise comparisons.
          </p>
        </div>

        {/* Filter Bar */}
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-2 shadow-xs">
          <Filter className="ml-1.5 h-4 w-4 text-slate-400" />
          <select
            value={state}
            onChange={(e) => setState(e.target.value)}
            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700"
          >
            <option value="All">All States (India)</option>
            {states.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <select
            value={district}
            disabled={state === 'All'}
            onChange={(e) => setDistrict(e.target.value)}
            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-50"
          >
            <option value="All">All Districts</option>
            {districts.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>

          <div className="flex items-center gap-1 text-xs">
            <input
              type="number"
              min={1996}
              max={2025}
              value={yearFrom}
              onChange={(e) => setYearFrom(Number(e.target.value))}
              className="w-16 rounded-lg border border-slate-200 px-2 py-1.5 text-center font-mono"
            />
            <span className="text-slate-400">–</span>
            <input
              type="number"
              min={1996}
              max={2025}
              value={yearTo}
              onChange={(e) => setYearTo(Number(e.target.value))}
              className="w-16 rounded-lg border border-slate-200 px-2 py-1.5 text-center font-mono"
            />
          </div>
        </div>
      </div>

      {loading || !analytics ? (
        <div className="flex h-80 items-center justify-center">
          <div className="h-9 w-9 animate-spin rounded-full border-4 border-sky-600 border-t-transparent" />
        </div>
      ) : (
        <>
          {/* 4 Core Historical Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Rainfall Patterns */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-base font-bold text-slate-900">Historical Rainfall Patterns</h3>
              <p className="mb-4 text-xs text-slate-500">Annual cumulative rainfall (mm) for selected scope</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={analytics.annual_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Area
                      type="monotone"
                      dataKey="annual_rainfall_mm"
                      name="Annual Rainfall (mm)"
                      stroke="#0284c7"
                      fill="#bae6fd"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Groundwater Depletion Trends */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-base font-bold text-slate-900">Groundwater Depletion Trends</h3>
              <p className="mb-4 text-xs text-slate-500">Mean water table depth (meters below ground level)</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={analytics.annual_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Line
                      type="monotone"
                      dataKey="avg_groundwater_m"
                      name="GW Depth (m bgl)"
                      stroke="#ea580c"
                      strokeWidth={2.5}
                      dot={{ r: 2.5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Water Consumption Growth */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-base font-bold text-slate-900">Water Consumption Growth</h3>
              <p className="mb-4 text-xs text-slate-500">Daily water demand (MLD) across years</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.annual_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="avg_consumption_mld" name="Demand (MLD)" fill="#4f46e5" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Seasonal Water Scarcity Patterns */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-base font-bold text-slate-900">Seasonal Water Scarcity Cycle</h3>
              <p className="mb-4 text-xs text-slate-500">Pre-monsoon peak scarcity vs monsoon recharge (Jan–Dec)</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={analytics.seasonal_patterns}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month_name" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar yAxisId="left" dataKey="avg_rainfall_mm" name="Monthly Rain (mm)" fill="#38bdf8" radius={[3, 3, 0, 0]} />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="avg_scarcity_prob"
                      name="Scarcity Prob (%)"
                      stroke="#ef4444"
                      strokeWidth={2.5}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* State-wise Comparison Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h3 className="mb-1 text-base font-bold text-slate-900">State-Wise Hydrological Comparison ({yearFrom}–{yearTo})</h3>
            <p className="mb-4 text-xs text-slate-500">Ranked by historical water scarcity probability</p>
            <div className="max-h-80 overflow-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-100 uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-2.5">State / UT</th>
                    <th className="px-4 py-2.5">Annual Rain (mm)</th>
                    <th className="px-4 py-2.5">Avg GW Depth (m)</th>
                    <th className="px-4 py-2.5">Avg Demand (MLD)</th>
                    <th className="px-4 py-2.5">Availability Index</th>
                    <th className="px-4 py-2.5">Scarcity Prob (%)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {analytics.state_comparison.map((row) => (
                    <tr key={row.state} className="hover:bg-slate-50">
                      <td className="px-4 py-2.5 font-semibold text-slate-900">{row.state}</td>
                      <td className="px-4 py-2.5 font-mono">{row.annual_rainfall_mm}</td>
                      <td className="px-4 py-2.5 font-mono">{row.avg_groundwater_m}</td>
                      <td className="px-4 py-2.5 font-mono">{row.avg_consumption_mld}</td>
                      <td className="px-4 py-2.5 font-mono font-semibold text-sky-700">{row.avg_availability}</td>
                      <td className="px-4 py-2.5 font-mono font-semibold text-rose-600">{row.scarcity_probability}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Custom CSV Ingestion Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <div className="rounded-lg bg-sky-50 p-2.5 text-sky-600">
                  <FileSpreadsheet className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Import External IMD / CGWB / India-WRIS CSV</h3>
                  <p className="text-xs text-slate-500">
                    Upload a CSV dataset to run automated Pandas deduplication, median missing-value imputation, and database ingestion.
                  </p>
                </div>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800">
                <Upload className="h-4 w-4" />
                {uploading ? 'Processing CSV...' : 'Upload CSV File'}
                <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
              </label>
            </div>

            {uploadStatus && (
              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                {uploadStatus.error ? (
                  <p className="text-red-600 font-semibold">{uploadStatus.error}</p>
                ) : (
                  <div className="flex flex-wrap items-center gap-4 text-slate-700">
                    <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                      <CheckCircle2 className="h-4 w-4" /> {uploadStatus.filename}
                    </span>
                    <span>Rows: <b>{uploadStatus.raw_rows}</b></span>
                    <span>Duplicates Removed: <b>{uploadStatus.duplicates_removed}</b></span>
                    <span>Missing Imputed: <b>{uploadStatus.missing_values_imputed}</b></span>
                    <span>Ingested to DB: <b>{uploadStatus.ingested_to_db}</b></span>
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
