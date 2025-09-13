// Trading-specific types for the IBKR Trading Platform

export interface TradingAccount {
  accountId: string;
  accountType: 'paper' | 'live';
  currency: string;
  netLiquidation: number;
  totalCashValue: number;
  buyingPower: number;
  dayTradingBuyingPower?: number;
  dayTradesRemaining?: number;
  leverage: number;
}

export interface TradingPosition {
  symbol: string;
  quantity: number;
  averagePrice: number;
  marketPrice: number;
  marketValue: number;
  unrealizedPnL: number;
  realizedPnL: number;
  percentChange: number;
  contract: {
    symbol: string;
    secType: string;
    exchange: string;
    currency: string;
    description?: string;
  };
}

export interface PnLSummary {
  totalPnL: number;
  unrealizedPnL: number;
  realizedPnL: number;
  dayPnL: number;
  dayPnLPercent: number;
  totalPnLPercent: number;
}

export interface TradingMetrics {
  totalValue: number;
  cashValue: number;
  positionValue: number;
  marginUsed: number;
  marginAvailable: number;
  positionCount: number;
  diversificationScore?: number;
}

export interface MarketDataTick {
  symbol: string;
  price: number;
  size: number;
  timestamp: Date;
  tickType: 'bid' | 'ask' | 'last' | 'volume';
}

export interface LiveQuote {
  symbol: string;
  bid: number;
  ask: number;
  last: number;
  bidSize: number;
  askSize: number;
  volume: number;
  change: number;
  changePercent: number;
  high: number;
  low: number;
  timestamp: Date;
}

export interface Watchlist {
  id: string;
  name: string;
  symbols: string[];
  createdAt: Date;
  updatedAt: Date;
}

export interface TradingAlert {
  id: string;
  symbol: string;
  type: 'price_above' | 'price_below' | 'volume_spike' | 'pnl_threshold';
  condition: {
    value: number;
    operator: '>' | '<' | '>=' | '<=';
  };
  message: string;
  isActive: boolean;
  triggeredAt?: Date;
  createdAt: Date;
}

// Dashboard Layout Types
export interface DashboardWidget {
  id: string;
  type: 'account_summary' | 'positions' | 'watchlist' | 'pnl_chart' | 'market_data';
  title: string;
  size: 'small' | 'medium' | 'large';
  position: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
  config?: Record<string, any>;
}

export interface DashboardLayout {
  id: string;
  name: string;
  widgets: DashboardWidget[];
  isDefault: boolean;
  createdAt: Date;
  updatedAt: Date;
}

// Chart Types
export interface ChartDataPoint {
  timestamp: Date;
  value: number;
  label?: string;
}

export interface ChartConfig {
  type: 'line' | 'candlestick' | 'bar';
  timeframe: '1m' | '5m' | '15m' | '1h' | '4h' | '1d';
  indicators?: ChartIndicator[];
  showVolume: boolean;
  showGrid: boolean;
  theme: 'light' | 'dark';
}

export interface ChartIndicator {
  type: 'sma' | 'ema' | 'rsi' | 'macd' | 'bollinger';
  period: number;
  color: string;
  visible: boolean;
  params?: Record<string, any>;
}

// Order Types (for future phases)
export interface Order {
  orderId: string;
  symbol: string;
  action: 'BUY' | 'SELL';
  orderType: 'MKT' | 'LMT' | 'STP' | 'STP_LMT';
  quantity: number;
  price?: number;
  stopPrice?: number;
  timeInForce: 'DAY' | 'GTC' | 'IOC' | 'FOK';
  status: 'PENDING' | 'SUBMITTED' | 'FILLED' | 'CANCELLED' | 'REJECTED';
  filledQuantity: number;
  avgFillPrice?: number;
  commission?: number;
  submittedAt: Date;
  filledAt?: Date;
}

// Risk Management Types (for future phases)
export interface RiskLimits {
  maxPositionSize: number;
  maxDailyLoss: number;
  maxDrawdown: number;
  maxLeverage: number;
  allowedSymbols?: string[];
  blockedSymbols?: string[];
}

export interface RiskMetrics {
  currentDrawdown: number;
  maxDrawdown: number;
  dailyPnL: number;
  dailyLossLimit: number;
  leverageRatio: number;
  maxLeverageLimit: number;
  riskScore: number; // 0-100
  warnings: RiskWarning[];
}

export interface RiskWarning {
  type: 'position_size' | 'daily_loss' | 'drawdown' | 'leverage';
  severity: 'low' | 'medium' | 'high' | 'critical';
  message: string;
  value: number;
  limit: number;
  timestamp: Date;
}
