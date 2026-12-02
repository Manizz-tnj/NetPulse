import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertCircle, CheckCircle2, Clock, Server, WifiOff } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatBps, formatUtcToLocal } from '../services/api';
import { TopologyMap } from '../topology/TopologyMap';
import { MetricPoint, NetworkEvent, OverviewSummary, TopologyData } from '../types';

export function OverviewPage() {
  const navigate = useNavigate();
  const { subscribe } = useLiveUpdates();
  const [summary, setSummary] = useState<OverviewSummary | null>(null);
  const [topology, setTopology] = useState<TopologyData | null>(null);
  const [metrics, setMetrics] = useState<MetricPoint[]>([]);
  const [events, setEvents] = useState<NetworkEvent[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [s, t, m, e] = await Promise.all([
        apiRequest<OverviewSummary>('/overview/summary'),
        apiRequest<TopologyData>('/topology'),
        apiRequest<MetricPoint[]>('/metrics?minutes=20&limit=300'),
        apiRequest<NetworkEvent[]>('/events?limit=15'),
      ]);
      setSummary(s);
      setTopology(t);
      setMetrics(m);
      setEvents(e);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load overview');
    }
  }, []);

  useEffect(() => {
    loadAll();
    const unsub = subscribe((evt) => {
      if (evt.type === 'metrics_update' || evt.type === 'alert_event' || evt.type === 'simulation_update') {
        loadAll();
      }
    });
    return unsub;
  }, [loadAll, subscribe]);

  // Aggregate metrics per timestamp bucket across monitored devices
  const chartSeries = useMemo(() => {
    const buckets = new Map<
      string,
      {
        time: string;
        latSum: number;
        latCnt: number;
        lossSum: number;
        lossCnt: number;
        inBps: number;
        outBps: number;
        cpuSum: number;
        cpuCnt: number;
        memSum: number;
        memCnt: number;
      }
    >();

    for (const m of metrics) {
      const d = new Date(m.recorded_at);
      // Group to 5-second slot so same poll cycle devices aggregate together
      const slotMs = Math.floor(d.getTime() / 5000) * 5000;
      const key = String(slotMs);
      const label = new Date(slotMs).toLocaleTimeString([], { hour12: false });
      const b = buckets.get(key) || {
        time: label,
        latSum: 0,
        latCnt: 0,
        lossSum: 0,
        lossCnt: 0,
        inBps: 0,
        outBps: 0,
        cpuSum: 0,
        cpuCnt: 0,
        memSum: 0,
        memCnt: 0,
      };
      if (m.latency_ms !== null) {
        b.latSum += m.latency_ms;
        b.latCnt += 1;
      }
      if (m.packet_loss_pct !== null) {
        b.lossSum += m.packet_loss_pct;
        b.lossCnt += 1;
      }
      if (m.in_bps !== null) b.inBps += m.in_bps;
      if (m.out_bps !== null) b.outBps += m.out_bps;
      if (m.cpu_pct !== null) {
        b.cpuSum += m.cpu_pct;
        b.cpuCnt += 1;
      }
      if (m.memory_pct !== null) {
        b.memSum += m.memory_pct;
        b.memCnt += 1;
      }
      buckets.set(key, b);
    }

    return Array.from(buckets.entries())
      .sort((a, b) => Number(a[0]) - Number(b[0]))
      .slice(-40)
      .map(([, b]) => ({
        time: b.time,
        latency_ms: b.latCnt > 0 ? Number((b.latSum / b.latCnt).toFixed(2)) : null,
        packet_loss_pct: b.lossCnt > 0 ? Number((b.lossSum / b.lossCnt).toFixed(2)) : null,
        in_kbps: Number((b.inBps / 1000).toFixed(2)),
        out_kbps: Number((b.outBps / 1000).toFixed(2)),
        cpu_pct: b.cpuCnt > 0 ? Number((b.cpuSum / b.cpuCnt).toFixed(1)) : null,
        mem_pct: b.memCnt > 0 ? Number((b.memSum / b.memCnt).toFixed(1)) : null,
      }));
  }, [metrics]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold text-slate-100">NOC Overview</h1>
          <p className="text-xs text-slate-400">
            Real-Time Network Visibility. Intelligent Fault Detection. Automated Troubleshooting.
          </p>
        </div>
        <button
          onClick={loadAll}
          className="px-3 py-1.5 text-xs bg-[#111827] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-300"
        >
          Refresh Snapshot
        </button>
      </div>

      {error && (
        <div className="p-2.5 text-xs bg-red-950/50 border border-red-500/30 rounded text-red-300">
          {error}
        </div>
      )}

      {/* 6 Summary Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <KpiCard
          label="Total Devices"
          value={summary ? String(summary.total_devices) : '—'}
          icon={<Server className="w-4 h-4 text-sky-400" />}
        />
        <KpiCard
          label="Online Devices"
          value={summary ? String(summary.online_devices) : '—'}
          accent="text-emerald-400"
          icon={<CheckCircle2 className="w-4 h-4 text-emerald-400" />}
        />
        <KpiCard
          label="Offline Devices"
          value={summary ? String(summary.offline_devices) : '—'}
          accent={summary && summary.offline_devices > 0 ? 'text-red-400' : 'text-slate-200'}
          icon={<WifiOff className="w-4 h-4 text-red-400" />}
        />
        <KpiCard
          label="Active Alerts"
          value={summary ? String(summary.active_alerts) : '—'}
          accent={summary && summary.active_alerts > 0 ? 'text-amber-400' : 'text-slate-200'}
          icon={<AlertCircle className="w-4 h-4 text-amber-400" />}
        />
        <KpiCard
          label="Avg Latency"
          value={summary?.avg_latency_ms !== null && summary?.avg_latency_ms !== undefined ? `${summary.avg_latency_ms} ms` : 'N/A'}
          icon={<Clock className="w-4 h-4 text-sky-400" />}
        />
        <KpiCard
          label="Packet Loss"
          value={summary?.avg_packet_loss_pct !== null && summary?.avg_packet_loss_pct !== undefined ? `${summary.avg_packet_loss_pct}%` : 'N/A'}
          accent={summary && (summary.avg_packet_loss_pct ?? 0) > 2 ? 'text-red-400' : 'text-slate-200'}
          icon={<Activity className="w-4 h-4 text-sky-400" />}
        />
      </div>

      {/* Topology + Recent Events */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-[#111827] border border-[#1F2937] rounded p-3">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Enterprise Virtual Topology
            </h2>
            <button
              onClick={() => navigate('/topology')}
              className="text-[11px] text-sky-400 hover:underline"
            >
              Open Full Topology
            </button>
          </div>
          <TopologyMap
            topology={topology}
            compact
            onSelectNode={(id) => navigate(`/devices/${id}`)}
          />
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3 flex flex-col">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
            Recent Network Events
          </h2>
          <div className="flex-1 overflow-y-auto max-h-64 divide-y divide-[#1F2937] text-xs">
            {events.length === 0 ? (
              <div className="text-slate-500 py-6 text-center">No events recorded yet.</div>
            ) : (
              events.map((ev) => (
                <div key={ev.id} className="py-2 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={ev.severity} />
                      {ev.is_lab_simulation && (
                        <span className="px-1.5 py-0.5 text-[10px] font-semibold bg-purple-500/20 text-purple-300 border border-purple-500/30 rounded">
                          LAB SIMULATION
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 tabular-nums">
                      {new Date(ev.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="text-slate-300 leading-snug">{ev.message}</div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Real-Time Performance Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartPanel title="Network Bandwidth (Kbps - SNMP / Agent Counter Deltas)">
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartSeries}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }}
                formatter={(v: number) => `${formatBps(v * 1000)}`}
              />
              <Line type="monotone" dataKey="in_kbps" name="Inbound" stroke="#10B981" dot={false} strokeWidth={1.75} />
              <Line type="monotone" dataKey="out_kbps" name="Outbound" stroke="#38BDF8" dot={false} strokeWidth={1.75} />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="Average ICMP Latency Over Time (ms)">
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartSeries}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="latency_ms" name="Latency (ms)" stroke="#38BDF8" dot={false} strokeWidth={1.75} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="Packet Loss Percentage (%)">
          <ResponsiveContainer width="100%" height={190}>
            <LineChart data={chartSeries}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis domain={[0, 100]} stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="packet_loss_pct" name="Loss %" stroke="#EF4444" dot={false} strokeWidth={1.75} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>

        <ChartPanel title="Host CPU & Memory Utilization (% where SNMP/Agent supported)">
          <ResponsiveContainer width="100%" height={190}>
            <LineChart data={chartSeries}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis domain={[0, 100]} stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="cpu_pct" name="CPU %" stroke="#F59E0B" dot={false} strokeWidth={1.75} connectNulls />
              <Line type="monotone" dataKey="mem_pct" name="Memory %" stroke="#A78BFA" dot={false} strokeWidth={1.75} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>

      <div className="text-[11px] text-slate-500 flex items-center justify-between pt-1">
        <span>Poll Cycle #{summary?.engine.cycle_count ?? 0}</span>
        <span>Last Engine Run: {formatUtcToLocal(summary?.engine.last_update)}</span>
      </div>
    </div>
  );
}

function KpiCard({
  label,
  value,
  icon,
  accent = 'text-slate-100',
}: {
  label: string;
  value: string;
  icon: React.ReactNode;
  accent?: string;
}) {
  return (
    <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
      <div className="flex items-center justify-between text-[11px] text-slate-400">
        <span>{label}</span>
        {icon}
      </div>
      <div className={`mt-1.5 text-lg font-semibold font-mono tabular-nums ${accent}`}>{value}</div>
    </div>
  );
}

function ChartPanel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">{title}</h3>
      {children}
    </div>
  );
}
