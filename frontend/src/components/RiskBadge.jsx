import React from 'react';

export const RISK_COLORS = {
  Low: {
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
    dot: 'bg-emerald-500',
    hex: '#10b981',
    mapHex: '#22c55e',
  },
  Moderate: {
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    border: 'border-amber-200',
    dot: 'bg-amber-500',
    hex: '#f59e0b',
    mapHex: '#eab308',
  },
  High: {
    bg: 'bg-orange-50',
    text: 'text-orange-700',
    border: 'border-orange-200',
    dot: 'bg-orange-500',
    hex: '#f97316',
    mapHex: '#f97316',
  },
  Critical: {
    bg: 'bg-red-50',
    text: 'text-red-700',
    border: 'border-red-200',
    dot: 'bg-red-500',
    hex: '#ef4444',
    mapHex: '#ef4444',
  },
};

export const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

export function RiskBadge({ risk, size = 'sm' }) {
  const style = RISK_COLORS[risk] || RISK_COLORS.Moderate;
  const pad = size === 'lg' ? 'px-3 py-1 text-sm' : 'px-2.5 py-0.5 text-xs';
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${style.bg} ${style.text} ${style.border} ${pad}`}
    >
      <span className={`h-2 w-2 rounded-full ${style.dot}`} />
      {risk} Risk
    </span>
  );
}
