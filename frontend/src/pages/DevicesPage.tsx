import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Radar, RefreshCw, Search, Trash2 } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../hooks/useAuth';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest, formatUtcToLocal } from '../services/api';
import { Device, SnmpCredential } from '../types';

const CATEGORIES = ['Router', 'Switch', 'Linux Server', 'Windows Host', 'Workstation', 'Firewall', 'Other'];

export function DevicesPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { subscribe } = useLiveUpdates();
  const [devices, setDevices] = useState<Device[]>([]);
  const [creds, setCreds] = useState<SnmpCredential[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [cidr, setCidr] = useState('192.168.10.0/24');
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    name: '',
    hostname: '',
    ip_address: '',
    device_type: 'Linux Server',
    location: '',
    snmp_enabled: false,
    snmp_version: 'none' as 'none' | 'v2c' | 'v3',
    snmp_credential_id: '',
    monitored_ports: '',
    agent_url: '',
  });

  const load = useCallback(async () => {
    try {
      const [d, c] = await Promise.all([
        apiRequest<Device[]>('/devices'),
        apiRequest<SnmpCredential[]>('/settings/snmp-credentials'),
      ]);
      setDevices(d);
      setCreds(c);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load devices');
    }
  }, []);

  useEffect(() => {
    load();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update') load();
    });
  }, [load, subscribe]);

  const handleDiscover = async (e: React.FormEvent) => {
    e.preventDefault();
    setScanning(true);
    setScanMsg(null);
    setError(null);
    try {
      const res = await apiRequest<{ scanned_hosts: number; reachable_count: number }>(
        '/devices/discover',
        { method: 'POST', body: JSON.stringify({ cidr }) }
      );
      setScanMsg(`Scanned ${res.scanned_hosts} host(s) in ${cidr}: ${res.reachable_count} reachable device(s) updated.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Discovery failed');
    } finally {
      setScanning(false);
    }
  };

  const handleAddDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const ports = form.monitored_ports
        .split(',')
        .map((p) => parseInt(p.trim(), 10))
        .filter((n) => !Number.isNaN(n) && n > 0 && n <= 65535);
      await apiRequest('/devices', {
        method: 'POST',
        body: JSON.stringify({
          name: form.name,
          hostname: form.hostname || null,
          ip_address: form.ip_address,
          device_type: form.device_type,
          location: form.location || null,
          snmp_enabled: form.snmp_enabled,
          snmp_version: form.snmp_enabled ? form.snmp_version : 'none',
          snmp_credential_id: form.snmp_credential_id ? Number(form.snmp_credential_id) : null,
          monitored_ports: ports,
          agent_url: form.agent_url || null,
        }),
      });
      setShowAdd(false);
      setForm({
        name: '',
        hostname: '',
        ip_address: '',
        device_type: 'Linux Server',
        location: '',
        snmp_enabled: false,
        snmp_version: 'none',
        snmp_credential_id: '',
        monitored_ports: '',
        agent_url: '',
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create device');
    }
  };

  const handleDelete = async (e: React.MouseEvent, id: number, name: string) => {
    e.stopPropagation();
    if (!window.confirm(`Remove device ${name} from inventory?`)) return;
    try {
      await apiRequest(`/devices/${id}`, { method: 'DELETE' });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const filtered = devices.filter((d) => {
    if (statusFilter && d.status !== statusFilter) return false;
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      d.name.toLowerCase().includes(q) ||
      d.ip_address.toLowerCase().includes(q) ||
      (d.hostname || '').toLowerCase().includes(q) ||
      d.device_type.toLowerCase().includes(q)
    );
  });

  const canEdit = user?.role === 'admin' || user?.role === 'operator';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Device Inventory & Discovery</h1>
          <p className="text-xs text-slate-400">
            Managed network nodes with auto-detected telemetry vs manual metadata tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canEdit && (
            <form onSubmit={handleDiscover} className="flex items-center gap-1.5">
              <input
                type="text"
                value={cidr}
                onChange={(e) => setCidr(e.target.value)}
                className="w-36 px-2.5 py-1.5 text-xs font-mono bg-[#111827] border border-[#1F2937] rounded text-slate-200"
                placeholder="192.168.10.0/24"
              />
              <button
                type="submit"
                disabled={scanning}
                className="px-3 py-1.5 text-xs bg-[#111827] border border-sky-500/40 text-sky-300 hover:bg-sky-500/10 rounded flex items-center gap-1.5 disabled:opacity-50"
              >
                <Radar className="w-3.5 h-3.5" />
                {scanning ? 'Scanning...' : 'Discover Subnet'}
              </button>
            </form>
          )}
          {canEdit && (
            <button
              onClick={() => setShowAdd((v) => !v)}
              className="px-3 py-1.5 text-xs bg-sky-600 hover:bg-sky-500 text-white rounded flex items-center gap-1.5 font-medium"
            >
              <Plus className="w-3.5 h-3.5" />
              Add Device
            </button>
          )}
        </div>
      </div>

      {scanMsg && (
        <div className="p-2.5 text-xs bg-emerald-950/40 border border-emerald-500/30 rounded text-emerald-300">
          {scanMsg}
        </div>
      )}
      {error && (
        <div className="p-2.5 text-xs bg-red-950/40 border border-red-500/30 rounded text-red-300">
          {error}
        </div>
      )}

      {showAdd && (
        <form onSubmit={handleAddDevice} className="bg-[#111827] border border-[#1F2937] rounded p-4 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Device Name *</label>
            <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">IP Address *</label>
            <input required value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} placeholder="192.168.10.60" className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Category</label>
            <select value={form.device_type} onChange={(e) => setForm({ ...form, device_type: e.target.value })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Hostname</label>
            <input value={form.hostname} onChange={(e) => setForm({ ...form, hostname: e.target.value })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Location</label>
            <input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Monitored TCP Ports (comma-sep)</label>
            <input value={form.monitored_ports} onChange={(e) => setForm({ ...form, monitored_ports: e.target.value })} placeholder="80, 443" className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
          </div>
          <div className="flex items-center gap-3 pt-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={form.snmp_enabled} onChange={(e) => setForm({ ...form, snmp_enabled: e.target.checked, snmp_version: e.target.checked ? 'v2c' : 'none' })} />
              <span>Enable SNMP</span>
            </label>
          </div>
          {form.snmp_enabled && (
            <>
              <div>
                <label className="block text-slate-400 mb-1">SNMP Version</label>
                <select value={form.snmp_version} onChange={(e) => setForm({ ...form, snmp_version: e.target.value as 'v2c' | 'v3' })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
                  <option value="v2c">SNMP v2c</option>
                  <option value="v3">SNMP v3</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">SNMP Credential Profile</label>
                <select value={form.snmp_credential_id} onChange={(e) => setForm({ ...form, snmp_credential_id: e.target.value })} className="w-full px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
                  <option value="">Default from env</option>
                  {creds.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.version})</option>)}
                </select>
              </div>
            </>
          )}
          <div className="md:col-span-3 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowAdd(false)} className="px-3 py-1.5 border border-[#1F2937] rounded text-slate-300">Cancel</button>
            <button type="submit" className="px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white rounded font-medium">Save Device</button>
          </div>
        </form>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[200px] max-w-xs">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by name, IP, hostname..."
            className="w-full pl-8 pr-3 py-1.5 text-xs bg-[#111827] border border-[#1F2937] rounded text-slate-200"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-2.5 py-1.5 text-xs bg-[#111827] border border-[#1F2937] rounded text-slate-200"
        >
          <option value="">All Statuses</option>
          <option value="online">Online</option>
          <option value="warning">Warning</option>
          <option value="critical">Critical</option>
          <option value="offline">Offline</option>
        </select>
        <button onClick={load} className="p-1.5 bg-[#111827] border border-[#1F2937] rounded text-slate-400 hover:text-slate-200">
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Inventory Data Table */}
      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase tracking-wider text-slate-400">
            <tr>
              <th className="py-2.5 px-3">Device</th>
              <th className="py-2.5 px-3">IP Address</th>
              <th className="py-2.5 px-3">Category</th>
              <th className="py-2.5 px-3">Source</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3">Latency</th>
              <th className="py-2.5 px-3">Loss</th>
              <th className="py-2.5 px-3">CPU / Mem</th>
              <th className="py-2.5 px-3">Last Seen</th>
              <th className="py-2.5 px-3">Last Failure</th>
              {user?.role === 'admin' && <th className="py-2.5 px-3 text-right">Action</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {filtered.map((d) => (
              <tr
                key={d.id}
                onClick={() => navigate(`/devices/${d.id}`)}
                className="hover:bg-[#1A2234] cursor-pointer transition-colors"
              >
                <td className="py-2 px-3">
                  <div className="font-medium text-slate-100">{d.name}</div>
                  <div className="text-[11px] font-mono text-slate-400">{d.hostname || '—'}</div>
                </td>
                <td className="py-2 px-3 font-mono text-sky-400 tabular-nums">{d.ip_address}</td>
                <td className="py-2 px-3 text-slate-300">{d.device_type}</td>
                <td className="py-2 px-3">
                  <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono uppercase border ${d.discovery_source === 'auto' ? 'bg-sky-500/10 text-sky-300 border-sky-500/30' : 'bg-slate-500/10 text-slate-300 border-slate-500/30'}`}>
                    {d.discovery_source}
                  </span>
                </td>
                <td className="py-2 px-3"><StatusBadge status={d.status} /></td>
                <td className="py-2 px-3 font-mono tabular-nums">
                  {d.avg_latency_ms !== null ? `${d.avg_latency_ms.toFixed(2)} ms` : 'N/A'}
                </td>
                <td className="py-2 px-3 font-mono tabular-nums">
                  {d.packet_loss_pct !== null ? `${d.packet_loss_pct.toFixed(1)}%` : 'N/A'}
                </td>
                <td className="py-2 px-3 font-mono tabular-nums text-slate-300">
                  {d.cpu_usage !== null || d.memory_usage !== null
                    ? `${d.cpu_usage !== null ? `${d.cpu_usage.toFixed(0)}%` : 'N/A'} / ${d.memory_usage !== null ? `${d.memory_usage.toFixed(0)}%` : 'N/A'}`
                    : 'Unsupported'}
                </td>
                <td className="py-2 px-3 font-mono text-[11px] text-slate-400 tabular-nums">{formatUtcToLocal(d.last_seen_at)}</td>
                <td className="py-2 px-3 font-mono text-[11px] text-slate-400 tabular-nums">{formatUtcToLocal(d.last_failure_at)}</td>
                {user?.role === 'admin' && (
                  <td className="py-2 px-3 text-right">
                    <button
                      onClick={(e) => handleDelete(e, d.id, d.name)}
                      className="p-1 text-slate-500 hover:text-red-400"
                      title="Delete device"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
