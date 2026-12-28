import { useEffect, useRef, useState } from 'react';

export interface WSEvent<T = Record<string, unknown>> {
  event_id: string;
  event_type: string;
  timestamp: string;
  uav_id?: string | null;
  mission_id?: string | null;
  payload: T;
}

export function useWebSocket<T = Record<string, unknown>>(channelPath: string | null) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WSEvent<T> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!channelPath) return;
    let active = true;
    let retryTimer: number | undefined;

    const connect = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const base = import.meta.env.VITE_WS_BASE_URL || `${protocol}//${window.location.host}/ws`;
      const ws = new WebSocket(`${base}${channelPath}`);
      wsRef.current = ws;

      ws.onopen = () => {
        if (active) setConnected(true);
      };
      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as WSEvent<T>;
          if (active) setLastEvent(parsed);
        } catch {
          // ignore malformed messages
        }
      };
      ws.onclose = () => {
        if (active) {
          setConnected(false);
          retryTimer = window.setTimeout(connect, 2500);
        }
      };
    };

    connect();
    return () => {
      active = false;
      if (retryTimer) window.clearTimeout(retryTimer);
      wsRef.current?.close();
    };
  }, [channelPath]);

  return { connected, lastEvent };
}
