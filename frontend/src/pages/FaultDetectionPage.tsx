import React, { useCallback, useEffect, useState } from 'react';
import { FlaskConical, RotateCcw, ShieldAlert } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../hooks/useAuth';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatUtcToLocal } from '../services/api';
import { Device, ThresholdConfig } from '../types';

interface SimRun {
  id: number;
  scenario_type: string;
  target_container: string;
  status: string;
  injected_at: string;
  detected_at: string | null;
  alert_generated_at: string | null;
  recovered_at: string | null;
  accuracy_notes: string | null;
}

export function FaultDetectionPage() {
  const { user } = useAuth();
  const { subscribe } = useLiveUpdates();
  const [devices, setDevices] = useState<Device[]>([]);
  const [thresholds, setThresholds] = useState<ThresholdConfig | null>(null);
  const [sims, setSims] = useState<SimRun[]>([]);
  const [scenario, setScenario] = useState('network_latency');
  const [target, setTarget] = useState('lab-web');
  const [latencyMs, setLatencyMs] = useState(180);
  const [lossPct, setLossPct] = useState(15);
  const [port, setPort] = useState(80);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [d, t, s] = await Promise.all([
      apiRequest<Device[]>('/devices'),
      apiRequest<ThresholdConfig>('/settings/thresholds'),
      apiRequest<SimRun[]>('/simulations'),
    ]);
    setDevices(d);
    setThresholds(t);
    setSims(s);
  }, []);

  useEffect(() => {
    load();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update' || evt.type === 'simulation_update' || evt.type === 'alert_event') {
        load();
      }
    });
  }, [load, subscribe]);

  const inject = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      const res = await apiRequest<{ notes: string }>('/simulations/inject', {
        method: 'POST',
        body: JSON.stringify({
          scenario_type: scenario,
          target_container: target,
          latency_ms: latencyMs,
          loss_pct: lossPct,
          port,
          duration_seconds: 15,
        }),
      });
      setMsg(`LAB SIMULATION injected: ${res.notes}`);
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Simulation failed');
    } finally {
      setBusy(false);
    }
  };

  const resetAll = async () => {
    setBusy(true);
    try {
      await apiRequest('/simulations/reset', { method: 'POST' });
      setMsg('LAB SIMULATION reset: all virtual lab containers & tc/iptables rules restored.');
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-slate-100">Rule-Based Fault Detection & Lab Simulation</h1>
        <p className="text-xs text-slate-400">
          Consecutive-failure fault evaluation rules and isolated virtual lab impairment testing.
        </p>
      </div>

      {/* Active Rules Matrix */}
      <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-300 mb-2">
          <ShieldAlert className="w-4 h-4 text-sky-400" />
          Configured Fault Detection Thresholds
        </div>
        {thresholds && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
            <div className="bg-[#090D16] border border-[#1F2937] rounded p-2">
              <div className="text-slate-400 font-sans">Latency (Warn / Crit)</div>
              <div className="text-slate-100 mt-0.5">&gt; {thresholds.latency_warning_ms}ms / &gt; {thresholds.latency_critical_ms}ms</div>
            </div>
            <div className="bg-[#090D16] border border-[#1F2937] rounded p-2">
              <div className="text-slate-400 font-sans">Packet Loss (Warn / Crit)</div>
              <div className="text-slate-100 mt-0.5">&gt; {thresholds.packet_loss_warning_pct}% / &gt; {thresholds.packet_loss_critical_pct}%</div>
            </div>
            <div className="bg-[#090D16] border border-[#1F2937] rounded p-2">
              <div className="text-slate-400 font-sans">Interface Util (Warn / Crit)</div>
              <div className="text-slate-100 mt-0.5">&gt; {thresholds.utilization_warning_pct}% / &gt; {thresholds.utilization_critical_pct}%</div>
            </div>
            <div className="bg-[#090D16] border border-[#1F2937] rounded p-2">
              <div className="text-slate-400 font-sans">Consecutive Failures</div>
              <div className="text-slate-100 mt-0.5">{thresholds.consecutive_failures_threshold} poll cycle(s)</div>
            </div>
          </div>
        )}
      </div>

      {/* Device Health Matrix */}
      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <div className="px-3 py-2 border-b border-[#1F2937] text-xs font-semibold uppercase text-slate-300">
          Live Device Fault Evaluation State
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2 px-3">Device</th>
              <th className="py-2 px-3">IP</th>
              <th className="py-2 px-3">State</th>
              <th className="py-2 px-3">Consecutive Failures</th>
              <th className="py-2 px-3">Latency</th>
              <th className="py-2 px-3">Loss</th>
              <th className="py-2 px-3">Last Failure</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {devices.map((d) => (
              <tr key={d.id}>
                <td className="py-2 px-3 font-medium text-slate-200">{d.name}</td>
                <td className="py-2 px-3 font-mono text-sky-400">{d.ip_address}</td>
                <td className="py-2 px-3"><StatusBadge status={d.status} /></td>
                <td className="py-2 px-3 font-mono">{d.consecutive_failures}</td>
                <td className="py-2 px-3 font-mono">{d.avg_latency_ms !== null ? `${d.avg_latency_ms.toFixed(2)} ms` : 'N/A'}</td>
                <td className="py-2 px-3 font-mono">{d.packet_loss_pct !== null ? `${d.packet_loss_pct.toFixed(1)}%` : 'N/A'}</td>
                <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{formatUtcToLocal(d.last_failure_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Controlled Lab Simulation Panel */}
      {user?.role === 'admin' && (
        <div className="bg-[#111827] border border-purple-500/30 rounded p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-purple-400" />
              <span className="text-xs font-semibold uppercase tracking-wider text-purple-300">
                LAB SIMULATION — Controlled Network Failure Injection
              </span>
            </div>
            <button
              onClick={resetAll}
              disabled={busy}
              className="px-3 py-1.5 text-xs bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-600/30 rounded flex items-center gap-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset All Lab Nodes
            </button>
          </div>

          <form onSubmit={inject} className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs items-end">
            <div>
              <label className="block text-slate-400 mb-1">Failure Scenario</label>
              <select value={scenario} onChange={(e) => setScenario(e.target.value)} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
                <option value="network_latency">Network Latency (tc netem)</option>
                <option value="packet_loss">Packet Loss (tc netem)</option>
                <option value="port_failure">Service Port Failure (iptables)</option>
                <option value="dns_failure">DNS Failure (UDP/53 drop)</option>
                <option value="server_shutdown">Server Shutdown (docker stop)</option>
                <option value="container_disconnect">Container Disconnect</option>
                <option value="high_traffic">High Traffic Burst (iperf3)</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Target Container</label>
              <select value={target} onChange={(e) => setTarget(e.target.value)} className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded">
                <option value="lab-web">lab-web (192.168.10.10)</option>
                <option value="lab-db">lab-db (192.168.10.20)</option>
                <option value="lab-router">lab-router (192.168.10.1)</option>
                <option value="lab-switch">lab-switch (192.168.10.2)</option>
                <option value="lab-client1">lab-client1 (192.168.10.30)</option>
                <option value="lab-client2">lab-client2 (192.168.10.40)</option>
                <option value="lab-agent">lab-agent (192.168.10.50)</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Delay (ms) / Loss (%)</label>
              <div className="flex gap-1.5">
                <input type="number" value={latencyMs} onChange={(e) => setLatencyMs(Number(e.target.value))} className="w-1/2 px-2 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" title="Latency ms" />
                <input type="number" value={lossPct} onChange={(e) => setLossPct(Number(e.target.value))} className="w-1/2 px-2 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" title="Loss %" />
              </div>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">TCP Port (if port failure)</label>
              <input type="number" value={port} onChange={(e) => setPort(Number(e.target.value))} className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
            </div>
            <button type="submit" disabled={busy} className="px-3 py-1.5 bg-purple-600 hover:bg-purple-500 text-white font-medium rounded disabled:opacity-50">
              {busy ? 'Executing...' : 'Inject Lab Fault'}
            </button>
          </form>

          {msg && (
            <div className="p-2 text-xs bg-[#090D16] border border-purple-500/30 rounded text-purple-200 font-mono">
              {msg}
            </div>
          )}

          {sims.length > 0 && (
            <div className="overflow-x-auto pt-2">
              <table className="w-full text-left text-xs">
                <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1F2937]">
                  <tr>
                    <th className="py-1.5 px-2">Tag</th>
                    <th className="py-1.5 px-2">Scenario</th>
                    <th className="py-1.5 px-2">Target</th>
                    <th className="py-1.5 px-2">Status</th>
                    <th className="py-1.5 px-2">Injected</th>
                    <th className="py-1.5 px-2">Detected</th>
                    <th className="py-1.5 px-2">Alerted</th>
                    <th className="py-1.5 px-2">Recovered</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F2937] font-mono text-[11px]">
                  {sims.slice(0, 8).map((s) => (
                    <tr key={s.id}>
                      <td className="py-1.5 px-2">
                        <span className="px-1 py-0.5 bg-purple-500/20 text-purple-300 rounded text-[10px]">LAB SIM</span>
                      </td>
                      <td className="py-1.5 px-2">{s.scenario_type}</td>
                      <td className="py-1.5 px-2">{s.target_container}</td>
                      <td className="py-1.5 px-2"><StatusBadge status={s.status} /></td>
                      <td className="py-1.5 px-2 text-slate-400">{formatUtcToLocal(s.injected_at)}</td>
                      <td className="py-1.5 px-2 text-slate-400">{formatUtcToLocal(s.detected_at)}</td>
                      <td className="py-1.5 px-2 text-slate-400">{formatUtcToLocal(s.alert_generated_at)}</td>
                      <td className="py-1.5 px-2 text-slate-400">{formatUtcToLocal(s.recovered_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
