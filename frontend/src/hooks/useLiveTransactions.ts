import { useEffect, useRef, useState } from 'react';
import { SimulationState, TransactionRow } from '../types/finance';

export type WsConnectionState = 'CONNECTED' | 'RECONNECTING' | 'DISCONNECTED';

function resolveWsUrl(): string {
  const apiHost = (import.meta.env.VITE_API_HOST || '').trim();
  if (apiHost) {
    if (apiHost.startsWith('http')) {
      return apiHost.replace(/^http/, 'ws').replace(/\/+$/, '') + '/ws/transactions';
    }
    const cleanHost = apiHost.replace(/\/+$/, '');
    const fullHost = cleanHost.includes('.') ? cleanHost : `${cleanHost}.onrender.com`;
    return `wss://${fullHost}/ws/transactions`;
  }
  const configured = (import.meta.env.VITE_WS_URL || '').trim();
  if (configured) return configured;
  const apiBase = (import.meta.env.VITE_API_BASE_URL || '').trim();
  if (apiBase) {
    return apiBase.replace(/^http/, 'ws').replace(/\/+$/, '') + '/ws/transactions';
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws/transactions`;
}

export function useLiveTransactions(maxBuffer = 60) {
  const [wsStatus, setWsStatus] = useState<WsConnectionState>('RECONNECTING');
  const [liveTransactions, setLiveTransactions] = useState<TransactionRow[]>([]);
  const [simulatorState, setSimulatorState] = useState<SimulationState | null>(null);
  const [lastBatchTimestamp, setLastBatchTimestamp] = useState<string | null>(null);
  const seenIdsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    let active = true;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;

    const connect = () => {
      if (!active) return;
      setWsStatus('RECONNECTING');
      ws = new WebSocket(resolveWsUrl());

      ws.onopen = () => {
        if (!active) return;
        setWsStatus('CONNECTED');
        pingTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (event) => {
        if (!active) return;
        try {
          const payload = JSON.parse(event.data);
          if (payload.simulator) {
            setSimulatorState(payload.simulator);
          }
          if (payload.type === 'transactions_batch' && Array.isArray(payload.transactions)) {
            setLastBatchTimestamp(payload.timestamp || new Date().toISOString());
            const fresh: TransactionRow[] = [];
            for (const tx of payload.transactions as TransactionRow[]) {
              if (!seenIdsRef.current.has(tx.transaction_id)) {
                seenIdsRef.current.add(tx.transaction_id);
                fresh.push(tx);
              }
            }
            if (fresh.length > 0) {
              setLiveTransactions((prev) => [...fresh.reverse(), ...prev].slice(0, maxBuffer));
            }
          }
        } catch {
          // Ignore malformed frames cleanly
        }
      };

      ws.onclose = () => {
        if (!active) return;
        setWsStatus('DISCONNECTED');
        if (pingTimer) window.clearInterval(pingTimer);
        reconnectTimer = window.setTimeout(connect, 2500);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      active = false;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (pingTimer) window.clearInterval(pingTimer);
      ws?.close();
    };
  }, [maxBuffer]);

  return {
    wsStatus,
    liveTransactions,
    simulatorState,
    setSimulatorState,
    lastBatchTimestamp,
  };
}
