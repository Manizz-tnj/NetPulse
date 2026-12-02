import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { apiRequest, formatBps, formatUtcToLocal } from '../services/api';

interface ReportData {
  generated_at: string;
  window_hours: number;
  total_devices: number;
  alert_breakdown: Record<string, number>;
  device_reports: Array<{
    device_id: number;
    name: string;
    ip_address: string;
    device_type: string;
    current_status: string;
    sample_count: number;
    availability_pct: number | null;
    avg_latency_ms: number | null;
    max_latency_ms: number | null;
    avg_packet_loss_pct: number | null;
    avg_in_bps: number | null;
    avg_out_bps: number | null;
    alert_count: number;
  }>;
  simulation_reports: Array<{
    id: number;
    scenario_type: string;
    target_container: string;
    status: string;
    injected_at: string;
    detected_at: string | null;
    alert_generated_at: string | null;
    recovered_at: string | null;
    detection_delay_seconds: number | null;
    alert_delay_seconds: number | null;
    recovery_duration_seconds: number | null;
    monitoring_accuracy: string;
    notes: string | null;
  }>;
}

export function ReportsPage() {
  const [hours, setHours] = useState(24);
  const [report, setReport] = useState<ReportData | null>(null);

  const load = useCallback(async () => {
    const data = await apiRequest<ReportData>(`/reports?hours=${hours}`);
    setReport(data);
  }, [hours]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Availability, SLA & Simulation Accuracy Reports</h1>
          <p className="text-xs text-slate-400">
            Aggregated uptime, latency, bandwidth, and controlled failure detection timings.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <select value={hours} onChange={(e) => setHours(Number(e.target.value))} className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded">
            <option value={1}>Last 1 Hour</option>
            <option value={6}>Last 6 Hours</option>
            <option value={24}>Last 24 Hours</option>
            <option value={168}>Last 7 Days</option>
          </select>
          <button onClick={load} className="px-3 py-1.5 bg-[#111827] border border-[#1F2937] rounded flex items-center gap-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {report && (
        <>
          <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
            <div className="px-3 py-2 border-b border-[#1F2937] flex items-center justify-between text-xs">
              <span className="font-semibold uppercase text-slate-300">Device Availability & Performance Summary</span>
              <span className="font-mono text-[11px] text-slate-400">Generated: {formatUtcToLocal(report.generated_at)}</span>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="py-2 px-3">Device</th>
                  <th className="py-2 px-3">IP</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Samples</th>
                  <th className="py-2 px-3">Availability</th>
                  <th className="py-2 px-3">Avg / Max Latency</th>
                  <th className="py-2 px-3">Avg Loss</th>
                  <th className="py-2 px-3">Avg In / Out</th>
                  <th className="py-2 px-3">Alerts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937] font-mono tabular-nums">
                {report.device_reports.map((r) => (
                  <tr key={r.device_id}>
                    <td className="py-2 px-3 font-sans font-medium text-slate-200">{r.name}</td>
                    <td className="py-2 px-3 text-sky-400">{r.ip_address}</td>
                    <td className="py-2 px-3 font-sans"><StatusBadge status={r.current_status} /></td>
                    <td className="py-2 px-3">{r.sample_count}</td>
                    <td className="py-2 px-3 text-emerald-400">{r.availability_pct !== null ? `${r.availability_pct}%` : 'N/A'}</td>
                    <td className="py-2 px-3">
                      {r.avg_latency_ms !== null ? `${r.avg_latency_ms}ms` : 'N/A'} / {r.max_latency_ms !== null ? `${r.max_latency_ms}ms` : 'N/A'}
                    </td>
                    <td className="py-2 px-3">{r.avg_packet_loss_pct !== null ? `${r.avg_packet_loss_pct}%` : 'N/A'}</td>
                    <td className="py-2 px-3">{formatBps(r.avg_in_bps)} / {formatBps(r.avg_out_bps)}</td>
                    <td className="py-2 px-3">{r.alert_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
            <div className="px-3 py-2 border-b border-[#1F2937] text-xs font-semibold uppercase text-purple-300">
              LAB SIMULATION — Failure Detection & Recovery Accuracy Test Report
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="py-2 px-3">Injected Failure</th>
                  <th className="py-2 px-3">Target</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Injection Time</th>
                  <th className="py-2 px-3">Detection Time</th>
                  <th className="py-2 px-3">Alert Time</th>
                  <th className="py-2 px-3">Recovery Time</th>
                  <th className="py-2 px-3">Accuracy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937] font-mono text-[11px] tabular-nums">
                {report.simulation_reports.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="py-6 text-center text-slate-500 font-sans">
                      No lab failure simulations executed yet. Trigger a scenario in Fault Detection.
                    </td>
                  </tr>
                ) : (
                  report.simulation_reports.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 px-3 text-purple-300">{s.scenario_type}</td>
                      <td className="py-2 px-3">{s.target_container}</td>
                      <td className="py-2 px-3 font-sans"><StatusBadge status={s.status} /></td>
                      <td className="py-2 px-3">{formatUtcToLocal(s.injected_at)}</td>
                      <td className="py-2 px-3">{s.detection_delay_seconds !== null ? `+${s.detection_delay_seconds}s` : 'Pending'}</td>
                      <td className="py-2 px-3">{s.alert_delay_seconds !== null ? `+${s.alert_delay_seconds}s` : 'Pending'}</td>
                      <td className="py-2 px-3">{s.recovery_duration_seconds !== null ? `+${s.recovery_duration_seconds}s` : '—'}</td>
                      <td className="py-2 px-3 font-sans text-emerald-400">{s.monitoring_accuracy}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
