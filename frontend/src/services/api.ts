const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('sp_token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  health: () => request<any>('/health'),
  getOverview: (refresh = false) => request<any>(`/market/overview?refresh=${refresh}`),
  getIndices: (refresh = false) => request<any>(`/market/indices?refresh=${refresh}`),
  getMovers: () => request<any>('/market/movers'),
  triggerScan: (autoInvestigate = true) =>
    request<any>(`/market/scan?auto_investigate=${autoInvestigate}`, { method: 'POST' }),

  searchStocks: (q = '', exchange = '') =>
    request<any>(`/stocks/search?q=${encodeURIComponent(q)}&exchange=${encodeURIComponent(exchange)}`),
  getStock: (symbol: string, refresh = true) =>
    request<any>(`/stocks/${encodeURIComponent(symbol)}?refresh=${refresh}`),
  getStockHistory: (symbol: string, period = '3M', benchmark = '^NSEI') =>
    request<any>(`/stocks/${encodeURIComponent(symbol)}/history?period=${encodeURIComponent(period)}&benchmark=${encodeURIComponent(benchmark)}`),
  getStockFundamentals: (symbol: string) =>
    request<any>(`/stocks/${encodeURIComponent(symbol)}/fundamentals`),
  getStockNews: (symbol: string) =>
    request<any>(`/stocks/${encodeURIComponent(symbol)}/news`),
  getStockTechnical: (symbol: string, period = '6M') =>
    request<any>(`/stocks/${encodeURIComponent(symbol)}/technical?period=${encodeURIComponent(period)}`),

  createInvestigation: (symbol: string, period = '1D', sync = false) =>
    request<any>(`/investigations/create?sync=${sync}`, {
      method: 'POST',
      body: JSON.stringify({ symbol, period }),
    }),
  listInvestigations: (symbol = '', direction = '') =>
    request<any>(`/investigations?symbol=${encodeURIComponent(symbol)}&direction=${encodeURIComponent(direction)}`),
  getInvestigation: (id: number | string) => request<any>(`/investigations/${id}`),
  refreshInvestigation: (id: number | string, sync = false) =>
    request<any>(`/investigations/${id}/refresh?sync=${sync}`, { method: 'POST' }),
  compareInvestigations: (investigation_ids: number[]) =>
    request<any>('/investigations/compare', {
      method: 'POST',
      body: JSON.stringify({ investigation_ids }),
    }),
  getPdfUrl: (id: number | string) => `${API_BASE}/investigations/${id}/pdf`,

  getAgentStatus: (investigationId?: number) =>
    request<any>(investigationId ? `/agents/status?investigation_id=${investigationId}` : '/agents/status'),

  listSectors: () => request<any>('/sectors'),
  getSectorPerformance: (sector: string) =>
    request<any>(`/sectors/${encodeURIComponent(sector)}/performance`),

  getNews: (params: { symbol?: string; sector?: string; sentiment?: string; refresh?: boolean } = {}) => {
    const sp = new URLSearchParams();
    if (params.symbol) sp.set('symbol', params.symbol);
    if (params.sector) sp.set('sector', params.sector);
    if (params.sentiment) sp.set('sentiment', params.sentiment);
    if (params.refresh) sp.set('refresh', 'true');
    return request<any>(`/news?${sp.toString()}`);
  },
  getMacro: () => request<any>('/macro'),

  getWatchlist: () => request<any>('/watchlist'),
  addToWatchlist: (symbol: string, notes?: string) =>
    request<any>('/watchlist', { method: 'POST', body: JSON.stringify({ symbol, notes }) }),
  removeFromWatchlist: (symbol: string) =>
    request<any>(`/watchlist/${encodeURIComponent(symbol)}`, { method: 'DELETE' }),

  getAlerts: () => request<any>('/alerts'),
  createAlert: (symbol: string, alert_type: string, threshold_value: number) =>
    request<any>('/alerts', { method: 'POST', body: JSON.stringify({ symbol, alert_type, threshold_value }) }),
  deleteAlert: (id: number) => request<any>(`/alerts/${id}`, { method: 'DELETE' }),
  getNotifications: () => request<any>('/notifications'),
  markNotificationRead: (id: number) => request<any>(`/notifications/${id}/read`, { method: 'POST' }),

  askChat: (question: string) =>
    request<any>('/chat', { method: 'POST', body: JSON.stringify({ question }) }),

  login: (email: string, password: string) =>
    request<any>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email: string, full_name: string, password: string) =>
    request<any>('/auth/register', { method: 'POST', body: JSON.stringify({ email, full_name, password }) }),
  updatePreferences: (prefs: Record<string, any>) =>
    request<any>('/auth/preferences', { method: 'PATCH', body: JSON.stringify(prefs) }),
};
