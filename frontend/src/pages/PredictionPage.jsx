import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertCircle,
  Brain,
  CheckCircle2,
  Download,
  RefreshCw,
  Sliders,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import { MONTH_NAMES, RISK_COLORS, RiskBadge } from '../components/RiskBadge';

export default function PredictionPage({ regions, prefillRegion }) {
  const states = regions?.states || [];
  const districtsByState = regions?.districts_by_state || {};

  const [state, setState] = useState(prefillRegion?.state || 'Rajasthan');
  const [district, setDistrict] = useState(prefillRegion?.district || '');
  const [year, setYear] = useState(2026);
  const [month, setMonth] = useState(5);

  const [inputs, setInputs] = useState({
    rainfall_mm: 18.5,
    temp_c: 38.4,
    groundwater_level_m: 16.2,
    reservoir_storage_pct: 28.0,
    population: 3200000,
    daily_consumption_mld: 485.0,
  });
  const [sourceNote, setSourceNote] = useState('');
  const [loadingDefaults, setLoadingDefaults] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (prefillRegion?.state) {
      setState(prefillRegion.state);
      const list = districtsByState[prefillRegion.state] || [];
      setDistrict(prefillRegion.district || list[0] || '');
    }
  }, [prefillRegion, districtsByState]);

  useEffect(() => {
    if (!states.length) return;
    const list = districtsByState[state] || [];
    if (list.length && !list.includes(district)) {
      setDistrict(list[0]);
    }
  }, [state, states, districtsByState]);

  const handleFetchDefaults = async (targetState = state, targetDistrict = district, targetYear = year, targetMonth = month) => {
    if (!targetState) return;
    setLoadingDefaults(true);
    setError('');
    try {
      const res = await api.getRegionDefaults(targetState, targetDistrict, targetYear, targetMonth);
      setInputs(res.inputs);
      setSourceNote(res.source_note);
      if (res.district && res.district !== targetDistrict) {
        setDistrict(res.district);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoadingDefaults(false);
    }
  };

  useEffect(() => {
    if (state && district) {
      handleFetchDefaults(state, district, year, month);
    }
  }, [state, district, year, month]);

  const handleRunPrediction = async (e) => {
    e.preventDefault();
    setPredicting(true);
    setError('');
    try {
      const res = await api.predict({ state, district, year: Number(year), month: Number(month), inputs });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setPredicting(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!result) return;
    setDownloadingPdf(true);
    try {
      await api.downloadPdfReport({
        state,
        district,
        year,
        month,
        inputs,
        result,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const districts = districtsByState[state] || [];

  const comparisonChartData = result
    ? [
        {
          model: 'Random Forest',
          availability: result.models.random_forest.predicted_availability,
          scarcity: result.models.random_forest.scarcity_probability,
        },
        {
          model: 'XGBoost',
          availability: result.models.xgboost.predicted_availability,
          scarcity: result.models.xgboost.scarcity_probability,
        },
        {
          model: 'LSTM',
          availability: result.models.lstm.predicted_availability,
          scarcity: result.models.lstm.scarcity_probability,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Water Scarcity Prediction Engine</h2>
          <p className="text-sm text-slate-500">
            Compare Random Forest, XGBoost, and TensorFlow LSTM predictions with live SHAP explainability.
          </p>
        </div>
        {result && (
          <button
            onClick={handleDownloadPdf}
            disabled={downloadingPdf}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-slate-800 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloadingPdf ? 'Generating PDF...' : 'Download PDF Report'}
          </button>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Input Panel */}
        <form
          onSubmit={handleRunPrediction}
          className="space-y-4 rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs lg:col-span-5"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-sky-600" />
              <h3 className="text-sm font-bold uppercase tracking-wider text-slate-800">Region & Parameters</h3>
            </div>
            <button
              type="button"
              onClick={() => handleFetchDefaults()}
              disabled={loadingDefaults}
              className="inline-flex items-center gap-1.5 rounded-md bg-sky-50 px-2.5 py-1 text-xs font-semibold text-sky-700 hover:bg-sky-100"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingDefaults ? 'animate-spin' : ''}`} />
              Retrieve Baseline
            </button>
          </div>

          {sourceNote && (
            <p className="rounded-md bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
              Loaded baseline: <span className="font-semibold text-slate-800">{sourceNote}</span>
            </p>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">State / UT</label>
              <select
                value={state}
                onChange={(e) => setState(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
              >
                {states.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">District</label>
              <select
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
              >
                {districts.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Year</label>
              <input
                type="number"
                min={1996}
                max={2035}
                value={year}
                onChange={(e) => setYear(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Month</label>
              <select
                value={month}
                onChange={(e) => setMonth(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
              >
                {MONTH_NAMES.map((mName, idx) => (
                  <option key={mName} value={idx + 1}>{mName}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-3 pt-1">
            <div>
              <div className="flex justify-between text-xs">
                <label className="font-semibold text-slate-700">Rainfall (mm)</label>
                <span className="font-mono font-semibold text-sky-700">{inputs.rainfall_mm} mm</span>
              </div>
              <input
                type="range"
                min={0}
                max={600}
                step={0.5}
                value={inputs.rainfall_mm}
                onChange={(e) => setInputs({ ...inputs, rainfall_mm: Number(e.target.value) })}
                className="mt-1 w-full accent-sky-600"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs">
                <label className="font-semibold text-slate-700">Average Temperature (°C)</label>
                <span className="font-mono font-semibold text-amber-700">{inputs.temp_c} °C</span>
              </div>
              <input
                type="range"
                min={5}
                max={48}
                step={0.1}
                value={inputs.temp_c}
                onChange={(e) => setInputs({ ...inputs, temp_c: Number(e.target.value) })}
                className="mt-1 w-full accent-amber-600"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs">
                <label className="font-semibold text-slate-700">Groundwater Depth (m bgl)</label>
                <span className="font-mono font-semibold text-orange-700">{inputs.groundwater_level_m} m</span>
              </div>
              <input
                type="range"
                min={0.5}
                max={45}
                step={0.1}
                value={inputs.groundwater_level_m}
                onChange={(e) => setInputs({ ...inputs, groundwater_level_m: Number(e.target.value) })}
                className="mt-1 w-full accent-orange-600"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs">
                <label className="font-semibold text-slate-700">Reservoir Storage (%)</label>
                <span className="font-mono font-semibold text-teal-700">{inputs.reservoir_storage_pct}%</span>
              </div>
              <input
                type="range"
                min={5}
                max={100}
                step={0.5}
                value={inputs.reservoir_storage_pct}
                onChange={(e) => setInputs({ ...inputs, reservoir_storage_pct: Number(e.target.value) })}
                className="mt-1 w-full accent-teal-600"
              />
            </div>

            <div className="grid grid-cols-2 gap-3 pt-1">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Population</label>
                <input
                  type="number"
                  min={10000}
                  value={inputs.population}
                  onChange={(e) => setInputs({ ...inputs, population: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-sky-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Daily Demand (MLD)</label>
                <input
                  type="number"
                  min={1}
                  step="any"
                  value={inputs.daily_consumption_mld}
                  onChange={(e) => setInputs({ ...inputs, daily_consumption_mld: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-sky-500 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={predicting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-sky-600 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-sky-500 disabled:opacity-60"
          >
            <Brain className="h-4 w-4" />
            {predicting ? 'Running RF + XGBoost + LSTM...' : 'Predict Water Scarcity'}
          </button>
        </form>

        {/* Right Output Panel */}
        <div className="space-y-5 lg:col-span-7">
          {!result ? (
            <div className="flex h-full min-h-[420px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/60 p-8 text-center">
              <Sparkles className="h-10 w-10 text-sky-500" />
              <h3 className="mt-3 text-base font-bold text-slate-800">Ready to Run Multi-Model Forecasting</h3>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                Select any Indian state & district, adjust climate or demand parameters if desired, and click{' '}
                <span className="font-semibold text-sky-700">Predict Water Scarcity</span> to compare Random Forest, XGBoost, and LSTM forecasts with SHAP explanations.
              </p>
            </div>
          ) : (
            <>
              {/* Consensus Hero Card */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Ensemble Consensus Forecast • {result.district}, {result.state} ({MONTH_NAMES[result.month - 1]} {result.year})
                    </p>
                    <div className="mt-2 flex items-center gap-3">
                      <RiskBadge risk={result.consensus.risk_category} size="lg" />
                      <span className="text-2xl font-extrabold text-slate-900">
                        {result.consensus.scarcity_probability}% Scarcity Probability
                      </span>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-slate-500">Predicted Availability</p>
                    <p className="text-2xl font-extrabold text-sky-700">
                      {result.consensus.predicted_availability} <span className="text-sm font-normal text-slate-500">/ 100</span>
                    </p>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-3">
                  <div>
                    <span className="text-slate-500">Predicted Next-Month Rain</span>
                    <p className="mt-0.5 text-sm font-bold text-slate-900">
                      {result.consensus.predicted_future_rainfall_mm} mm
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Expected Groundwater Depth</span>
                    <p className="mt-0.5 text-sm font-bold text-slate-900">
                      {result.consensus.expected_groundwater_level_m} m bgl
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Ensemble Agreement</span>
                    <p className="mt-0.5 text-sm font-bold text-emerald-700">3 / 3 Models Active</p>
                  </div>
                </div>
              </div>

              {/* 3 Model Comparison Cards */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {['random_forest', 'xgboost', 'lstm'].map((key) => {
                  const m = result.models[key];
                  return (
                    <div key={key} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-bold text-slate-900">{m.name}</h4>
                        <RiskBadge risk={m.risk_category} />
                      </div>
                      <div className="mt-3 space-y-1.5 text-xs">
                        <div className="flex justify-between">
                          <span className="text-slate-500">Availability</span>
                          <span className="font-bold text-slate-900">{m.predicted_availability} / 100</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Scarcity Prob</span>
                          <span className="font-bold text-slate-900">{m.scarcity_probability}%</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Future Rain</span>
                          <span className="font-semibold text-sky-700">{m.predicted_future_rainfall_mm} mm</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Expected GW</span>
                          <span className="font-semibold text-amber-700">{m.expected_groundwater_level_m} m</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Model Comparison Chart & SHAP Waterfall */}
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <h4 className="mb-3 text-sm font-bold text-slate-900">Algorithm Prediction Comparison</h4>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={comparisonChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Bar dataKey="availability" name="Availability Index" fill="#0284c7" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="scarcity" name="Scarcity Prob (%)" fill="#f97316" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <h4 className="mb-3 text-sm font-bold text-slate-900">SHAP Factor Impact (Availability Delta)</h4>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={result.shap_drivers.slice(0, 7)} layout="vertical" margin={{ left: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis type="number" tick={{ fontSize: 10 }} />
                        <YAxis dataKey="label" type="category" width={130} tick={{ fontSize: 10 }} />
                        <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                        <Bar dataKey="shap_impact" name="SHAP Impact" radius={[0, 3, 3, 0]}>
                          {result.shap_drivers.slice(0, 7).map((entry, idx) => (
                            <Cell key={idx} fill={entry.shap_impact >= 0 ? '#10b981' : '#ef4444'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Explanation & Recommendations */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
                <h4 className="text-sm font-bold text-slate-900">Prediction Explanation & Action Plan</h4>
                <p className="text-sm leading-relaxed text-slate-700">{result.explanation}</p>
                <div className="space-y-2 pt-1">
                  {result.recommendations.map((rec, i) => (
                    <div key={i} className="flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
                      <span>{rec}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
