import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  online: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  up: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  passed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  resolved: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  recovered: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  warning: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  degraded: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  acknowledged: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  critical: 'bg-red-500/15 text-red-400 border-red-500/30',
  offline: 'bg-red-500/15 text-red-400 border-red-500/30',
  down: 'bg-red-500/15 text-red-400 border-red-500/30',
  failed: 'bg-red-500/15 text-red-400 border-red-500/30',
  active: 'bg-red-500/15 text-red-400 border-red-500/30',
  unknown: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
};

const DOT_COLORS: Record<string, string> = {
  online: 'bg-emerald-400',
  up: 'bg-emerald-400',
  passed: 'bg-emerald-400',
  resolved: 'bg-emerald-400',
  recovered: 'bg-emerald-400',
  warning: 'bg-amber-400',
  degraded: 'bg-amber-400',
  acknowledged: 'bg-sky-400',
  critical: 'bg-red-400',
  offline: 'bg-red-400',
  down: 'bg-red-400',
  failed: 'bg-red-400',
  active: 'bg-red-400',
  unknown: 'bg-slate-400',
};

export function StatusBadge({ status }: { status: string }) {
  const key = (status || 'unknown').toLowerCase();
  const cls = STATUS_STYLES[key] || STATUS_STYLES.unknown;
  const dot = DOT_COLORS[key] || DOT_COLORS.unknown;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider border rounded ${cls}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
      {status}
    </span>
  );
}
