// API Response Types for IBKR Trading Platform

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message?: string;
  error?: string;
}

// System Health Types
export interface HealthStatus {
  status: string;
  timestamp: string;
  uptime: number;
  version: string;
}

export interface SystemHealth {
  status: string;
  timestamp: string;
  uptime: number;
  components: {
    database: ComponentHealth;
    redis: ComponentHealth;
    ibkr: ComponentHealth;
    event_dispatcher: ComponentHealth;
  };
  metrics: {
    cpu_usage: number;
    memory_usage: number;
    disk_usage: number;
  };
}

export interface ComponentHealth {
  status: string;
  response_time?: number;
  details?: string;
}

// Account Types
export interface AccountSummary {
  account_id: string;
  account_type: string;
  base_currency: string;
  net_liquidation: number;
  total_cash_value: number;
  settled_cash: number;
  accrued_cash: number;
  buying_power: number;
  equity_with_loan_value: number;
  previous_day_equity_with_loan_value: number;
  gross_position_value: number;
  reg_t_equity: number;
  reg_t_margin: number;
  sma: number;
  init_margin_req: number;
  maint_margin_req: number;
  available_funds: number;
  excess_liquidity: number;
  cushion: number;
  full_init_margin_req: number;
  full_maint_margin_req: number;
  full_available_funds: number;
  full_excess_liquidity: number;
  look_ahead_next_change: number;
  look_ahead_init_margin_req: number;
  look_ahead_maint_margin_req: number;
  look_ahead_available_funds: number;
  look_ahead_excess_liquidity: number;
  highest_severity: string;
  day_trades_remaining: number;
  leverage: number;
  last_updated: string;
}

export interface Position {
  symbol: string;
  position: number;
  market_price: number;
  market_value: number;
  average_cost: number;
  unrealized_pnl: number;
  realized_pnl: number;
  account_name: string;
  contract: {
    symbol: string;
    sec_type: string;
    exchange: string;
    currency: string;
  };
}

export interface PortfolioValue {
  total_value: number;
  cash_value: number;
  position_value: number;
  unrealized_pnl: number;
  realized_pnl: number;
  currency: string;
  position_count: number;
  last_updated: string;
  details?: any;
  positions?: Position[];
}

// Historical Data Types
export interface HistoricalBar {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  wap: number;
  count: number;
}

export interface HistoricalDataRequest {
  symbol: string;
  start_date: string;
  end_date: string;
  bar_size: string;
  data_type: string;
}

export interface HistoricalDataResponse {
  symbol: string;
  bar_size: string;
  data_type: string;
  bars: HistoricalBar[];
  total_bars: number;
  from_cache: boolean;
  cache_info?: {
    cached_bars: number;
    new_bars: number;
    gaps_filled: number;
  };
}

// Live Data Types
export interface Quote {
  symbol: string;
  bid: number;
  ask: number;
  last: number;
  volume: number;
  timestamp: string;
}

export interface LiveDataSubscription {
  subscription_id: string;
  symbol: string;
  data_types: string[];
  status: string;
  created_at: string;
}

// WebSocket Message Types
export interface WebSocketMessage {
  type: string;
  timestamp: string;
  data: any;
}

export interface MarketDataMessage extends WebSocketMessage {
  type: 'market_data';
  data: {
    symbol: string;
    price: number;
    volume: number;
    timestamp: string;
  };
}

export interface AccountUpdateMessage extends WebSocketMessage {
  type: 'account_update';
  data: {
    account_id: string;
    field: string;
    value: number;
    currency?: string;
  };
}

export interface SystemEventMessage extends WebSocketMessage {
  type: 'system_event';
  data: {
    event_type: string;
    message: string;
    severity: 'info' | 'warning' | 'error';
  };
}

// Connection Status
export interface ConnectionStatus {
  status: 'connected' | 'disconnected' | 'connecting' | 'error';
  ibkr_connected: boolean;
  last_heartbeat?: string;
  connection_time?: string;
  error_message?: string;
}

// Error Types
export interface ApiError {
  message: string;
  code?: string | number;
  details?: any;
}
