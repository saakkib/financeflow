function resolveApiBase(): string {
  const apiHost = (import.meta.env.VITE_API_HOST || '').trim();
  if (apiHost) {
    if (apiHost.startsWith('http://') || apiHost.startsWith('https://')) {
      return apiHost.replace(/\/+$/, '');
    }
    const cleanHost = apiHost.replace(/\/+$/, '');
    const fullHost = cleanHost.includes('.') ? cleanHost : `${cleanHost}.onrender.com`;
    return `https://${fullHost}`;
  }
  const apiBase = (import.meta.env.VITE_API_BASE_URL || '').trim();
  if (apiBase) {
    return apiBase.replace(/\/+$/, '');
  }
  return '';
}

export const API_BASE = resolveApiBase();

async function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function request<T>(path: string, init?: RequestInit, retries = 3): Promise<T> {
  let lastError: Error | null = null;
  for (let attempt = 0; attempt <= retries; attempt++) {
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(`${API_BASE}${path}`, {
        headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
        signal: controller.signal,
        ...init,
      });
      window.clearTimeout(timeoutId);

      if (response.status >= 502 && response.status <= 504 && attempt < retries) {
        await sleep(2000 * (attempt + 1));
        continue;
      }

      if (!response.ok) {
        const text = await response.text();
        throw new Error(`API ${response.status}: ${text || response.statusText}`);
      }
      return (await response.json()) as T;
    } catch (err: any) {
      window.clearTimeout(timeoutId);
      lastError = err instanceof Error ? err : new Error(String(err));
      if (attempt < retries && (!init?.method || init.method === 'GET')) {
        await sleep(2000 * (attempt + 1));
        continue;
      }
      throw lastError;
    }
  }
  throw lastError || new Error('Unable to reach FinanceFlow API');
}

export const api = {
  getOverview: (days = 90) => request<any>(`/api/v1/overview?days=${days}`),
  getInsights: () => request<{ insights: any[] }>('/api/v1/insights'),

  getTransactions: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<any>(`/api/v1/transactions?${qs.toString()}`);
  },
  getTransactionDetail: (txId: string) => request<any>(`/api/v1/transactions/${txId}`),

  getTransactionAnalytics: () => request<any>('/api/v1/analytics/transactions'),
  getCustomerAnalytics: (search = '') =>
    request<any>(`/api/v1/analytics/customers${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getCustomerHistory: (customerId: string) =>
    request<any>(`/api/v1/analytics/customers/${customerId}`),
  getMerchantAnalytics: (category = '') =>
    request<any>(`/api/v1/analytics/merchants${category ? `?category=${encodeURIComponent(category)}` : ''}`),
  getSqlQueries: () => request<{ queries: any[] }>('/api/v1/analytics/sql-queries'),
  runSqlQuery: (queryId: string) => request<any>(`/api/v1/analytics/sql-queries/${queryId}`),

  getRiskSummary: () => request<any>('/api/v1/risk/summary'),
  getRiskAlerts: (params: Record<string, string | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    return request<any>(`/api/v1/risk/alerts?${qs.toString()}`);
  },

  getInvestigations: (status = '') =>
    request<any>(`/api/v1/investigations${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  getInvestigationDetail: (invId: string) => request<any>(`/api/v1/investigations/${invId}`),
  updateInvestigation: (invId: string, body: Record<string, unknown>) =>
    request<any>(`/api/v1/investigations/${invId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  getSimulationStatus: () => request<any>('/api/v1/simulation/status'),
  startSimulation: () => request<any>('/api/v1/simulation/start', { method: 'POST' }),
  pauseSimulation: () => request<any>('/api/v1/simulation/pause', { method: 'POST' }),
  stopSimulation: () => request<any>('/api/v1/simulation/stop', { method: 'POST' }),
  configureSimulation: (body: { interval_ms?: number; batch_size?: number }) =>
    request<any>('/api/v1/simulation/config', {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  getHealth: () => request<any>('/api/v1/health'),
};
