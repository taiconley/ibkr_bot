// API Service for IBKR Trading Platform Frontend

import axios, { AxiosInstance, AxiosResponse } from 'axios';
import {
  ApiResponse,
  HealthStatus,
  SystemHealth,
  AccountSummary,
  Position,
  PortfolioValue,
  HistoricalDataRequest,
  HistoricalDataResponse,
  Quote,
  LiveDataSubscription,
  ConnectionStatus,
} from '../types/api';

// API Configuration
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';
const API_TIMEOUT = 30000; // 30 seconds

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: API_TIMEOUT,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Request interceptor
    this.client.interceptors.request.use(
      (config) => {
        // Add auth token if available
        const token = localStorage.getItem('auth_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // Response interceptor
    this.client.interceptors.response.use(
      (response: AxiosResponse) => {
        return response;
      },
      (error) => {
        // Handle common errors
        if (error.response?.status === 401) {
          // Unauthorized - clear token and redirect to login
          localStorage.removeItem('auth_token');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  // System Health Endpoints
  async getHealth(): Promise<HealthStatus> {
    const response = await this.client.get<HealthStatus>('/health');
    return response.data;
  }

  async getSystemHealth(): Promise<SystemHealth> {
    const response = await this.client.get<SystemHealth>('/api/v1/system/health');
    return response.data;
  }

  async getSystemStatus(): Promise<any> {
    const response = await this.client.get('/api/v1/system/status');
    return response.data;
  }

  async getSystemMetrics(): Promise<any> {
    const response = await this.client.get('/api/v1/system/metrics');
    return response.data;
  }

  // Account Endpoints
  async getAccountSummary(accountId?: string): Promise<AccountSummary> {
    const params = accountId ? { account_id: accountId } : {};
    const response = await this.client.get<AccountSummary>('/api/v1/account/summary', { params });
    return response.data;
  }

  async getPositions(accountId?: string): Promise<Position[]> {
    const params = accountId ? { account_id: accountId } : {};
    const response = await this.client.get<Position[]>('/api/v1/account/positions', { params });
    return response.data;
  }

  async getPortfolioValue(accountId?: string, includeDetails = false): Promise<PortfolioValue> {
    const params: any = {};
    if (accountId) params.account_id = accountId;
    if (includeDetails) params.include_details = includeDetails;
    
    const response = await this.client.get<PortfolioValue>('/api/v1/account/portfolio-value', { params });
    return response.data;
  }

  async getCashBalances(accountId?: string): Promise<any> {
    const params = accountId ? { account_id: accountId } : {};
    const response = await this.client.get('/api/v1/account/cash-balances', { params });
    return response.data;
  }

  async refreshAccountData(accountId?: string): Promise<any> {
    const data = accountId ? { account_id: accountId } : {};
    const response = await this.client.post('/api/v1/account/refresh', data);
    return response.data;
  }

  // Historical Data Endpoints
  async getHistoricalData(request: HistoricalDataRequest): Promise<HistoricalDataResponse> {
    const response = await this.client.post<HistoricalDataResponse>('/api/v1/data/historical', request);
    return response.data;
  }

  async getBulkHistoricalData(requests: HistoricalDataRequest[]): Promise<HistoricalDataResponse[]> {
    const response = await this.client.post<HistoricalDataResponse[]>('/api/v1/data/historical/bulk', {
      requests,
    });
    return response.data;
  }

  async getAvailableDataRange(symbol: string, barSize: string): Promise<any> {
    const response = await this.client.post('/api/v1/data/range', {
      symbol,
      bar_size: barSize,
    });
    return response.data;
  }

  // Live Data Endpoints
  async getLiveSubscriptions(): Promise<LiveDataSubscription[]> {
    const response = await this.client.get<LiveDataSubscription[]>('/api/v1/data/live/subscriptions');
    return response.data;
  }

  async subscribeToLiveData(symbol: string, dataTypes: string[] = ['TRADES']): Promise<LiveDataSubscription> {
    const response = await this.client.post<LiveDataSubscription>('/api/v1/data/subscribe', {
      symbol,
      data_types: dataTypes,
    });
    return response.data;
  }

  async unsubscribeFromLiveData(subscriptionId: string): Promise<void> {
    await this.client.delete(`/api/v1/data/subscribe/${subscriptionId}`);
  }

  async getCurrentQuote(symbol: string): Promise<Quote> {
    const response = await this.client.get<Quote>(`/api/v1/data/live/quote/${symbol}`);
    return response.data;
  }

  // Symbol Management Endpoints
  async getSymbols(page = 1, limit = 50): Promise<any> {
    const response = await this.client.get('/api/v1/data/symbols', {
      params: { page, limit },
    });
    return response.data;
  }

  async addSymbol(symbol: string, metadata: any = {}): Promise<any> {
    const response = await this.client.post('/api/v1/data/symbols', {
      symbol,
      ...metadata,
    });
    return response.data;
  }

  async updateSymbol(symbolId: number, metadata: any): Promise<any> {
    const response = await this.client.put(`/api/v1/data/symbols/${symbolId}`, metadata);
    return response.data;
  }

  async deleteSymbol(symbolId: number): Promise<void> {
    await this.client.delete(`/api/v1/data/symbols/${symbolId}`);
  }

  // Connection Status
  async getConnectionStatus(): Promise<ConnectionStatus> {
    try {
      const health = await this.getSystemHealth();
      return {
        status: health.status === 'healthy' ? 'connected' : 'error',
        ibkr_connected: health.components.ibkr.status === 'healthy',
        last_heartbeat: health.timestamp,
        connection_time: health.timestamp,
      };
    } catch (error) {
      return {
        status: 'error',
        ibkr_connected: false,
        error_message: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  // Utility Methods
  async ping(): Promise<boolean> {
    try {
      await this.getHealth();
      return true;
    } catch {
      return false;
    }
  }

  // Authentication (for future implementation)
  async login(username: string, password: string): Promise<any> {
    const response = await this.client.post('/api/v1/auth/login', {
      username,
      password,
    });
    
    if (response.data.access_token) {
      localStorage.setItem('auth_token', response.data.access_token);
    }
    
    return response.data;
  }

  async logout(): Promise<void> {
    try {
      await this.client.post('/api/v1/auth/logout');
    } finally {
      localStorage.removeItem('auth_token');
    }
  }

  async getCurrentUser(): Promise<any> {
    const response = await this.client.get('/api/v1/auth/me');
    return response.data;
  }
}

// Create singleton instance
export const apiService = new ApiService();
export default apiService;
