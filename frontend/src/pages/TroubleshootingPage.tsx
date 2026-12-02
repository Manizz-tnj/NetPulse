import React, { useCallback, useEffect, useState } from 'react';
import { Play, Stethoscope } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { apiRequest, formatUtcToLocal } from '../services/api';
import { Device, DiagnosticResult } from '../types';

export function TroubleshootingPage() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [history, setHistory] = useState<DiagnosticResult[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>('');
  const [targetIp, setTargetIp] = useState('192.168.10.10');
  const [dnsDomain, setDnsDomain] = useState('web.lab.internal');
  const [tcpPort, setTcpPort] = useState(80);
  const [toolOutput, setToolOutput] = useState<string>('');
  const [activeReport, setActiveReport] = useState<DiagnosticResult | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [d, h] = await Promise.all([
      apiRequest<Device[]>('/devices'),
      apiRequest<DiagnosticResult[]>('/diagnostics/history'),
    ]);
    setDevices(d);
    setHistory(h);
    if (!selectedDeviceId && d.length > 0) setSelectedDeviceId(String(d[0].id));
  }, [selectedDeviceId]);

  useEffect(() => {
    load();
  }, [load]);

  const runTool = async (kind: 'ping' | 'traceroute' | 'dns' | 'tcp' | 'routes') => {
    setBusy(true);
    try {
      let res: unknown;
      if (kind === 'ping') {
        res = await apiRequest('/diagnostics/ping', { method: 'POST', body: JSON.stringify({ target_ip: targetIp, count: 4 }) });
      } else if (kind === 'traceroute') {
        res = await apiRequest('/diagnostics/traceroute', { method: 'POST', body: JSON.stringify({ target_ip: targetIp, max_hops: 15 }) });
      } else if (kind === 'dns') {
        res = await apiRequest('/diagnostics/dns', { method: 'POST', body: JSON.stringify({ domain: dnsDomain }) });
      } else if (kind === 'tcp') {
        res = await apiRequest('/diagnostics/tcp', { method: 'POST', body: JSON.stringify({ target_ip: targetIp, port: tcpPort }) });
      } else {
        res = await apiRequest('/diagnostics/routes');
      }
      setToolOutput(JSON.stringify(res, null, 2));
    } catch (err) {
      setToolOutput(`Error: ${err instanceof Error ? err.message : 'Failed'}`);
    } finally {
      setBusy(false);
    }
  };

  const runFullReport = async () => {
    if (!selectedDeviceId) return;
    setBusy(true);
    try {
      const res = await apiRequest<DiagnosticResult>('/diagnostics/run', {
        method: 'POST',
        body: JSON.stringify({ device_id: Number(selectedDeviceId) }),
      });
      setActiveReport(res);
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-slate-100">Automated Troubleshooting & Network Diagnostics</h1>
        <p className="text-xs text-slate-400">
          Non-destructive protocol diagnostics restricted to authorized lab networks.
        </p>
      </div>

      {/* Full Automated Diagnostic Runner */}
      <div className="bg-[#111827] border border-[#1F2937] rounded p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-300">
            <Stethoscope className="w-4 h-4 text-sky-400" />
            Automated Device Diagnostic Engine
          </div>
          <div className="flex items-center gap-2 text-xs">
            <select
              value={selectedDeviceId}
              onChange={(e) => setSelectedDeviceId(e.target.value)}
              className="px-2.5 py-1.5 bg-[#090D16] border border-[#1F2937] rounded text-slate-200"
            >
              {devices.map((d) => (
                <option key={d.id} value={d.id}>{d.name} ({d.ip_address})</option>
              ))}
            </select>
            <button
              onClick={runFullReport}
              disabled={busy}
              className="px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white font-medium rounded flex items-center gap-1.5 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" /> Run Full Diagnosis
            </button>
          </div>
        </div>

        {activeReport && (
          <div className="bg-[#090D16] border border-[#1F2937] rounded p-3 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-100">{activeReport.problem_summary}</span>
              <span className="font-mono text-slate-400">{activeReport.duration_ms} ms</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {activeReport.checks_json.map((c, idx) => (
                <div key={idx} className="bg-[#111827] border border-[#1F2937] rounded p-2 flex items-start justify-between gap-2">
                  <div>
                    <div className="font-medium text-slate-200">{c.name}</div>
                    <div className="text-[11px] text-slate-400">{c.detail}</div>
                  </div>
                  <StatusBadge status={c.status} />
                </div>
              ))}
            </div>
            <div>
              <div className="text-slate-400 font-semibold">Possible Explanation</div>
              <p className="text-slate-200 mt-0.5">{activeReport.possible_explanation}</p>
            </div>
            <div>
              <div className="text-slate-400 font-semibold">Recommended Checks</div>
              <ul className="list-disc list-inside text-slate-300 mt-0.5 space-y-0.5">
                {activeReport.recommended_checks_json.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          </div>
        )}
      </div>

      {/* Individual Diagnostic Probes */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#111827] border border-[#1F2937] rounded p-4 space-y-3 text-xs">
          <div className="font-semibold uppercase text-slate-300">Manual Diagnostic Probes</div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-400 mb-1">Target IP (Authorized Range)</label>
              <input value={targetIp} onChange={(e) => setTargetIp(e.target.value)} className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">TCP Port</label>
              <input type="number" value={tcpPort} onChange={(e) => setTcpPort(Number(e.target.value))} className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
            </div>
            <div className="col-span-2">
              <label className="block text-slate-400 mb-1">DNS Domain</label>
              <input value={dnsDomain} onChange={(e) => setDnsDomain(e.target.value)} className="w-full px-2.5 py-1.5 font-mono bg-[#090D16] border border-[#1F2937] rounded" />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => runTool('ping')} disabled={busy} className="px-3 py-1.5 bg-[#090D16] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-200">Ping</button>
            <button onClick={() => runTool('traceroute')} disabled={busy} className="px-3 py-1.5 bg-[#090D16] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-200">Traceroute</button>
            <button onClick={() => runTool('tcp')} disabled={busy} className="px-3 py-1.5 bg-[#090D16] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-200">TCP Port Test</button>
            <button onClick={() => runTool('dns')} disabled={busy} className="px-3 py-1.5 bg-[#090D16] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-200">DNS Lookup</button>
            <button onClick={() => runTool('routes')} disabled={busy} className="px-3 py-1.5 bg-[#090D16] border border-[#1F2937] hover:border-sky-500/40 rounded text-slate-200">Route Table</button>
          </div>
        </div>

        <div className="bg-[#111827] border border-[#1F2937] rounded p-3 flex flex-col">
          <div className="text-xs font-semibold uppercase text-slate-300 mb-2">Probe Output</div>
          <pre className="flex-1 min-h-[160px] max-h-60 overflow-auto bg-[#090D16] border border-[#1F2937] rounded p-2.5 text-[11px] font-mono text-emerald-300 whitespace-pre-wrap">
            {toolOutput || 'Select a diagnostic probe to inspect real network output.'}
          </pre>
        </div>
      </div>

      {/* Diagnostic History */}
      <div className="bg-[#111827] border border-[#1F2937] rounded overflow-x-auto">
        <div className="px-3 py-2 border-b border-[#1F2937] text-xs font-semibold uppercase text-slate-300">
          Recent Diagnostic Reports
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#0F1522] border-b border-[#1F2937] text-[11px] uppercase text-slate-400">
            <tr>
              <th className="py-2 px-3">Executed</th>
              <th className="py-2 px-3">Target IP</th>
              <th className="py-2 px-3">Summary</th>
              <th className="py-2 px-3">Triggered By</th>
              <th className="py-2 px-3">Duration</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1F2937]">
            {history.length === 0 ? (
              <tr><td colSpan={5} className="py-5 text-center text-slate-500">No diagnostic reports recorded yet.</td></tr>
            ) : (
              history.map((h) => (
                <tr key={h.id} onClick={() => setActiveReport(h)} className="hover:bg-[#1A2234] cursor-pointer">
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{formatUtcToLocal(h.executed_at)}</td>
                  <td className="py-2 px-3 font-mono text-sky-400">{h.target_ip}</td>
                  <td className="py-2 px-3 text-slate-200">{h.problem_summary}</td>
                  <td className="py-2 px-3 font-mono text-slate-300">{h.triggered_by}</td>
                  <td className="py-2 px-3 font-mono text-slate-400">{h.duration_ms} ms</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
