const API_BASE = '/api';

async function requestJson(url, options = {}) {
  const res = await fetch(`${API_BASE}${url}`, options);
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Request failed with ${res.status}`);
  }
  return res.json();
}

export const api = {
  health: () => requestJson('/health'),
  getDashboard: () => requestJson('/dashboard'),
  getRegions: () => requestJson('/regions'),
  getRegionDefaults: (state, district, year, month) =>
    requestJson(
      `/region-defaults?state=${encodeURIComponent(state)}&district=${encodeURIComponent(
        district || ''
      )}&year=${year}&month=${month}`
    ),
  predict: (payload) =>
    requestJson('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getRecentPredictions: () => requestJson('/predictions/recent'),
  getMapData: (year = 2025, month = 'all') =>
    requestJson(`/map-data?year=${year}&month=${month}`),
  getAnalytics: ({ state = 'All', district = 'All', year_from = 1996, year_to = 2025 }) =>
    requestJson(
      `/analytics?state=${encodeURIComponent(state)}&district=${encodeURIComponent(
        district
      )}&year_from=${year_from}&year_to=${year_to}`
    ),
  downloadPdfReport: async (payload) => {
    const res = await fetch(`${API_BASE}/report/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to generate PDF report');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `AquaPredict_${(payload.state || 'Region').replace(/\s+/g, '_')}_${(
      payload.district || 'Report'
    ).replace(/\s+/g, '_')}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
  uploadCsv: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/upload-csv`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(errText || 'CSV upload failed');
    }
    return res.json();
  },
};
