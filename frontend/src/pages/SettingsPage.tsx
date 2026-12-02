import React, { useCallback, useEffect, useState } from 'react';
import { KeyRound, Plus, Save, Shield, Trash2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { apiRequest, formatUtcToLocal } from '../services/api';
import { SnmpCredential, ThresholdConfig, User } from '../types';

export function SettingsPage() {
  const { user } = useAuth();
  const [thresholds, setThresholds] = useState<ThresholdConfig | null>(null);
  const [creds, setCreds] = useState<SnmpCredential[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [credForm, setCredForm] = useState({
    name: '',
    version: 'v2c' as 'v2c' | 'v3',
    community: '',
    v3_username: '',
    v3_auth_protocol: 'SHA' as 'SHA' | 'MD5',
    v3_auth_key: '',
    v3_priv_protocol: 'AES' as 'AES' | 'DES',
    v3_priv_key: '',
  });

  const [userForm, setUserForm] = useState({
    username: '',
    email: '',
    password: '',
    full_name: 'NOC Operator',
    role: 'operator' as 'admin' | 'operator' | 'viewer',
  });

  const load = useCallback(async () => {
    const [t, c] = await Promise.all([
      apiRequest<ThresholdConfig>('/settings/thresholds'),
      apiRequest<SnmpCredential[]>('/settings/snmp-credentials'),
    ]);
    setThresholds(t);
    setCreds(c);
    if (user?.role === 'admin') {
      const u = await apiRequest<User[]>('/auth/users');
      setUsers(u);
    }
  }, [user]);

  useEffect(() => {
    load();
  }, [load]);

  const saveThresholds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!thresholds) return;
    setMsg(null);
    setErr(null);
    try {
      const updated = await apiRequest<ThresholdConfig>('/settings/thresholds', {
        method: 'PUT',
        body: JSON.stringify(thresholds),
      });
      setThresholds(updated);
      setMsg('Monitoring thresholds & polling interval updated.');
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Save failed');
    }
  };

  const addCredential = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      await apiRequest('/settings/snmp-credentials', {
        method: 'POST',
        body: JSON.stringify(credForm),
      });
      setCredForm({
        name: '',
        version: 'v2c',
        community: '',
        v3_username: '',
        v3_auth_protocol: 'SHA',
        v3_auth_key: '',
        v3_priv_protocol: 'AES',
        v3_priv_key: '',
      });
      setMsg('SNMP credential profile encrypted and stored (secrets are never exposed in UI).');
      await load();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Failed to create credential');
    }
  };

  const deleteCredential = async (id: number) => {
    await apiRequest(`/settings/snmp-credentials/${id}`, { method: 'DELETE' });
    await load();
  };

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      await apiRequest('/auth/users', {
        method: 'POST',
        body: JSON.stringify(userForm),
      });
      setUserForm({ username: '', email: '', password: '', full_name: 'NOC Operator', role: 'operator' });
      setMsg('NOC user created.');
      await load();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Failed to create user');
    }
  };

  const isAdmin = user?.role === 'admin';

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-slate-100">System Settings & Credential Vault</h1>
        <p className="text-xs text-slate-400">
          Polling intervals, fault thresholds, encrypted SNMP v2c/v3 profiles, and RBAC accounts.
        </p>
      </div>

      {msg && <div className="p-2.5 text-xs bg-emerald-950/40 border border-emerald-500/30 rounded text-emerald-300">{msg}</div>}
      {err && <div className="p-2.5 text-xs bg-red-950/40 border border-red-500/30 rounded text-red-300">{err}</div>}

      {/* Monitoring & Threshold Configuration */}
      {thresholds && (
        <form onSubmit={saveThresholds} className="bg-[#111827] border border-[#1F2937] rounded p-4 space-y-3 text-xs">
          <div className="font-semibold uppercase text-slate-300">Polling & Fault Thresholds</div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <NumInput label="Poll Interval (sec)" value={thresholds.poll_interval_seconds} onChange={(v) => setThresholds({ ...thresholds, poll_interval_seconds: v })} />
            <NumInput label="Consecutive Failures" value={thresholds.consecutive_failures_threshold} onChange={(v) => setThresholds({ ...thresholds, consecutive_failures_threshold: v })} />
            <NumInput label="Latency Warning (ms)" value={thresholds.latency_warning_ms} onChange={(v) => setThresholds({ ...thresholds, latency_warning_ms: v })} />
            <NumInput label="Latency Critical (ms)" value={thresholds.latency_critical_ms} onChange={(v) => setThresholds({ ...thresholds, latency_critical_ms: v })} />
            <NumInput label="Packet Loss Warn (%)" value={thresholds.packet_loss_warning_pct} onChange={(v) => setThresholds({ ...thresholds, packet_loss_warning_pct: v })} />
            <NumInput label="Packet Loss Crit (%)" value={thresholds.packet_loss_critical_pct} onChange={(v) => setThresholds({ ...thresholds, packet_loss_critical_pct: v })} />
            <NumInput label="Interface Util Warn (%)" value={thresholds.utilization_warning_pct} onChange={(v) => setThresholds({ ...thresholds, utilization_warning_pct: v })} />
            <NumInput label="Interface Util Crit (%)" value={thresholds.utilization_critical_pct} onChange={(v) => setThresholds({ ...thresholds, utilization_critical_pct: v })} />
          </div>
          {isAdmin && (
            <div className="flex justify-end">
              <button type="submit" className="px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white rounded flex items-center gap-1.5 font-medium">
                <Save className="w-3.5 h-3.5" /> Save Configuration
              </button>
            </div>
          )}
        </form>
      )}

      {/* SNMP Credentials Vault (Secrets Masked) */}
      <div className="bg-[#111827] border border-[#1F2937] rounded p-4 space-y-3 text-xs">
        <div className="flex items-center gap-2 font-semibold uppercase text-slate-300">
          <KeyRound className="w-4 h-4 text-amber-400" />
          SNMP Credentials Vault (Community Strings & Keys Encrypted at Rest, Never Exposed)
        </div>

        <table className="w-full text-left border border-[#1F2937]">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2 px-3">Profile Name</th>
              <th className="py-2 px-3">Version</th>
              <th className="py-2 px-3">V3 User / Auth / Priv</th>
              <th className="py-2 px-3">Secret Status</th>
              <th className="py-2 px-3">Created</th>
              {isAdmin && <th className="py-2 px-3 text-right">Action</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {creds.map((c) => (
              <tr key={c.id}>
                <td className="py-2 px-3 font-medium text-slate-200">{c.name}</td>
                <td className="py-2 px-3 font-mono text-sky-400">{c.version}</td>
                <td className="py-2 px-3 font-mono text-slate-400">
                  {c.version === 'v3' ? `${c.v3_username} (${c.v3_auth_protocol}/${c.v3_priv_protocol})` : 'Community Profile'}
                </td>
                <td className="py-2 px-3 font-mono text-emerald-400">
                  {c.has_community || c.has_v3_keys ? '******** (Encrypted)' : 'Unset'}
                </td>
                <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{formatUtcToLocal(c.created_at)}</td>
                {isAdmin && (
                  <td className="py-2 px-3 text-right">
                    <button onClick={() => deleteCredential(c.id)} className="text-slate-500 hover:text-red-400">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>

        {isAdmin && (
          <form onSubmit={addCredential} className="grid grid-cols-1 md:grid-cols-4 gap-2 pt-2 border-t border-[#1F2937]">
            <input required placeholder="Profile Name" value={credForm.name} onChange={(e) => setCredForm({ ...credForm, name: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
            <select value={credForm.version} onChange={(e) => setCredForm({ ...credForm, version: e.target.value as 'v2c' | 'v3' })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
              <option value="v2c">SNMP v2c</option>
              <option value="v3">SNMP v3</option>
            </select>
            {credForm.version === 'v2c' ? (
              <input type="password" required placeholder="Community String" value={credForm.community} onChange={(e) => setCredForm({ ...credForm, community: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
            ) : (
              <>
                <input required placeholder="SNMPv3 Username" value={credForm.v3_username} onChange={(e) => setCredForm({ ...credForm, v3_username: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
                <input type="password" required placeholder="Auth Key (SHA)" value={credForm.v3_auth_key} onChange={(e) => setCredForm({ ...credForm, v3_auth_key: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
                <input type="password" placeholder="Priv Key (AES)" value={credForm.v3_priv_key} onChange={(e) => setCredForm({ ...credForm, v3_priv_key: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
              </>
            )}
            <button type="submit" className="px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white rounded flex items-center justify-center gap-1 font-medium">
              <Plus className="w-3.5 h-3.5" /> Add SNMP Profile
            </button>
          </form>
        )}
      </div>

      {/* RBAC User Management */}
      {isAdmin && (
        <div className="bg-[#111827] border border-[#1F2937] rounded p-4 space-y-3 text-xs">
          <div className="flex items-center gap-2 font-semibold uppercase text-slate-300">
            <Shield className="w-4 h-4 text-sky-400" />
            RBAC Users
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
            {users.map((u) => (
              <div key={u.id} className="bg-[#090D16] border border-[#1F2937] rounded p-2.5 flex items-center justify-between">
                <div>
                  <div className="font-medium text-slate-200">{u.username}</div>
                  <div className="text-[11px] text-slate-400">{u.email}</div>
                </div>
                <span className="px-2 py-0.5 text-[10px] uppercase font-mono bg-sky-500/15 text-sky-300 border border-sky-500/30 rounded">
                  {u.role}
                </span>
              </div>
            ))}
          </div>
          <form onSubmit={createUser} className="grid grid-cols-1 md:grid-cols-5 gap-2 pt-2 border-t border-[#1F2937]">
            <input required placeholder="Username" value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
            <input required type="email" placeholder="Email" value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
            <input required type="password" placeholder="Password (min 8)" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded" />
            <select value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value as 'admin' | 'operator' | 'viewer' })} className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded">
              <option value="operator">operator</option>
              <option value="viewer">viewer</option>
              <option value="admin">admin</option>
            </select>
            <button type="submit" className="px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white rounded font-medium">
              Create User
            </button>
          </form>
        </div>
      )}
    </div>
  );
}

function NumInput({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) {
  return (
    <div>
      <label className="block text-slate-400 mb-1">{label}</label>
      <input
        type="number"
        step="any"
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded text-slate-100"
      />
    </div>
  );
}
