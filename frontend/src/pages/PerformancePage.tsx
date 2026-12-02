import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatBps } from '../services/api';
import { Device, MetricPoint } from '../types';

export function PerformancePage() {
  const { subscribe } = useLiveUpdates();
  const [devices, setDevices] = useState<Device[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [minutes, setMinutes] = useState<number>(30);
  const [metrics, setMetrics] = useState<MetricPoint[]>([]);

  const loadDevices = useCallback(async () => {
    const devs = await apiRequest<Device[]>('/devices');
    setDevices(devs);
    if (!selectedId && devs.length > 0) {
      setSelectedId(String(devs[0].id));
    }
  }, [selectedId]);

  const loadMetrics = useCallback(async () => {
    const q = selectedId ? `device_id=${selectedId}&minutes=${minutes}&limit=400` : `minutes=${minutes}&limit=400`;
    const rows = await apiRequest<MetricPoint[]>(`/metrics?${q}`);
    setMetrics(rows);
  }, [selectedId, minutes]);

  useEffect(() => {
    loadDevices();
  }, [loadDevices]);

  useEffect(() => {
    loadMetrics();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update') loadMetrics();
    });
  }, [loadMetrics, subscribe]);

  const stats = useMemo(() => {
    const lats = metrics.map((m) => m.latency_ms).filter((v): v is number => v !== null);
    const maxLats = metrics.map((m) => m.max_latency_ms).filter((v): v is number => v !== null);
    const losses = metrics.map((m) => m.packet_loss_pct).filter((v): v is number => v !== null);
    const ins = metrics.map((m) => m.in_bps).filter((v): v is number => v !== null);
    const outs = metrics.map((m) => m.out_bps).filter((v): v is number => v !== null);
    const latest = metrics[metrics.length - 1];
    return {
      currentLat: latest?.latency_ms ?? null,
      avgLat: lats.length ? lats.reduce((a, b) => a + b, 0) / lats.length : null,
      maxLat: maxLats.length ? Math.max(...maxLats) : null,
      avgLoss: losses.length ? losses.reduce((a, b) => a + b, 0) / losses.length : null,
      latestIn: ins.length ? ins[ins.length - 1] : null,
      latestOut: outs.length ? outs[outs.length - 1] : null,
    };
  }, [metrics]);

  const series = metrics.map((m) => ({
    time: new Date(m.recorded_at).toLocaleTimeString([], { hour12: false }),
    latency: m.latency_ms,
    max_latency: m.max_latency_ms,
    loss: m.packet_loss_pct,
    tcp_rtt: m.tcp_rtt_ms,
    dns_rtt: m.dns_rtt_ms,
    in_kbps: m.in_bps !== null ? Number((m.in_bps / 1000).toFixed(2)) : null,
    out_kbps: m.out_bps !== null ? Number((m.out_bps / 1000).toFixed(2)) : null,
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Network Performance Analytics</h1>
          <p className="text-xs text-slate-400">
            ICMP RTT, TCP handshake, DNS resolution latency, packet loss, and interface bandwidth history.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-200"
          >
            {devices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.ip_address})
              </option>
            ))}
          </select>
          <select
            value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))}
            className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-200"
          >
            <option value={15}>Last 15 min</option>
            <option value={30}>Last 30 min</option>
            <option value={60}>Last 1 hour</option>
            <option value={360}>Last 6 hours</option>
            <option value={1440}>Last 24 hours</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-xs">
        <StatBox label="Current Latency" value={stats.currentLat !== null ? `${stats.currentLat.toFixed(2)} ms` : 'N/A'} />
        <StatBox label="Average Latency" value={stats.avgLat !== null ? `${stats.avgLat.toFixed(2)} ms` : 'N/A'} />
        <StatBox label="Maximum Latency" value={stats.maxLat !== null ? `${stats.maxLat.toFixed(2)} ms` : 'N/A'} />
        <StatBox label="Avg Packet Loss" value={stats.avgLoss !== null ? `${stats.avgLoss.toFixed(2)}%` : 'N/A'} />
        <StatBox label="Download (In)" value={formatBps(stats.latestIn)} />
        <StatBox label="Upload (Out)" value={formatBps(stats.latestOut)} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Latency Profile (Avg / Max / TCP / DNS ms)</h3>
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={series}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="latency" name="ICMP Avg" stroke="#38BDF8" dot={false} connectNulls />
              <Line type="monotone" dataKey="max_latency" name="ICMP Max" stroke="#F59E0B" dot={false} connectNulls />
              <Line type="monotone" dataKey="tcp_rtt" name="TCP RTT" stroke="#10B981" dot={false} connectNulls />
              <Line type="monotone" dataKey="dns_rtt" name="DNS RTT" stroke="#A78BFA" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Bandwidth (Kbps) & Packet Loss (%)</h3>
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={series}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748B" tick={{ fontSize: 10 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Line type="monotone" dataKey="in_kbps" name="In Kbps" stroke="#10B981" dot={false} connectNulls />
              <Line type="monotone" dataKey="out_kbps" name="Out Kbps" stroke="#38BDF8" dot={false} connectNulls />
              <Line type="monotone" dataKey="loss" name="Loss %" stroke="#EF4444" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

function StatBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className="mt-1 text-sm font-semibold font-mono text-slate-100 tabular-nums">{value}</div>
    </div>
  );
}
