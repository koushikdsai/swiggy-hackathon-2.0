import { useEffect, useState } from 'react';
import { subscribeDemoForecast } from './demoApi';

const IS_STATIC_DEMO = import.meta.env.VITE_DEMO_STATIC === 'true';

export function useForecastSocket(kitchenId, onUpdate) {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!kitchenId) return;

    if (IS_STATIC_DEMO) {
      setConnected(true);
      return subscribeDemoForecast(kitchenId, onUpdate);
    }

    let closed = false;
    let ws;
    let retryTimer;

    const connect = () => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const customBase = import.meta.env.VITE_WS_BASE_URL;
      const wsUrl = customBase
        ? `${customBase}/ws/forecast/${kitchenId}`
        : `${proto}//${window.location.host}/ws/forecast/${kitchenId}`;
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          if (onUpdate) onUpdate(data);
        } catch {
          // ignore malformed messages
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) {
          retryTimer = setTimeout(connect, 2500);
        }
      };
      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      closed = true;
      clearTimeout(retryTimer);
      if (ws) ws.close();
    };
  }, [kitchenId, onUpdate]);

  return connected;
}
