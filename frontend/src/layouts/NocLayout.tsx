import React, { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Bell,
  Cable,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Network,
  Radar,
  Server,
  Settings,
  ShieldAlert,
  Stethoscope,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { formatUtcToLocal } from '../services/api';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/topology', label: 'Network Topology', icon: Network },
  { to: '/devices', label: 'Devices', icon: Server },
  { to: '/performance', label: 'Performance', icon: Activity },
  { to: '/interfaces', label: 'Interfaces', icon: Cable },
  { to: '/traffic', label: 'Traffic Analysis', icon: Radar },
  { to: '/faults', label: 'Fault Detection', icon: ShieldAlert },
  { to: '/troubleshooting', label: 'Troubleshooting', icon: Stethoscope },
  { to: '/alerts', label: 'Alerts', icon: Bell },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function NocLayout() {
  const { user, logout } = useAuth();
  const { wsConnected, engineRunning, lastUpdate } = useLiveUpdates();
  const [clock, setClock] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div className="min-h-screen flex bg-[#090D16] text-slate-200">
      {/* Fixed Compact NOC Sidebar */}
      <aside className="w-56 shrink-0 bg-[#0D1320] border-r border-[#1F2937] flex flex-col fixed inset-y-0 left-0 z-30">
        <div className="h-12 px-4 flex items-center gap-2.5 border-b border-[#1F2937] bg-[#0B101B]">
          <div className="w-7 h-7 rounded bg-sky-600/20 border border-sky-500/40 flex items-center justify-center text-sky-400">
            <Activity className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-100 leading-none">
              NetPulse
            </div>
            <div className="text-[10px] text-slate-400 tracking-wider uppercase mt-0.5">
              NOC Platform
            </div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto py-2 px-2 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2 text-xs font-medium rounded transition-colors ${
                    isActive
                      ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-[#161F30] border border-transparent'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#1F2937] text-[11px] text-slate-500 space-y-1">
          <div className="flex items-center justify-between">
            <span>Lab Subnet</span>
            <span className="font-mono text-slate-300">192.168.10.0/24</span>
          </div>
          <div className="flex items-center justify-between">
            <span>Engine</span>
            <span className={engineRunning && wsConnected ? 'text-emerald-400' : 'text-red-400'}>
              {engineRunning && wsConnected ? 'ACTIVE' : 'OFFLINE'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 pl-56 flex flex-col min-w-0">
        {/* Top NOC Status Bar */}
        <header className="h-12 bg-[#0D1320] border-b border-[#1F2937] px-4 flex items-center justify-between sticky top-0 z-20 text-xs">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-1.5">
              <span className="text-slate-400">Monitor:</span>
              <span
                className={`px-1.5 py-0.5 rounded font-mono text-[11px] border ${
                  engineRunning && wsConnected
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                    : 'bg-red-500/10 text-red-400 border-red-500/30'
                }`}
              >
                {engineRunning && wsConnected ? 'POLLING ACTIVE' : 'DISCONNECTED'}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              {wsConnected ? (
                <Wifi className="w-3.5 h-3.5 text-emerald-400" />
              ) : (
                <WifiOff className="w-3.5 h-3.5 text-red-400" />
              )}
              <span className={wsConnected ? 'text-emerald-400 font-medium' : 'text-red-400 font-medium'}>
                {wsConnected ? 'WS LIVE' : 'WS DISCONNECTED'}
              </span>
            </div>

            <div className="hidden md:flex items-center gap-1.5 text-slate-400">
              <span>Last Update:</span>
              <span className="font-mono text-slate-200 tabular-nums">
                {lastUpdate ? formatUtcToLocal(lastUpdate) : 'Awaiting poll...'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <div className="hidden lg:block font-mono text-[11px] text-slate-400 tabular-nums">
              {clock.toLocaleTimeString()} | UTC {clock.toISOString().slice(11, 19)}
            </div>

            <div className="flex items-center gap-2 pl-3 border-l border-[#1F2937]">
              <div className="text-right leading-tight">
                <div className="text-slate-200 font-medium">{user?.username}</div>
                <div className="text-[10px] uppercase tracking-wider text-sky-400">{user?.role}</div>
              </div>
              <button
                onClick={logout}
                title="Sign out"
                className="p-1.5 rounded border border-[#1F2937] text-slate-400 hover:text-red-400 hover:border-red-500/30 transition-colors"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </header>

        {/* Visible Backend Disconnection Warning */}
        {!wsConnected && (
          <div className="bg-red-950/80 border-b border-red-500/40 px-4 py-1.5 flex items-center gap-2 text-xs text-red-200">
            <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
            <span>
              Backend WebSocket telemetry stream is disconnected. Attempting automatic reconnection — displayed metrics are not live.
            </span>
          </div>
        )}

        <main className="flex-1 p-4 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
