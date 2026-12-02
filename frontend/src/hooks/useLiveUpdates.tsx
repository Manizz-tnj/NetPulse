import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { getStoredToken } from '../services/api';
import { useAuth } from './useAuth';

export interface LiveEventPayload {
  type: string;
  timestamp?: string;
  data?: unknown;
  engine?: {
    running: boolean;
    last_update: string | null;
    cycle_count: number;
    last_error: string | null;
  };
}

interface LiveContextValue {
  wsConnected: boolean;
  engineRunning: boolean;
  lastUpdate: string | null;
  cycleCount: number;
  lastEvent: LiveEventPayload | null;
  subscribe: (fn: (evt: LiveEventPayload) => void) => () => void;
}

const LiveContext = createContext<LiveContextValue | null>(null);

export function LiveUpdatesProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [wsConnected, setWsConnected] = useState(false);
  const [engineRunning, setEngineRunning] = useState(false);
  const [lastUpdate, setLastUpdate] = useState<string | null>(null);
  const [cycleCount, setCycleCount] = useState(0);
  const [lastEvent, setLastEvent] = useState<LiveEventPayload | null>(null);

  const listenersRef = useRef<Set<(evt: LiveEventPayload) => void>>(new Set());
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);

  const subscribe = useCallback((fn: (evt: LiveEventPayload) => void) => {
    listenersRef.current.add(fn);
    return () => {
      listenersRef.current.delete(fn);
    };
  }, []);

  useEffect(() => {
    if (!user) {
      setWsConnected(false);
      setEngineRunning(false);
      return;
    }

    let cancelled = false;
    let attempt = 0;
    let pingInterval: number | null = null;

    const connect = () => {
      if (cancelled) return;
      const token = getStoredToken();
      if (!token) return;

      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const url = `${proto}//${window.location.host}/ws/live?token=${encodeURIComponent(token)}`;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setWsConnected(true);
        pingInterval = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 15000);
      };

      ws.onmessage = (msg) => {
        if (cancelled) return;
        try {
          const parsed: LiveEventPayload = JSON.parse(msg.data);
          if (parsed.engine) {
            setEngineRunning(parsed.engine.running);
            if (parsed.engine.last_update) setLastUpdate(parsed.engine.last_update);
            setCycleCount(parsed.engine.cycle_count);
          }
          if (parsed.type === 'metrics_update' && parsed.data && typeof parsed.data === 'object') {
            const d = parsed.data as { last_update?: string; cycle?: number };
            if (d.last_update) setLastUpdate(d.last_update);
            if (typeof d.cycle === 'number') setCycleCount(d.cycle);
            setEngineRunning(true);
          }
          setLastEvent(parsed);
          listenersRef.current.forEach((fn) => fn(parsed));
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (pingInterval) window.clearInterval(pingInterval);
        if (cancelled) return;
        setWsConnected(false);
        setEngineRunning(false);
        const delay = Math.min(10000, 1500 * Math.pow(1.5, attempt));
        attempt += 1;
        reconnectTimerRef.current = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (pingInterval) window.clearInterval(pingInterval);
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) wsRef.current.close();
      setWsConnected(false);
    };
  }, [user]);

  return (
    <LiveContext.Provider
      value={{ wsConnected, engineRunning, lastUpdate, cycleCount, lastEvent, subscribe }}
    >
      {children}
    </LiveContext.Provider>
  );
}

export function useLiveUpdates(): LiveContextValue {
  const ctx = useContext(LiveContext);
  if (!ctx) throw new Error('useLiveUpdates must be used within LiveUpdatesProvider');
  return ctx;
}
