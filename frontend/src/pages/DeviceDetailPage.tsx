import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ArrowLeft, Stethoscope } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatBps, formatUtcToLocal } from '../services/api';
import { Device, DiagnosticResult, MetricPoint, NetworkInterface } from '../types';

export function DeviceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { subscribe } = useLiveUpdates();
  const [device, setDevice] = useState<Device | null>(null);
  const [metrics, setMetrics] = useState<MetricPoint[]>([]);
  const [interfaces, setInterfaces] = useState<NetworkInterface[]>([]);
  const [diag, setDiag] = useState<DiagnosticResult | null>(null);
  const [runningDiag, setRunningDiag] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    const [d, m, ifaces] = await Promise.all([
      apiRequest<Device>(`/devices/${id}`),
      apiRequest<MetricPoint[]>(`/metrics?device_id=${id}&minutes=30&limit=120`),
      apiRequest<NetworkInterface[]>(`/interfaces?device_id=${id}`),
    ]);
    setDevice(d);
    setMetrics(m);
    setInterfaces(ifaces);
  }, [id]);

  useEffect(() => {
    load();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update') load();
    });
  }, [load, subscribe]);

  const handleRunDiag = async () => {
    if (!device) return;
    setRunningDiag(true);
    try {
      const res = await apiRequest<DiagnosticResult>('/diagnostics/run', {
        method: 'POST',
        body: JSON.stringify({ device_id: device.id }),
      });
      setDiag(res);
    } finally {
      setRunningDiag(false);
    }
  };

  if (!device) {
    return <div className="text-xs text-slate-400">Loading device telemetry...</div>;
  }

  const chartData = metrics.map((m) => ({
    time: new Date(m.recorded_at).toLocaleTimeString([], { hour12: false }),
    latency: m.latency_ms,
    loss: m.packet_loss_pct,
    in_kbps: m.in_bps !== null ? Number((m.in_bps / 1000).toFixed(2)) : null,
    out_kbps: m.out_bps !== null ? Number((m.out_bps / 1000).toFixed(2)) : null,
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/devices')}
            className="p-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-400 hover:text-slate-100"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-base font-semibold text-slate-100">{device.name}</h1>
              <StatusBadge status={device.status} />
            </div>
            <div className="text-xs font-mono text-slate-400">
              {device.ip_address} | {device.hostname || 'No hostname'} | {device.device_type}
            </div>
          </div>
        </div>
        <button
          onClick={handleRunDiag}
          disabled={runningDiag}
          className="px-3 py-1.5 text-xs bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white rounded flex items-center gap-1.5 font-medium"
        >
          <Stethoscope className="w-3.5 h-3.5" />
          {runningDiag ? 'Running Diagnostics...' : 'Run Automated Diagnostics'}
        </button>
      </div>

      {/* Metadata Comparison: Auto-Detected vs Manual */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3 space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-sky-400 font-semibold">
            Auto-Detected Telemetry & Metadata
          </div>
          <div><span className="text-slate-400">OS / SysDescr:</span> <span className="text-slate-200">{device.os_info || 'Not detected'}</span></div>
          <div><span className="text-slate-400">Discovery Source:</span> <span className="font-mono text-slate-200">{device.discovery_source}</span></div>
          <div><span className="text-slate-400">SNMP Version:</span> <span className="font-mono text-slate-200">{device.snmp_enabled ? device.snmp_version : 'Disabled'}</span></div>
          <div><span className="text-slate-400">Last Seen:</span> <span className="font-mono text-slate-200">{formatUtcToLocal(device.last_seen_at)}</span></div>
          <div><span className="text-slate-400">Raw Auto Metadata:</span> <span className="font-mono text-[11px] text-slate-300">{JSON.stringify(device.auto_detected_metadata || {})}</span></div>
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3 space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-amber-400 font-semibold">
            Manually Configured Metadata
          </div>
          <div><span className="text-slate-400">Location:</span> <span className="text-slate-200">{device.location || 'Unassigned'}</span></div>
          <div><span className="text-slate-400">Monitored Ports:</span> <span className="font-mono text-slate-200">{device.monitored_ports?.length ? device.monitored_ports.join(', ') : 'None'}</span></div>
          <div><span className="text-slate-400">Agent URL:</span> <span className="font-mono text-slate-200">{device.agent_url || 'N/A'}</span></div>
          <div><span className="text-slate-400">Notes / Role:</span> <span className="font-mono text-[11px] text-slate-300">{JSON.stringify(device.manual_metadata || {})}</span></div>
        </div>
      </div>

      {/* Diagnostic Report Output if triggered */}
      {diag && (
        <div className="bg-[#111827] border border-sky-500/40 rounded p-4 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <div className="font-semibold text-slate-100">Diagnostic Report: {diag.problem_summary}</div>
            <span className="font-mono text-[11px] text-slate-400">{diag.duration_ms} ms</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {diag.checks_json.map((chk, idx) => (
              <div key={idx} className="bg-[#090D16] border border-[#1F2937] rounded p-2 flex items-start justify-between gap-2">
                <div>
                  <div className="font-medium text-slate-200">{chk.name}</div>
                  <div className="text-[11px] text-slate-400">{chk.detail}</div>
                </div>
                <StatusBadge status={chk.status} />
              </div>
            ))}
          </div>
          <div>
            <div className="text-slate-400 font-semibold mb-0.5">Possible Explanation</div>
            <p className="text-slate-200">{diag.possible_explanation}</p>
          </div>
          <div>
            <div className="text-slate-400 font-semibold mb-0.5">Recommended Checks</div>
            <ul className="list-disc list-inside text-slate-300 space-y-0.5">
              {diag.recommended_checks_json.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Latency (ms) & Packet Loss (%)</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartData}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="latency" name="Latency (ms)" stroke="#38BDF8" dot={false} connectNulls />
              <Line type="monotone" dataKey="loss" name="Loss (%)" stroke="#EF4444" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Interface Throughput (Kbps)</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartData}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="in_kbps" name="In Kbps" stroke="#10B981" dot={false} connectNulls />
              <Line type="monotone" dataKey="out_kbps" name="Out Kbps" stroke="#38BDF8" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Polled Interfaces */}
      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <div className="px-3 py-2 border-b border-[#1F2937] text-xs font-semibold uppercase text-slate-300">
          Polled Network Interfaces
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2 px-3">Name</th>
              <th className="py-2 px-3">Oper</th>
              <th className="py-2 px-3">Speed</th>
              <th className="py-2 px-3">Inbound</th>
              <th className="py-2 px-3">Outbound</th>
              <th className="py-2 px-3">Utilization</th>
              <th className="py-2 px-3">Errors (In/Out)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {interfaces.length === 0 ? (
              <tr><td colSpan={7} className="py-4 px-3 text-center text-slate-500">No SNMP or Agent interfaces available for this device.</td></tr>
            ) : interfaces.map((iface) => (
              <tr key={iface.id}>
                <td className="py-2 px-3 font-mono text-slate-200">{iface.name}</td>
                <td className="py-2 px-3"><StatusBadge status={iface.oper_status} /></td>
                <td className="py-2 px-3 font-mono">{iface.speed_mbps ? `${iface.speed_mbps} Mbps` : 'N/A'}</td>
                <td className="py-2 px-3 font-mono text-emerald-400">{formatBps(iface.in_bps)}</td>
                <td className="py-2 px-3 font-mono text-sky-400">{formatBps(iface.out_bps)}</td>
                <td className="py-2 px-3 font-mono">{iface.utilization_pct !== null ? `${iface.utilization_pct.toFixed(2)}%` : 'N/A'}</td>
                <td className="py-2 px-3 font-mono">{iface.in_errors} / {iface.out_errors}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
