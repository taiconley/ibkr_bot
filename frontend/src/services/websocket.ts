// WebSocket Service for Real-time Data

import {
  WebSocketMessage,
  MarketDataMessage,
  AccountUpdateMessage,
  SystemEventMessage,
} from '../types/api';

export type WebSocketEventType = 'market_data' | 'account_update' | 'system_event';

export interface WebSocketConfig {
  url: string;
  reconnectInterval: number;
  maxReconnectAttempts: number;
  heartbeatInterval: number;
}

export type WebSocketCallback = (message: WebSocketMessage) => void;

class WebSocketService {
  private ws: WebSocket | null = null;
  private config: WebSocketConfig;
  private callbacks: Map<WebSocketEventType, Set<WebSocketCallback>> = new Map();
  private reconnectAttempts = 0;
  private reconnectTimeout: NodeJS.Timeout | null = null;
  private heartbeatInterval: NodeJS.Timeout | null = null;
  private connectionId: string | null = null;
  private isConnecting = false;

  constructor(config?: Partial<WebSocketConfig>) {
    this.config = {
      url: process.env.NEXT_PUBLIC_WS_BASE_URL || 'ws://localhost:8000',
      reconnectInterval: 5000,
      maxReconnectAttempts: 10,
      heartbeatInterval: 30000,
      ...config,
    };

    // Generate unique connection ID
    this.connectionId = `frontend_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  // Connection Management
  connect(endpoint: string = '/ws/system-events'): Promise<void> {
    return new Promise((resolve, reject) => {
      if (this.isConnecting || (this.ws && this.ws.readyState === WebSocket.OPEN)) {
        resolve();
        return;
      }

      this.isConnecting = true;
      const wsUrl = `${this.config.url}${endpoint}/${this.connectionId}`;

      try {
        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
          console.log('WebSocket connected to:', wsUrl);
          this.isConnecting = false;
          this.reconnectAttempts = 0;
          this.startHeartbeat();
          resolve();
        };

        this.ws.onmessage = (event) => {
          this.handleMessage(event.data);
        };

        this.ws.onclose = (event) => {
          console.log('WebSocket closed:', event.code, event.reason);
          this.isConnecting = false;
          this.stopHeartbeat();
          
          if (this.reconnectAttempts < this.config.maxReconnectAttempts) {
            this.scheduleReconnect(endpoint);
          } else {
            console.error('Max reconnection attempts reached');
            reject(new Error('WebSocket connection failed'));
          }
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          this.isConnecting = false;
          reject(error);
        };

      } catch (error) {
        this.isConnecting = false;
        reject(error);
      }
    });
  }

  disconnect(): void {
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
      this.reconnectTimeout = null;
    }

    this.stopHeartbeat();

    if (this.ws) {
      this.ws.close(1000, 'Client disconnect');
      this.ws = null;
    }

    this.reconnectAttempts = 0;
  }

  // Event Subscription
  subscribe(eventType: WebSocketEventType, callback: WebSocketCallback): () => void {
    if (!this.callbacks.has(eventType)) {
      this.callbacks.set(eventType, new Set());
    }
    
    this.callbacks.get(eventType)!.add(callback);

    // Return unsubscribe function
    return () => {
      const callbacks = this.callbacks.get(eventType);
      if (callbacks) {
        callbacks.delete(callback);
        if (callbacks.size === 0) {
          this.callbacks.delete(eventType);
        }
      }
    };
  }

  // Specific endpoint connections
  async connectToLiveData(): Promise<void> {
    return this.connect(`/ws/live-data`);
  }

  async connectToAccountUpdates(): Promise<void> {
    return this.connect(`/ws/account-updates`);
  }

  async connectToSystemEvents(): Promise<void> {
    return this.connect(`/ws/system-events`);
  }

  // Message handling
  private handleMessage(data: string): void {
    try {
      const message: WebSocketMessage = JSON.parse(data);
      
      // Emit to specific event type subscribers
      const callbacks = this.callbacks.get(message.type as WebSocketEventType);
      if (callbacks) {
        callbacks.forEach(callback => {
          try {
            callback(message);
          } catch (error) {
            console.error('Error in WebSocket callback:', error);
          }
        });
      }

      // Handle heartbeat responses
      if (message.type === 'heartbeat') {
        // Heartbeat acknowledged
        return;
      }

    } catch (error) {
      console.error('Error parsing WebSocket message:', error);
    }
  }

  // Connection utilities
  private scheduleReconnect(endpoint: string): void {
    this.reconnectAttempts++;
    console.log(`Scheduling reconnect attempt ${this.reconnectAttempts}/${this.config.maxReconnectAttempts}`);
    
    this.reconnectTimeout = setTimeout(() => {
      this.connect(endpoint);
    }, this.config.reconnectInterval);
  }

  private startHeartbeat(): void {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({
          type: 'heartbeat',
          timestamp: new Date().toISOString(),
        }));
      }
    }, this.config.heartbeatInterval);
  }

  private stopHeartbeat(): void {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  // Status getters
  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  get connectionState(): string {
    if (!this.ws) return 'disconnected';
    
    switch (this.ws.readyState) {
      case WebSocket.CONNECTING:
        return 'connecting';
      case WebSocket.OPEN:
        return 'connected';
      case WebSocket.CLOSING:
        return 'closing';
      case WebSocket.CLOSED:
        return 'disconnected';
      default:
        return 'unknown';
    }
  }

  get reconnectAttemptsCount(): number {
    return this.reconnectAttempts;
  }
}

// Create singleton instances for different endpoints
export const liveDataWebSocket = new WebSocketService();
export const accountWebSocket = new WebSocketService();
export const systemWebSocket = new WebSocketService();

// Default export for general use
export default new WebSocketService();
