import React, { useMemo, useState } from 'react';
import { TopologyData } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface Props {
  topology: TopologyData | null;
  compact?: boolean;
  onSelectNode?: (deviceId: number) => void;
}

const STATUS_HEX: Record<string, string> = {
  online: '#10B981',
  up: '#10B981',
  warning: '#F59E0B',
  degraded: '#F59E0B',
  critical: '#EF4444',
  offline: '#EF4444',
  down: '#EF4444',
  unknown: '#6B7280',
};

export function TopologyMap({ topology, compact = false, onSelectNode }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const positioned = useMemo(() => {
    if (!topology || topology.nodes.length === 0) return { nodes: [], byId: new Map() };

    const width = 820;
    const routers = topology.nodes.filter((n) => n.device_type === 'Router' || n.device_type === 'Firewall');
    const switches = topology.nodes.filter((n) => n.device_type === 'Switch');
    const others = topology.nodes.filter(
      (n) => n.device_type !== 'Router' && n.device_type !== 'Firewall' && n.device_type !== 'Switch'
    );

    const coords = new Map<number, { x: number; y: number }>();

    const placeRow = (list: typeof topology.nodes, y: number) => {
      const count = list.length;
      if (count === 0) return;
      const step = width / (count + 1);
      list.forEach((n, i) => {
        coords.set(n.id, { x: Math.round(step * (i + 1)), y });
      });
    };

    placeRow(routers, 64);
    placeRow(switches, 175);
    placeRow(others, 305);

    const byId = new Map<number, (typeof topology.nodes)[number] & { x: number; y: number }>();
    topology.nodes.forEach((n) => {
      const c = coords.get(n.id) || { x: 410, y: 200 };
      byId.set(n.id, { ...n, ...c });
    });

    return { nodes: Array.from(byId.values()), byId };
  }, [topology]);

  const selectedNode = selectedId ? positioned.byId.get(selectedId) : null;

  if (!topology || topology.nodes.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-xs text-slate-500 border border-dashed border-[#1F2937] rounded">
        No topology nodes discovered yet.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="bg-[#090D16] border border-[#1F2937] rounded overflow-hidden">
        <svg
          viewBox="0 0 820 375"
          className={`w-full ${compact ? 'h-64' : 'h-[430px]'} select-none`}
        >
          <defs>
            <pattern id="noc-grid" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#141C2B" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="820" height="375" fill="url(#noc-grid)" />

          {/* Links */}
          {topology.links.map((lk) => {
            const src = positioned.byId.get(lk.source);
            const dst = positioned.byId.get(lk.target);
            if (!src || !dst) return null;
            const color = STATUS_HEX[lk.status] || STATUS_HEX.unknown;
            const dashed = lk.status === 'down' ? '5 4' : undefined;
            const midX = (src.x + dst.x) / 2;
            const midY = (src.y + dst.y) / 2;
            return (
              <g key={lk.id}>
                <line
                  x1={src.x}
                  y1={src.y}
                  x2={dst.x}
                  y2={dst.y}
                  stroke={color}
                  strokeWidth={lk.link_type === 'uplink' ? 2.5 : 1.5}
                  strokeDasharray={dashed}
                  strokeOpacity={0.75}
                />
                {!compact && lk.latency_ms !== null && (
                  <g transform={`translate(${midX}, ${midY})`}>
                    <rect
                      x="-22"
                      y="-8"
                      width="44"
                      height="15"
                      rx="3"
                      fill="#0D1320"
                      stroke="#1F2937"
                    />
                    <text
                      textAnchor="middle"
                      y="3"
                      className="fill-slate-300 text-[9px] font-mono"
                    >
                      {lk.latency_ms.toFixed(1)}ms
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Nodes */}
          {positioned.nodes.map((node) => {
            const color = STATUS_HEX[node.status] || STATUS_HEX.unknown;
            const isSelected = selectedId === node.id;
            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                className="cursor-pointer"
                onClick={() => {
                  setSelectedId(node.id);
                  onSelectNode?.(node.id);
                }}
              >
                <rect
                  x="-54"
                  y="-24"
                  width="108"
                  height="48"
                  rx="4"
                  fill="#111827"
                  stroke={isSelected ? '#38BDF8' : color}
                  strokeWidth={isSelected ? 2 : 1.5}
                />
                <circle cx="-41" cy="-10" r="4" fill={color} />
                <text
                  x="-32"
                  y="-7"
                  className="fill-slate-100 text-[10px] font-semibold"
                >
                  {node.name.length > 13 ? `${node.name.slice(0, 12)}…` : node.name}
                </text>
                <text
                  x="0"
                  y="7"
                  textAnchor="middle"
                  className="fill-sky-400 text-[9px] font-mono"
                >
                  {node.ip_address}
                </text>
                <text
                  x="0"
                  y="18"
                  textAnchor="middle"
                  className="fill-slate-400 text-[8px] uppercase"
                >
                  {node.device_type}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {!compact && selectedNode && (
        <div className="bg-[#111827] border border-[#1F2937] rounded p-3 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-3">
            <StatusBadge status={selectedNode.status} />
            <div>
              <div className="font-semibold text-slate-100">{selectedNode.name}</div>
              <div className="font-mono text-slate-400 text-[11px]">
                {selectedNode.ip_address} ({selectedNode.hostname || 'no hostname'})
              </div>
            </div>
          </div>
          <div className="flex items-center gap-6 font-mono text-[11px] tabular-nums">
            <div>
              <span className="text-slate-400">Type: </span>
              <span className="text-slate-200">{selectedNode.device_type}</span>
            </div>
            <div>
              <span className="text-slate-400">Latency: </span>
              <span className="text-slate-200">
                {selectedNode.avg_latency_ms !== null ? `${selectedNode.avg_latency_ms.toFixed(2)} ms` : 'N/A'}
              </span>
            </div>
            <div>
              <span className="text-slate-400">Loss: </span>
              <span className="text-slate-200">
                {selectedNode.packet_loss_pct !== null ? `${selectedNode.packet_loss_pct.toFixed(1)}%` : 'N/A'}
              </span>
            </div>
            <div>
              <span className="text-slate-400">CPU: </span>
              <span className="text-slate-200">
                {selectedNode.cpu_usage !== null ? `${selectedNode.cpu_usage.toFixed(1)}%` : 'N/A'}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
