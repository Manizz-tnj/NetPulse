import React, { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Play, RotateCcw, Square } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { TrafficSnapshot } from '../types';

export function TrafficAnalysisPage() {
  const { user } = useAuth();
  const [snap, setSnap] = useState<TrafficSnapshot | null>(null);
  const [iface, setIface] = useState('eth0');

  const load = useCallback(async () => {
    const data = await apiRequest<TrafficSnapshot>('/traffic/stats');
    setSnap(data);
    if (data.interface) setIface(data.interface);
  }, []);

  useEffect(() => {
    load();
    const id = window.setInterval(load, 4000);
    return () => window.clearInterval(id);
  }, [load]);

  const toggle = async (enabled: boolean) => {
    const res = await apiRequest<TrafficSnapshot>('/traffic/capture', {
      method: 'POST',
      body: JSON.stringify({ enabled, interface: iface }),
    });
    setSnap(res);
  };

  const reset = async () => {
    const res = await apiRequest<TrafficSnapshot>('/traffic/reset', { method: 'POST' });
    setSnap(res);
  };

  const canControl = user?.role === 'admin' || user?.role === 'operator';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Packet & Traffic Analysis (Scapy)</h1>
          <p className="text-xs text-slate-400">
            Optional live packet capture on monitored container interface{' '}
            <span className="font-mono text-sky-400">{snap?.interface || iface}</span>.
          </p>
        </div>

        {canControl && (
          <div className="flex items-center gap-2 text-xs">
            <select
              value={iface}
              onChange={(e) => setIface(e.target.value)}
              className="px-2.5 py-1.5 font-mono bg-[#111827] border border-[#1F2937] rounded text-slate-200"
            >
              {(snap?.available_interfaces.length ? snap.available_interfaces : ['eth0']).map((i) => (
                <option key={i} value={i}>{i}</option>
              ))}
            </select>

            {snap?.enabled ? (
              <button
                onClick={() => toggle(false)}
                className="px-3 py-1.5 bg-red-600 hover:bg-red-500 text-white rounded flex items-center gap-1.5 font-medium"
              >
                <Square className="w-3.5 h-3.5" /> Stop Capture
              </button>
            ) : (
              <button
                onClick={() => toggle(true)}
                className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded flex items-center gap-1.5 font-medium"
              >
                <Play className="w-3.5 h-3.5" /> Start Capture
              </button>
            )}
            <button
              onClick={reset}
              className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-300 flex items-center gap-1"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset
            </button>
          </div>
        )}
      </div>

      {snap?.error && (
        <div className="p-2.5 text-xs bg-amber-950/40 border border-amber-500/30 rounded text-amber-300">
          {snap.error}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <div className="text-slate-400">Capture State</div>
          <div className={`mt-1 font-mono font-semibold ${snap?.enabled ? 'text-emerald-400' : 'text-slate-400'}`}>
            {snap?.enabled ? `CAPTURING (${snap.interface})` : 'STOPPED'}
          </div>
        </div>
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <div className="text-slate-400">Captured Packets</div>
          <div className="mt-1 font-mono text-base font-semibold text-slate-100 tabular-nums">{snap?.total_packets ?? 0}</div>
        </div>
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <div className="text-slate-400">TCP SYN Packets</div>
          <div className="mt-1 font-mono text-base font-semibold text-sky-400 tabular-nums">{snap?.tcp_stats.syn_count ?? 0}</div>
        </div>
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <div className="text-slate-400">TCP RST Packets</div>
          <div className="mt-1 font-mono text-base font-semibold text-amber-400 tabular-nums">{snap?.tcp_stats.rst_count ?? 0}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Protocol Distribution</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={snap?.protocol_distribution || []}>
              <CartesianGrid stroke="#1F2937" strokeDasharray="3 3" />
              <XAxis dataKey="protocol" stroke="#64748B" tick={{ fontSize: 11 }} />
              <YAxis stroke="#64748B" tick={{ fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1320', borderColor: '#1F2937', fontSize: 11 }} />
              <Bar dataKey="count" fill="#38BDF8" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 mb-2">Observed DNS Queries</h3>
          <div className="max-h-48 overflow-y-auto divide-y divide-[#1F2937] text-xs">
            {!snap?.dns_queries.length ? (
              <div className="py-6 text-center text-slate-500">No DNS queries captured yet.</div>
            ) : (
              snap.dns_queries.map((q, idx) => (
                <div key={idx} className="py-1.5 flex items-center justify-between font-mono text-[11px]">
                  <span className="text-sky-300">{q.query}</span>
                  <span className="text-slate-400">{q.src_ip} -&gt; {q.dns_server}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <div className="px-3 py-2 border-b border-[#1F2937] text-xs font-semibold uppercase text-slate-300">
          Top Captured Flows
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2 px-3">Source IP</th>
              <th className="py-2 px-3">Src Port</th>
              <th className="py-2 px-3">Destination IP</th>
              <th className="py-2 px-3">Dst Port</th>
              <th className="py-2 px-3">Protocol</th>
              <th className="py-2 px-3">Packet Count</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937] font-mono tabular-nums">
            {!snap?.top_flows.length ? (
              <tr><td colSpan={6} className="py-5 text-center text-slate-500 font-sans">Start packet capture to inspect live flows on {snap?.interface || iface}.</td></tr>
            ) : (
              snap.top_flows.map((f, idx) => (
                <tr key={idx}>
                  <td className="py-1.5 px-3 text-slate-200">{f.src_ip}</td>
                  <td className="py-1.5 px-3 text-slate-400">{f.src_port}</td>
                  <td className="py-1.5 px-3 text-sky-400">{f.dst_ip}</td>
                  <td className="py-1.5 px-3 text-slate-400">{f.dst_port}</td>
                  <td className="py-1.5 px-3 text-emerald-400">{f.protocol}</td>
                  <td className="py-1.5 px-3 text-slate-100">{f.packet_count}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
