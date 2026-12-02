import React, { useCallback, useEffect, useState } from 'react';
import { Check, CheckCheck, Search } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../hooks/useAuth';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatUtcToLocal } from '../services/api';
import { AlertItem, Device } from '../types';

export function AlertsPage() {
  const { user } = useAuth();
  const { subscribe } = useLiveUpdates();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [severity, setSeverity] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [deviceId, setDeviceId] = useState('');
  const [search, setSearch] = useState('');

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (severity) params.set('severity', severity);
    if (statusFilter) params.set('status_filter', statusFilter);
    if (deviceId) params.set('device_id', deviceId);
    if (search.trim()) params.set('search', search.trim());

    const [a, d] = await Promise.all([
      apiRequest<AlertItem[]>(`/alerts?${params.toString()}`),
      apiRequest<Device[]>('/devices'),
    ]);
    setAlerts(a);
    setDevices(d);
  }, [severity, statusFilter, deviceId, search]);

  useEffect(() => {
    load();
    return subscribe((evt) => {
      if (evt.type === 'alert_event' || evt.type === 'metrics_update') load();
    });
  }, [load, subscribe]);

  const handleAction = async (id: number, action: 'acknowledge' | 'resolve') => {
    await apiRequest(`/alerts/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ action }),
    });
    await load();
  };

  const canManage = user?.role === 'admin' || user?.role === 'operator';

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-slate-100">Alert & Incident Management</h1>
        <p className="text-xs text-slate-400">
          Real-time threshold violations, acknowledgement workflow, and automatic recovery tracking.
        </p>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <div className="relative flex-1 min-w-[200px] max-w-xs">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search alert title, device, IP..."
            className="w-full pl-8 pr-3 py-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-200"
          />
        </div>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded">
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="warning">Warning</option>
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded">
          <option value="">All States</option>
          <option value="active">Active</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="resolved">Resolved</option>
        </select>
        <select value={deviceId} onChange={(e) => setDeviceId(e.target.value)} className="px-2.5 py-1.5 bg-[#111827] border border-[#1F2937] rounded">
          <option value="">All Devices</option>
          {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
      </div>

      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2.5 px-3">Severity</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3">Device</th>
              <th className="py-2.5 px-3">Category</th>
              <th className="py-2.5 px-3">Description</th>
              <th className="py-2.5 px-3">Detected</th>
              <th className="py-2.5 px-3">Resolved</th>
              {canManage && <th className="py-2.5 px-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {alerts.length === 0 ? (
              <tr><td colSpan={8} className="py-8 text-center text-slate-500">No alerts matching current filters.</td></tr>
            ) : (
              alerts.map((a) => (
                <tr key={a.id} className="hover:bg-[#1A2234]">
                  <td className="py-2 px-3">
                    <div className="flex flex-col gap-1 items-start">
                      <StatusBadge status={a.severity} />
                      {a.is_lab_simulation && (
                        <span className="px-1.5 py-0.5 text-[9px] font-semibold bg-purple-500/20 text-purple-300 border border-purple-500/30 rounded">
                          LAB SIMULATION
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-2 px-3"><StatusBadge status={a.status} /></td>
                  <td className="py-2 px-3">
                    <div className="font-medium text-slate-200">{a.device_name}</div>
                    <div className="font-mono text-[11px] text-sky-400">{a.ip_address}</div>
                  </td>
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-300">{a.category}</td>
                  <td className="py-2 px-3 max-w-md">
                    <div className="font-medium text-slate-200">{a.title}</div>
                    <div className="text-[11px] text-slate-400">{a.description}</div>
                  </td>
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{formatUtcToLocal(a.detected_at)}</td>
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{formatUtcToLocal(a.resolved_at)}</td>
                  {canManage && (
                    <td className="py-2 px-3 text-right whitespace-nowrap space-x-1">
                      {a.status === 'active' && (
                        <button
                          onClick={() => handleAction(a.id, 'acknowledge')}
                          className="px-2 py-1 bg-sky-600/20 border border-sky-500/30 text-sky-300 rounded hover:bg-sky-600/30 inline-flex items-center gap-1"
                        >
                          <Check className="w-3 h-3" /> Ack
                        </button>
                      )}
                      {a.status !== 'resolved' && (
                        <button
                          onClick={() => handleAction(a.id, 'resolve')}
                          className="px-2 py-1 bg-emerald-600/20 border border-emerald-500/30 text-emerald-300 rounded hover:bg-emerald-600/30 inline-flex items-center gap-1"
                        >
                          <CheckCheck className="w-3 h-3" /> Resolve
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
