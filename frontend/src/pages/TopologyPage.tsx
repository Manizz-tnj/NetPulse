import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { useLiveUpdates } from '../hooks/useLiveUpdates';
import { apiRequest } from '../services/api';
import { TopologyMap } from '../topology/TopologyMap';
import { TopologyData } from '../types';

export function TopologyPage() {
  const { subscribe } = useLiveUpdates();
  const [topology, setTopology] = useState<TopologyData | null>(null);

  const loadTopology = useCallback(async () => {
    const data = await apiRequest<TopologyData>('/topology');
    setTopology(data);
  }, []);

  useEffect(() => {
    loadTopology();
    return subscribe((evt) => {
      if (evt.type === 'metrics_update' || evt.type === 'alert_event') {
        loadTopology();
      }
    });
  }, [loadTopology, subscribe]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Network Topology</h1>
          <p className="text-xs text-slate-400">
            Live logical topology of virtual router, L2 switch, enterprise servers, clients, and NetPulse collector.
          </p>
        </div>
        <button
          onClick={loadTopology}
          className="px-3 py-1.5 text-xs bg-[#111827] border border-[#1F2937] hover:border-sky-500/40 rounded flex items-center gap-1.5 text-slate-200"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Map
        </button>
      </div>

      <div className="bg-[#111827] border border-[#1F2937] rounded p-4">
        <div className="flex items-center gap-5 text-[11px] text-slate-400 mb-3">
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Online / Up
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Warning / Degraded
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500" /> Critical / Offline / Link Down
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-slate-500" /> Unknown
          </span>
          <span className="ml-auto text-slate-500">Click any node to inspect live telemetry</span>
        </div>

        <TopologyMap topology={topology} />
      </div>
    </div>
  );
}
