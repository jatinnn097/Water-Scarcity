import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  BrainCircuit,
  Droplets,
  FileText,
  LayoutDashboard,
  Map,
  Menu,
  X,
} from 'lucide-react';
import { api } from './api';
import DashboardPage from './pages/DashboardPage';
import PredictionPage from './pages/PredictionPage';
import IndiaMapPage from './pages/IndiaMapPage';
import AnalyticsPage from './pages/AnalyticsPage';
import ReportsPage from './pages/ReportsPage';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'predict', label: 'Scarcity Predictor', icon: BrainCircuit },
  { id: 'map', label: 'India Risk Map', icon: Map },
  { id: 'analytics', label: 'Historical Analytics', icon: BarChart3 },
  { id: 'reports', label: 'Prediction Reports', icon: FileText },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [dashboardData, setDashboardData] = useState(null);
  const [regions, setRegions] = useState(null);
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState('');
  const [prefillRegion, setPrefillRegion] = useState(null);

  useEffect(() => {
    Promise.all([api.getDashboard(), api.getRegions()])
      .then(([dash, regs]) => {
        setDashboardData(dash);
        setRegions(regs);
      })
      .catch((err) => {
        setApiError(err.message || 'Unable to connect to AquaPredict Flask API');
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSelectRegionForPrediction = (region) => {
    setPrefillRegion(region);
    setActiveTab('predict');
  };

  return (
    <div className="flex min-h-screen bg-[#f4f7fb] text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200/80 bg-slate-950 text-white lg:flex">
        <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-cyan-600 shadow-md">
            <Droplets className="h-6 w-6 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-extrabold tracking-tight text-white">AquaPredict</h1>
            <p className="text-[11px] font-medium text-sky-300">ML Water Scarcity AI</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-900 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 text-xs text-slate-400">
          <p className="font-semibold text-slate-300">Models Online</p>
          <p className="mt-1">• Random Forest</p>
          <p>• XGBoost + SHAP</p>
          <p>• LSTM (TensorFlow/Keras)</p>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileMenuOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-slate-950 text-white">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
              <div className="flex items-center gap-2.5">
                <Droplets className="h-6 w-6 text-sky-400" />
                <span className="text-base font-bold">AquaPredict</span>
              </div>
              <button onClick={() => setMobileMenuOpen(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <nav className="space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium ${
                      active ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-slate-900'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </button>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col overflow-x-hidden">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 py-3 backdrop-blur md:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-700 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-sky-600">
                Smart Water Scarcity Prediction System
              </span>
              <h2 className="text-sm font-bold text-slate-900">
                {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 sm:inline-flex">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              IMD + CGWB Pipeline Ready
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 md:p-6">
          {apiError && (
            <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              Backend connection error: {apiError}
            </div>
          )}

          {activeTab === 'dashboard' && (
            <DashboardPage data={dashboardData} loading={loading} onNavigate={setActiveTab} />
          )}
          {activeTab === 'predict' && (
            <PredictionPage regions={regions} prefillRegion={prefillRegion} />
          )}
          {activeTab === 'map' && (
            <IndiaMapPage onSelectRegionForPrediction={handleSelectRegionForPrediction} />
          )}
          {activeTab === 'analytics' && <AnalyticsPage regions={regions} />}
          {activeTab === 'reports' && (
            <ReportsPage onNavigateToPredict={() => setActiveTab('predict')} />
          )}
        </main>
      </div>
    </div>
  );
}
