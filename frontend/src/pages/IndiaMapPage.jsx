import React, { useEffect, useState } from 'react';
import { ArrowRight, Droplets, MapPin, Navigation, ZoomIn, ZoomOut } from 'lucide-react';
import { api } from '../api';
import { MONTH_NAMES, RISK_COLORS, RiskBadge } from '../components/RiskBadge';

export default function IndiaMapPage({ onSelectRegionForPrediction }) {
  const [year, setYear] = useState(2025);
  const [month, setMonth] = useState('all');
  const [mapData, setMapData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedState, setSelectedState] = useState('Rajasthan');
  const [hoveredState, setHoveredState] = useState(null);
  const [zoom, setZoom] = useState(1);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getMapData(year, month)
      .then((res) => {
        if (active) {
          setMapData(res);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [year, month]);

  const statesSvg = mapData?.map?.states || [];
  const stateStats = mapData?.state_stats || {};
  const activeStats = stateStats[selectedState];
  const hoverStats = hoveredState ? stateStats[hoveredState] : null;

  const getFillColor = (stateName) => {
    const info = stateStats[stateName];
    if (!info) return '#cbd5e1';
    return (RISK_COLORS[info.risk_category] || RISK_COLORS.Moderate).mapHex;
  };

  return (
    <div className="space-y-5">
      {/* Header & Controls */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">India-Wide Water Scarcity Risk Map</h2>
          <p className="text-sm text-slate-500">
            Click any Indian state or union territory to inspect regional hydrology, district risk levels, and forecasts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium focus:border-sky-500 focus:outline-none"
          >
            {Array.from({ length: 11 }, (_, i) => 2015 + i).map((y) => (
              <option key={y} value={y}>Year {y}</option>
            ))}
          </select>
          <select
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium focus:border-sky-500 focus:outline-none"
          >
            <option value="all">Annual Average</option>
            {MONTH_NAMES.map((mName, idx) => (
              <option key={mName} value={String(idx + 1)}>{mName}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Main Split View */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Interactive India SVG Map */}
        <div className="relative rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-7">
          {/* Legend + Zoom controls */}
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-slate-700">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 w-3 rounded-xs bg-[#22c55e]" /> Low Risk
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 w-3 rounded-xs bg-[#eab308]" /> Moderate Risk
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 w-3 rounded-xs bg-[#f97316]" /> High Risk
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 w-3 rounded-xs bg-[#ef4444]" /> Critical Risk
              </span>
            </div>

            <div className="flex items-center gap-1">
              <button
                onClick={() => setZoom((z) => Math.max(0.85, +(z - 0.15).toFixed(2)))}
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                title="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <button
                onClick={() => setZoom(1)}
                className="rounded-md border border-slate-200 px-2 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Reset
              </button>
              <button
                onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.15).toFixed(2)))}
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                title="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
            </div>
          </div>

          {loading ? (
            <div className="flex h-[520px] items-center justify-center">
              <div className="h-8 w-8 animate-spin rounded-full border-4 border-sky-600 border-t-transparent" />
            </div>
          ) : (
            <div className="relative overflow-auto rounded-lg bg-slate-50/70 p-2">
              <div
                className="mx-auto transition-transform duration-200"
                style={{ transform: `scale(${zoom})`, transformOrigin: 'top center' }}
              >
                <svg
                  viewBox={`0 0 ${mapData?.map?.width || 620} ${mapData?.map?.height || 687}`}
                  className="mx-auto max-h-[540px] w-full select-none"
                >
                  {statesSvg.map((st) => {
                    const isSelected = st.state === selectedState;
                    const isHovered = st.state === hoveredState;
                    return (
                      <path
                        key={st.state}
                        d={st.d}
                        fill={getFillColor(st.state)}
                        fillOpacity={isSelected ? 0.98 : isHovered ? 0.92 : 0.8}
                        stroke={isSelected ? '#0f172a' : '#ffffff'}
                        strokeWidth={isSelected ? 2.2 : isHovered ? 1.5 : 0.9}
                        className="cursor-pointer transition-all duration-150"
                        onClick={() => setSelectedState(st.state)}
                        onMouseEnter={() => setHoveredState(st.state)}
                        onMouseLeave={() => setHoveredState(null)}
                      />
                    );
                  })}
                </svg>
              </div>

              {/* Floating Hover Tooltip */}
              {hoveredState && (
                <div className="pointer-events-none absolute left-4 top-4 rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-md backdrop-blur">
                  <p className="font-bold text-slate-900">{hoveredState}</p>
                  {hoverStats ? (
                    <div className="mt-1 space-y-0.5 text-slate-600">
                      <p>Risk: <span className="font-semibold">{hoverStats.risk_category}</span> ({hoverStats.scarcity_probability}%)</p>
                      <p>Availability: <span className="font-semibold">{hoverStats.avg_availability}/100</span></p>
                      <p>GW Depth: <span className="font-semibold">{hoverStats.avg_gw} m</span></p>
                    </div>
                  ) : (
                    <p className="text-slate-400">Baseline monitored via neighboring basin</p>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Inspector Panel */}
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
          <div className="flex items-start justify-between border-b border-slate-100 pb-3">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-sky-600">
                <MapPin className="h-3.5 w-3.5" />
                Selected Region Profile
              </div>
              <h3 className="mt-0.5 text-xl font-bold text-slate-900">{selectedState}</h3>
            </div>
            {activeStats && <RiskBadge risk={activeStats.risk_category} size="lg" />}
          </div>

          {!activeStats ? (
            <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
              Detailed CGWB station telemetry for <span className="font-semibold">{selectedState}</span> is aggregated into adjacent river-basin subdivisions. Select a mainland state to view district-level statistics.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg bg-slate-50 p-3">
                  <span className="text-xs text-slate-500">Water Availability</span>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">{activeStats.avg_availability} / 100</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <span className="text-xs text-slate-500">Scarcity Probability</span>
                  <p className="mt-0.5 text-lg font-bold text-red-600">{activeStats.scarcity_probability}%</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <span className="text-xs text-slate-500">
                    {month === 'all' ? 'Annual Rainfall' : 'Monthly Rainfall'}
                  </span>
                  <p className="mt-0.5 text-lg font-bold text-sky-700">{activeStats.avg_rainfall} mm</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <span className="text-xs text-slate-500">Avg Groundwater Depth</span>
                  <p className="mt-0.5 text-lg font-bold text-amber-700">{activeStats.avg_gw} m bgl</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <span className="text-xs text-slate-500">Reservoir Storage</span>
                  <p className="mt-0.5 text-lg font-bold text-teal-700">{activeStats.avg_reservoir}%</p>
                </div>
                <div className="rounded-lg bg-sky-50 p-3">
                  <span className="text-xs text-sky-700">Next-Month Projection</span>
                  <p className="mt-0.5 text-lg font-bold text-sky-900">
                    {activeStats.predicted_next_availability} ({activeStats.predicted_next_risk})
                  </p>
                </div>
              </div>

              <button
                onClick={() =>
                  onSelectRegionForPrediction({
                    state: selectedState,
                    district: activeStats.districts?.[0]?.district || '',
                  })
                }
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-600 py-2 text-sm font-semibold text-white transition hover:bg-sky-500"
              >
                <Navigation className="h-4 w-4" />
                Run Full 3-Model Prediction for {selectedState}
                <ArrowRight className="h-4 w-4" />
              </button>

              {/* District Table */}
              <div>
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-600">
                  Monitored Districts in {selectedState} ({activeStats.districts?.length || 0})
                </h4>
                <div className="max-h-60 overflow-y-auto rounded-lg border border-slate-200">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-slate-100 text-slate-600">
                      <tr>
                        <th className="px-3 py-2 font-semibold">District</th>
                        <th className="px-2 py-2 font-semibold">Avail.</th>
                        <th className="px-2 py-2 font-semibold">GW (m)</th>
                        <th className="px-2 py-2 font-semibold">Risk</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(activeStats.districts || []).map((d) => (
                        <tr
                          key={d.district}
                          className="cursor-pointer hover:bg-sky-50/70"
                          onClick={() =>
                            onSelectRegionForPrediction({
                              state: selectedState,
                              district: d.district,
                            })
                          }
                        >
                          <td className="px-3 py-2 font-semibold text-slate-800">{d.district}</td>
                          <td className="px-2 py-2 font-mono">{d.avg_availability}</td>
                          <td className="px-2 py-2 font-mono">{d.avg_gw}</td>
                          <td className="px-2 py-2">
                            <RiskBadge risk={d.risk_category} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
