// WebSocket Hook for Real-time Data

import { useEffect, useRef, useCallback, useState } from 'react';
import {
  WebSocketService,
  WebSocketEventType,
  WebSocketCallback,
  liveDataWebSocket,
  accountWebSocket,
  systemWebSocket,
} from '../services/websocket';
import { WebSocketMessage } from '../types/api';

export interface UseWebSocketOptions {
  autoConnect?: boolean;
  reconnectOnMount?: boolean;
  onConnect?: () => void;
  onDisconnect?: () => void;
  onError?: (error: Event) => void;
}

export interface UseWebSocketReturn {
  isConnected: boolean;
  connectionState: string;
  reconnectAttempts: number;
  connect: () => Promise<void>;
  disconnect: () => void;
  subscribe: (eventType: WebSocketEventType, callback: WebSocketCallback) => () => void;
}

// Generic WebSocket hook
export function useWebSocket(
  service: WebSocketService,
  endpoint: string,
  options: UseWebSocketOptions = {}
): UseWebSocketReturn {
  const {
    autoConnect = true,
    reconnectOnMount = true,
    onConnect,
    onDisconnect,
    onError,
  } = options;

  const [isConnected, setIsConnected] = useState(false);
  const [connectionState, setConnectionState] = useState('disconnected');
  const [reconnectAttempts, setReconnectAttempts] = useState(0);
  
  const onConnectRef = useRef(onConnect);
  const onDisconnectRef = useRef(onDisconnect);
  const onErrorRef = useRef(onError);

  // Update refs
  useEffect(() => {
    onConnectRef.current = onConnect;
    onDisconnectRef.current = onDisconnect;
    onErrorRef.current = onError;
  });

  // Connection functions
  const connect = useCallback(async () => {
    try {
      await service.connect(endpoint);
      setIsConnected(service.isConnected);
      setConnectionState(service.connectionState);
      onConnectRef.current?.();
    } catch (error) {
      onErrorRef.current?.(error as Event);
      throw error;
    }
  }, [service, endpoint]);

  const disconnect = useCallback(() => {
    service.disconnect();
    setIsConnected(false);
    setConnectionState('disconnected');
    onDisconnectRef.current?.();
  }, [service]);

  const subscribe = useCallback(
    (eventType: WebSocketEventType, callback: WebSocketCallback) => {
      return service.subscribe(eventType, callback);
    },
    [service]
  );

  // Auto-connect on mount
  useEffect(() => {
    if (autoConnect) {
      connect().catch(console.error);
    }

    return () => {
      if (reconnectOnMount) {
        disconnect();
      }
    };
  }, [autoConnect, reconnectOnMount, connect, disconnect]);

  // Status polling
  useEffect(() => {
    const interval = setInterval(() => {
      setIsConnected(service.isConnected);
      setConnectionState(service.connectionState);
      setReconnectAttempts(service.reconnectAttemptsCount);
    }, 1000);

    return () => clearInterval(interval);
  }, [service]);

  return {
    isConnected,
    connectionState,
    reconnectAttempts,
    connect,
    disconnect,
    subscribe,
  };
}

// Specific WebSocket hooks
export function useLiveDataWebSocket(options?: UseWebSocketOptions) {
  return useWebSocket(liveDataWebSocket, '/ws/live-data', options);
}

export function useAccountWebSocket(options?: UseWebSocketOptions) {
  return useWebSocket(accountWebSocket, '/ws/account-updates', options);
}

export function useSystemWebSocket(options?: UseWebSocketOptions) {
  return useWebSocket(systemWebSocket, '/ws/system-events', options);
}

// Market data hook
export function useMarketData(symbols: string[] = []) {
  const [quotes, setQuotes] = useState<Record<string, any>>({});
  const { subscribe, isConnected } = useLiveDataWebSocket();

  useEffect(() => {
    const unsubscribe = subscribe('market_data', (message) => {
      if (message.type === 'market_data' && message.data) {
        const { symbol } = message.data;
        setQuotes(prev => ({
          ...prev,
          [symbol]: {
            ...prev[symbol],
            ...message.data,
            timestamp: new Date(message.timestamp),
          },
        }));
      }
    });

    return unsubscribe;
  }, [subscribe]);

  return {
    quotes,
    isConnected,
    symbols: Object.keys(quotes),
  };
}

// Account updates hook
export function useAccountUpdates() {
  const [accountData, setAccountData] = useState<Record<string, any>>({});
  const { subscribe, isConnected } = useAccountWebSocket();

  useEffect(() => {
    const unsubscribe = subscribe('account_update', (message) => {
      if (message.type === 'account_update' && message.data) {
        const { account_id, field, value } = message.data;
        setAccountData(prev => ({
          ...prev,
          [account_id]: {
            ...prev[account_id],
            [field]: value,
            lastUpdated: new Date(message.timestamp),
          },
        }));
      }
    });

    return unsubscribe;
  }, [subscribe]);

  return {
    accountData,
    isConnected,
  };
}

// System events hook
export function useSystemEvents() {
  const [events, setEvents] = useState<any[]>([]);
  const { subscribe, isConnected } = useSystemWebSocket();

  useEffect(() => {
    const unsubscribe = subscribe('system_event', (message) => {
      if (message.type === 'system_event' && message.data) {
        setEvents(prev => [
          {
            ...message.data,
            id: `${Date.now()}_${Math.random()}`,
            timestamp: new Date(message.timestamp),
          },
          ...prev.slice(0, 99), // Keep last 100 events
        ]);
      }
    });

    return unsubscribe;
  }, [subscribe]);

  return {
    events,
    isConnected,
    clearEvents: () => setEvents([]),
  };
}
