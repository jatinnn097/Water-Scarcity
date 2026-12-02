import React, { useEffect, useState } from 'react';
import { Download, FileText, PlusCircle } from 'lucide-react';
import { api } from '../api';
import { MONTH_NAMES, RiskBadge } from '../components/RiskBadge';

export default function ReportsPage({ onNavigateToPredict }) {
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [downloadingId, setDownloadingId] = useState(null);

  useEffect(() => {
    api
      .getRecentPredictions()
      .then((res) => setPredictions(res.predictions || []))
      .finally(() => setLoading(false));
  }, []);

  const handleDownload = async (item) => {
    setDownloadingId(item.prediction_id);
    try {
      await api.downloadPdfReport({
        state: item.state,
        district: item.district,
        year: item.year,
        month: item.month,
        inputs: item.inputs,
        result: {
          models: item.models,
          consensus: item.consensus,
          shap_drivers: item.shap_drivers,
          explanation: `Ensemble water scarcity report for ${item.district}, ${item.state} (${MONTH_NAMES[item.month - 1]} ${item.year}).`,
          recommendations: [
            'Prioritize seasonal groundwater recharge and monitor extraction rates.',
            'Align agricultural crop planning with IMD seasonal rainfall forecasts.',
          ],
        },
      });
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Prediction Reports Archive</h2>
          <p className="text-sm text-slate-500">
            Export downloadable PDF water scarcity assessments containing inputs, RF/XGBoost/LSTM forecasts, SHAP drivers, and recommendations.
          </p>
        </div>
        <button
          onClick={onNavigateToPredict}
          className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
        >
          <PlusCircle className="h-4 w-4" />
          New Prediction Report
        </button>
      </div>

      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-sky-600 border-t-transparent" />
        </div>
      ) : predictions.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <FileText className="mx-auto h-10 w-10 text-slate-400" />
          <h3 className="mt-3 text-base font-bold text-slate-800">No Saved Prediction Reports Yet</h3>
          <p className="mt-1 text-sm text-slate-500">
            Run a prediction in the Scarcity Predictor tab to automatically log it here and generate a downloadable PDF report.
          </p>
          <button
            onClick={onNavigateToPredict}
            className="mt-4 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
          >
            Go to Prediction Engine
          </button>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Region</th>
                  <th className="px-4 py-3">Forecast Period</th>
                  <th className="px-4 py-3">Rainfall / GW</th>
                  <th className="px-4 py-3">Availability</th>
                  <th className="px-4 py-3">Scarcity Prob</th>
                  <th className="px-4 py-3">Risk</th>
                  <th className="px-4 py-3 text-right">PDF Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {predictions.map((item) => (
                  <tr key={item.prediction_id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{item.district}</p>
                      <p className="text-xs text-slate-500">{item.state}</p>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">
                      {MONTH_NAMES[(item.month - 1) % 12]} {item.year}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {item.inputs.rainfall_mm} mm / {item.inputs.groundwater_level_m} m
                    </td>
                    <td className="px-4 py-3 font-mono font-bold text-sky-700">
                      {item.consensus.predicted_availability} / 100
                    </td>
                    <td className="px-4 py-3 font-mono font-semibold text-slate-800">
                      {item.consensus.scarcity_probability}%
                    </td>
                    <td className="px-4 py-3">
                      <RiskBadge risk={item.consensus.risk_category} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleDownload(item)}
                        disabled={downloadingId === item.prediction_id}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        <Download className="h-3.5 w-3.5" />
                        {downloadingId === item.prediction_id ? 'Building...' : 'Download PDF'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
