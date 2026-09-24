/* API helper for making authenticated requests to the backend */

const API_BASE = '/api';

function getToken() {
  return localStorage.getItem('osint_token');
}

function getHeaders() {
  const headers = { 'Content-Type': 'application/json' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

async function handleResponse(response) {
  if (response.status === 401 && !response.url.includes('/auth/login')) {
    localStorage.removeItem('osint_token');
    localStorage.removeItem('osint_user');
    if (window.location.pathname !== '/login') {
      window.location.href = '/login';
    }
    throw new Error('Session expired');
  }
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${response.status}`);
  }
  return response.json();
}

export const api = {
  // Auth
  login: (data) =>
    fetch(`${API_BASE}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }).then(handleResponse),

  register: (data) =>
    fetch(`${API_BASE}/auth/register`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }).then(handleResponse),

  getMe: () =>
    fetch(`${API_BASE}/auth/me`, { headers: getHeaders() }).then(handleResponse),

  // Dashboard
  getStats: () =>
    fetch(`${API_BASE}/dashboard/stats`, { headers: getHeaders() }).then(handleResponse),

  // Targets
  getTargets: (params = '') =>
    fetch(`${API_BASE}/targets?${params}`, { headers: getHeaders() }).then(handleResponse),

  createTarget: (data) =>
    fetch(`${API_BASE}/targets`, { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }).then(handleResponse),

  deleteTarget: (id) =>
    fetch(`${API_BASE}/targets/${id}`, { method: 'DELETE', headers: getHeaders() }).then(handleResponse),

  // Scans
  getScans: (params = '') =>
    fetch(`${API_BASE}/scans?${params}`, { headers: getHeaders() }).then(handleResponse),

  getScanDetail: (id) =>
    fetch(`${API_BASE}/scans/${id}`, { headers: getHeaders() }).then(handleResponse),

  triggerScan: (data) =>
    fetch(`${API_BASE}/scans/trigger`, { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }).then(handleResponse),

  // Chat
  sendChat: (data) =>
    fetch(`${API_BASE}/chat/`, { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }).then(handleResponse),

  getChatHistory: (sessionId) =>
    fetch(`${API_BASE}/chat/history/${sessionId}`, { headers: getHeaders() }).then(handleResponse),

  getChatSessions: () =>
    fetch(`${API_BASE}/chat/sessions`, { headers: getHeaders() }).then(handleResponse),

  // Users
  getUsers: () =>
    fetch(`${API_BASE}/users`, { headers: getHeaders() }).then(handleResponse),

  updateUserRole: (userId, role) =>
    fetch(`${API_BASE}/users/${userId}/role?role=${role}`, { method: 'PATCH', headers: getHeaders() }).then(handleResponse),

  toggleUser: (userId) =>
    fetch(`${API_BASE}/users/${userId}/toggle`, { method: 'PATCH', headers: getHeaders() }).then(handleResponse),

  // Health
  getHealth: () =>
    fetch('/health').then(handleResponse),

  // Trinetra Unified Investigation Vault
  investigate: (query, forceRefresh = false) =>
    fetch(`${API_BASE}/investigate/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, force_refresh: forceRefresh }),
    }).then(handleResponse),

  getInvestigation: (id) =>
    fetch(`${API_BASE}/investigate/${id}`).then(handleResponse),

  refreshInvestigation: (id) =>
    fetch(`${API_BASE}/investigate/refresh/${id}`, { method: 'POST' }).then(handleResponse),

  // PostgreSQL Intelligence Vault Explorer
  getVaultSummary: () =>
    fetch(`${API_BASE}/investigate/vault/summary`).then(handleResponse),

  getVaultRecords: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return fetch(`${API_BASE}/investigate/vault/records?${qs}`).then(handleResponse);
  },

  // Osam Deep Scraping Bridge
  osamDeepScrape: (data) =>
    fetch(`${API_BASE}/investigate/osam-deep-scrape`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }).then(handleResponse),

  // Analytics Framework Endpoints (Components B, C, D, E & A)
  getEmotionTimeline: (id) =>
    fetch(`${API_BASE}/analytics/emotions-timeline/${id}`).then(handleResponse),

  getDemographics: (id) =>
    fetch(`${API_BASE}/analytics/demographics/${id}`).then(handleResponse),

  getNetworkTopology: (id) =>
    fetch(`${API_BASE}/analytics/network-topology/${id}`).then(handleResponse),

  getSentimentCascade: (topic) =>
    fetch(`${API_BASE}/analytics/sentiment-cascade/${encodeURIComponent(topic)}`).then(handleResponse),

  getDaemonStatus: () =>
    fetch(`${API_BASE}/analytics/daemon/status`).then(handleResponse),

  getDaemonTargets: () =>
    fetch(`${API_BASE}/analytics/daemon/targets`).then(handleResponse),
};

export function saveAuth(data) {
  localStorage.setItem('osint_token', data.access_token);
  localStorage.setItem('osint_user', JSON.stringify({ username: data.username, role: data.role }));
}

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem('osint_user'));
  } catch { return null; }
}

export function logout() {
  localStorage.removeItem('osint_token');
  localStorage.removeItem('osint_user');
}

export function isAuthenticated() {
  return !!getToken();
}
