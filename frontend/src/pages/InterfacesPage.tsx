import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatBps, formatUtcToLocal } from '../services/api';
import { NetworkInterface } from '../types';

export function InterfacesPage() {
  const { subscribe } = useLiveUpdates();
  const [interfaces, setInterfaces] = useState<NetworkInterface[]>([]);

  const load = useCallback(async () => {
    const data = await apiRequest<NetworkInterface[]>('/interfaces');
    setInterfaces(data);
  }, []);

  useEffect(() => {
    load();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update') load();
    });
  }, [load, subscribe]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Network Interfaces</h1>
          <p className="text-xs text-slate-400">
            MIB-II IF-MIB & Linux /proc/net/dev interface operational status, throughput, and error counters.
          </p>
        </div>
        <button
          onClick={load}
          className="px-3 py-1.5 text-xs bg-[#111827] border border-[#1F2937] rounded flex items-center gap-1.5 text-slate-300"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase tracking-wider text-slate-400">
            <tr>
              <th className="py-2.5 px-3">Device</th>
              <th className="py-2.5 px-3">IfIndex</th>
              <th className="py-2.5 px-3">Interface</th>
              <th className="py-2.5 px-3">Admin</th>
              <th className="py-2.5 px-3">Oper</th>
              <th className="py-2.5 px-3">Speed</th>
              <th className="py-2.5 px-3">Inbound</th>
              <th className="py-2.5 px-3">Outbound</th>
              <th className="py-2.5 px-3">Util %</th>
              <th className="py-2.5 px-3">Errors (In/Out)</th>
              <th className="py-2.5 px-3">Discards</th>
              <th className="py-2.5 px-3">Last Polled</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {interfaces.length === 0 ? (
              <tr>
                <td colSpan={12} className="py-6 text-center text-slate-500">
                  No SNMP or Agent interfaces polled yet.
                </td>
              </tr>
            ) : (
              interfaces.map((i) => (
                <tr key={i.id} className="hover:bg-[#1A2234]">
                  <td className="py-2 px-3">
                    <div className="font-medium text-slate-200">{i.device_name}</div>
                    <div className="font-mono text-[11px] text-slate-400">{i.device_ip}</div>
                  </td>
                  <td className="py-2 px-3 font-mono text-slate-400">{i.if_index}</td>
                  <td className="py-2 px-3 font-mono text-sky-300">{i.name}</td>
                  <td className="py-2 px-3"><StatusBadge status={i.admin_status} /></td>
                  <td className="py-2 px-3"><StatusBadge status={i.oper_status} /></td>
                  <td className="py-2 px-3 font-mono tabular-nums">{i.speed_mbps ? `${i.speed_mbps} Mbps` : 'N/A'}</td>
                  <td className="py-2 px-3 font-mono text-emerald-400 tabular-nums">{formatBps(i.in_bps)}</td>
                  <td className="py-2 px-3 font-mono text-sky-400 tabular-nums">{formatBps(i.out_bps)}</td>
                  <td className="py-2 px-3 font-mono tabular-nums">{i.utilization_pct !== null ? `${i.utilization_pct.toFixed(2)}%` : 'N/A'}</td>
                  <td className="py-2 px-3 font-mono tabular-nums">{i.in_errors} / {i.out_errors}</td>
                  <td className="py-2 px-3 font-mono tabular-nums">{i.in_discards} / {i.out_discards}</td>
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-400 tabular-nums">{formatUtcToLocal(i.last_polled_at)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
