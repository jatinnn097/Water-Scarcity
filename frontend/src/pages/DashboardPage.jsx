import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  CloudRain,
  Cpu,
  Database,
  Droplets,
  Gauge,
  MapPin,
  TrendingDown,
} from 'lucide-react';
import { RISK_COLORS, RiskBadge } from '../components/RiskBadge';

function KpiCard({ title, value, subtitle, icon: Icon, accentClass, badge }) {
  return (
    <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-xs transition hover:shadow-md">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-slate-900">{value}</p>
        </div>
        <div className={`rounded-lg p-2.5 ${accentClass}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
      <div className="mt-2.5 flex items-center justify-between text-xs text-slate-500">
        <span>{subtitle}</span>
        {badge}
      </div>
    </div>
  );
}

export default function DashboardPage({ data, loading, onNavigate }) {
  if (loading || !data) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-sky-600 border-t-transparent" />
          <p className="text-sm font-medium text-slate-600">Loading AquaPredict intelligence & ML metrics...</p>
        </div>
      </div>
    );
  }

  const {
    kpis,
    annual_trends,
    state_risk_summary,
    monthly_predictions,
    ml_performance,
    split_info,
    shap_global,
    eda_audit,
  } = data;

  const modelRows = [
    ml_performance?.random_forest,
    ml_performance?.xgboost,
    ml_performance?.lstm,
  ].filter(Boolean);

  const topRiskStates = state_risk_summary.slice(0, 14);
  const topShap = (shap_global || []).slice(0, 9);

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col gap-3 rounded-2xl bg-gradient-to-r from-slate-900 via-sky-950 to-cyan-900 p-6 text-white shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-cyan-300">
            <Activity className="h-4 w-4" />
            National Hydrological Intelligence & Forecasting
          </div>
          <h2 className="mt-1 text-2xl font-bold tracking-tight">
            India Water Scarcity Monitoring Dashboard
          </h2>
          <p className="mt-1 text-sm text-slate-300">
            Trained on real IMD Subdivision Rainfall (1901–2015) & CGWB Monitoring Wells (28,076 stations) with Random Forest, XGBoost & TensorFlow LSTM.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={() => onNavigate('predict')}
            className="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-sky-400"
          >
            Launch Scarcity Predictor
          </button>
          <button
            onClick={() => onNavigate('map')}
            className="rounded-lg border border-white/25 bg-white/10 px-4 py-2 text-sm font-semibold text-white backdrop-blur transition hover:bg-white/20"
          >
            Explore India Map
          </button>
        </div>
      </div>

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          title="Regions Monitored"
          value={kpis.total_regions}
          subtitle={`${kpis.total_states} States / UTs`}
          icon={MapPin}
          accentClass="bg-sky-50 text-sky-600"
        />
        <KpiCard
          title="High / Critical Risk"
          value={kpis.high_risk_regions}
          subtitle={`${Math.round((kpis.high_risk_regions / Math.max(kpis.total_regions, 1)) * 100)}% of districts`}
          icon={AlertTriangle}
          accentClass="bg-red-50 text-red-600"
        />
        <KpiCard
          title="Avg Monthly Rain"
          value={`${kpis.avg_rainfall_mm} mm`}
          subtitle={`Ref Year ${kpis.reference_year}`}
          icon={CloudRain}
          accentClass="bg-cyan-50 text-cyan-600"
        />
        <KpiCard
          title="Avg Groundwater"
          value={`${kpis.avg_groundwater_m} m`}
          subtitle="Depth below ground (bgl)"
          icon={TrendingDown}
          accentClass="bg-amber-50 text-amber-600"
        />
        <KpiCard
          title="Predicted Demand"
          value={`${Number(kpis.predicted_demand_mld).toLocaleString()} MLD`}
          subtitle="Projected daily total"
          icon={Gauge}
          accentClass="bg-indigo-50 text-indigo-600"
        />
        <KpiCard
          title="Water Availability"
          value={`${kpis.current_availability_index}/100`}
          subtitle="Composite index"
          icon={Droplets}
          accentClass="bg-emerald-50 text-emerald-600"
        />
      </div>

      {/* Primary Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Rainfall Trends Chart */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900">Historical Rainfall & Reservoir Trends</h3>
              <p className="text-xs text-slate-500">All-India annual rainfall (mm) vs reservoir storage (%)</p>
            </div>
            <span className="rounded-md bg-sky-50 px-2 py-1 text-xs font-semibold text-sky-700">1996–2025</span>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={annual_trends}>
                <defs>
                  <linearGradient id="rainFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#0284c7" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#0284c7" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis yAxisId="left" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="annual_rainfall_mm"
                  name="Annual Rainfall (mm)"
                  stroke="#0284c7"
                  strokeWidth={2}
                  fill="url(#rainFill)"
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="avg_reservoir_pct"
                  name="Reservoir Storage (%)"
                  stroke="#0d9488"
                  strokeWidth={2.2}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Groundwater Level Chart */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900">Groundwater Level Depletion Trend</h3>
              <p className="text-xs text-slate-500">Average depth below ground level (higher m bgl = deeper depletion)</p>
            </div>
            <span className="rounded-md bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-700">CGWB Calibrated</span>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={annual_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="avg_groundwater_m"
                  name="Avg GW Depth (m bgl)"
                  stroke="#d97706"
                  strokeWidth={2.5}
                  dot={{ r: 2.5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Water Consumption Trends */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900">Water Consumption Growth Trend</h3>
              <p className="text-xs text-slate-500">Mean regional daily water demand (MLD) driven by population & heat</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={annual_trends}>
                <defs>
                  <linearGradient id="consFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0.03} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="avg_consumption_mld"
                  name="Avg District Demand (MLD)"
                  stroke="#4f46e5"
                  strokeWidth={2.3}
                  fill="url(#consFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Monthly Water Availability Predictions */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900">Monthly Water Availability Predictions</h3>
              <p className="text-xs text-slate-500">12-month seasonal availability index vs projected demand (MLD)</p>
            </div>
            <span className="rounded-md bg-emerald-50 px-2 py-1 text-xs font-semibold text-emerald-700">2026 Forecast</span>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={monthly_predictions}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis yAxisId="left" domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar
                  yAxisId="left"
                  dataKey="predicted_availability"
                  name="Predicted Availability (0–100)"
                  fill="#0ea5e9"
                  radius={[4, 4, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="predicted_demand_mld"
                  name="Projected Demand (MLD)"
                  stroke="#f43f5e"
                  strokeWidth={2.2}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Region-wise Scarcity Risk Chart */}
      <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900">Region-wise Water Scarcity Risk (Top 14 Stressed States)</h3>
            <p className="text-xs text-slate-500">Mean scarcity probability (%) colored by risk classification</p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <RiskBadge risk="Critical" />
            <RiskBadge risk="High" />
            <RiskBadge risk="Moderate" />
            <RiskBadge risk="Low" />
          </div>
        </div>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={topRiskStates} margin={{ bottom: 25 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                dataKey="state"
                tick={{ fontSize: 10.5, fill: '#475569' }}
                angle={-22}
                textAnchor="end"
                interval={0}
              />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} />
              <Tooltip
                contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }}
                formatter={(v) => [`${v}%`, 'Scarcity Probability']}
              />
              <Bar dataKey="scarcity_probability" name="Scarcity Probability (%)" radius={[5, 5, 0, 0]}>
                {topRiskStates.map((entry, idx) => (
                  <Cell key={idx} fill={(RISK_COLORS[entry.risk_category] || RISK_COLORS.Moderate).hex} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* ML Performance Comparison + SHAP + Data Cleaning Audit */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Model Evaluation Table */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs xl:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="h-5 w-5 text-sky-600" />
              <div>
                <h3 className="text-base font-bold text-slate-900">ML Model Performance Benchmark</h3>
                <p className="text-xs text-slate-500">
                  Chronological holdout evaluation: Train {split_info?.train_period} ({split_info?.train_samples?.toLocaleString()} rows) → Test {split_info?.test_period} ({split_info?.test_samples?.toLocaleString()} rows)
                </p>
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                  <th className="px-3 py-2.5 font-semibold">Algorithm</th>
                  <th className="px-3 py-2.5 font-semibold">MAE</th>
                  <th className="px-3 py-2.5 font-semibold">RMSE</th>
                  <th className="px-3 py-2.5 font-semibold">R² Score</th>
                  <th className="px-3 py-2.5 font-semibold">Accuracy</th>
                  <th className="px-3 py-2.5 font-semibold">Precision</th>
                  <th className="px-3 py-2.5 font-semibold">Recall</th>
                  <th className="px-3 py-2.5 font-semibold">F1-Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {modelRows.map((m) => (
                  <tr key={m.name} className="hover:bg-slate-50/80">
                    <td className="px-3 py-3 font-semibold text-slate-900">{m.name}</td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-700">{m.mae}</td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-700">{m.rmse}</td>
                    <td className="px-3 py-3 font-mono text-xs font-semibold text-sky-700">{m.r2}</td>
                    <td className="px-3 py-3 font-mono text-xs font-semibold text-emerald-700">{m.accuracy}%</td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-700">{m.precision}%</td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-700">{m.recall}%</td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-700">{m.f1_score}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Data Cleaning & Pipeline Audit */}
          {eda_audit?.cleaning && (
            <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-700">
                <Database className="h-4 w-4 text-sky-600" />
                Real Dataset Cleaning & Leakage-Free Pipeline Audit
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <span className="text-slate-500">Integrated Records</span>
                  <p className="font-bold text-slate-900">{eda_audit.cleaning.total_integrated_records.toLocaleString()}</p>
                </div>
                <div>
                  <span className="text-slate-500">IMD Missing Imputed</span>
                  <p className="font-bold text-slate-900">{eda_audit.cleaning.imd_missing_values_imputed} → 0</p>
                </div>
                <div>
                  <span className="text-slate-500">CGWB Wells Processed</span>
                  <p className="font-bold text-slate-900">28,076 stations</p>
                </div>
                <div>
                  <span className="text-slate-500">LSTM Sequences</span>
                  <p className="font-bold text-slate-900">{split_info?.lstm_train_sequences?.toLocaleString()} train</p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Global SHAP Importance Chart */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs xl:col-span-5">
          <div className="mb-4">
            <h3 className="text-base font-bold text-slate-900">Global SHAP Feature Importance</h3>
            <p className="text-xs text-slate-500">Mean |SHAP| contribution share (%) driving water availability predictions</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topShap} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} unit="%" />
                <YAxis
                  dataKey="label"
                  type="category"
                  width={155}
                  tick={{ fontSize: 10.5, fill: '#334155' }}
                />
                <Tooltip
                  contentStyle={{ borderRadius: 10, borderColor: '#cbd5e1', fontSize: 12 }}
                  formatter={(v) => [`${v}%`, 'SHAP Share']}
                />
                <Bar dataKey="shap_share_pct" name="SHAP Share (%)" fill="#0284c7" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
