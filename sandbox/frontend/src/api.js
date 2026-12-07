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

  // Social Sherlock Unified Investigation Vault
  investigate: (queryOrPayload, forceRefresh = false) => {
    let body;
    if (typeof queryOrPayload === 'object' && queryOrPayload !== null) {
      body = JSON.stringify(queryOrPayload);
    } else {
      body = JSON.stringify({ query: queryOrPayload, force_refresh: forceRefresh });
    }
    return fetch(`${API_BASE}/investigate/`, {
      method: 'POST',
      headers: getHeaders(),
      body,
    }).then(handleResponse);
  },

  getInvestigation: (id) =>
    fetch(`${API_BASE}/investigate/${id}`, { headers: getHeaders() }).then(handleResponse),

  refreshInvestigation: (id, payload = {}) =>
    fetch(`${API_BASE}/investigate/refresh/${id}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    }).then(handleResponse),

  // PostgreSQL Intelligence Vault Explorer
  getVaultSummary: () =>
    fetch(`${API_BASE}/investigate/vault/summary`, { headers: getHeaders() }).then(handleResponse),

  getVaultRecords: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return fetch(`${API_BASE}/investigate/vault/records?${qs}`, { headers: getHeaders() }).then(handleResponse);
  },

  getPostFullDetails: (postId) =>
    fetch(`${API_BASE}/investigate/post/${encodeURIComponent(postId)}`, { headers: getHeaders() }).then(handleResponse),

  getPostComments: (postId, params = {}) => {
    const qs = new URLSearchParams({ post_id: postId, ...params }).toString();
    return fetch(`${API_BASE}/investigate/vault/records?table=comments&${qs}`, { headers: getHeaders() }).then(handleResponse);
  },

  // Osam Deep Scraping Bridge
  osamDeepScrape: (data) =>
    fetch(`${API_BASE}/investigate/osam-deep-scrape`, {
      method: 'POST',
      headers: getHeaders(),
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

  getTemporalDynamics: (id) =>
    fetch(`${API_BASE}/analytics/temporal-dynamics/${id}`).then(handleResponse),

  getGlobalTemporalTelemetry: () =>
    fetch(`${API_BASE}/analytics/global-temporal-telemetry`).then(handleResponse),

  getDaemonStatus: () =>
    fetch(`${API_BASE}/analytics/daemon/status`).then(handleResponse),

  getDaemonTargets: () =>
    fetch(`${API_BASE}/analytics/daemon/targets`).then(handleResponse),

  // ─── Fleet Proxy (Osam ScrapeFleet) ────────────────────────────────────────
  fleetHealth: () =>
    fetch(`${API_BASE}/fleet/health`).then(handleResponse),

  fleetStartScrape: (data) =>
    fetch(`${API_BASE}/fleet/scrape`, { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }).then(handleResponse),

  fleetGetJobs: () =>
    fetch(`${API_BASE}/fleet/jobs`).then(handleResponse),

  fleetGetJob: (id) =>
    fetch(`${API_BASE}/fleet/jobs/${id}`).then(handleResponse),

  fleetGetJobLogs: (id) =>
    fetch(`${API_BASE}/fleet/jobs/${id}/logs`).then(handleResponse),

  fleetStopJob: (id) =>
    fetch(`${API_BASE}/fleet/jobs/${id}/stop`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetStopAll: () =>
    fetch(`${API_BASE}/fleet/jobs/stop-all`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetGetProxies: () =>
    fetch(`${API_BASE}/fleet/proxies`).then(handleResponse),

  fleetAddProxies: (raw) =>
    fetch(`${API_BASE}/fleet/proxies`, { method: 'POST', headers: getHeaders(), body: JSON.stringify({ raw_proxies: raw }) }).then(handleResponse),

  fleetDeleteProxy: (id) =>
    fetch(`${API_BASE}/fleet/proxies/${id}`, { method: 'DELETE', headers: getHeaders() }).then(handleResponse),

  fleetTestProxies: () =>
    fetch(`${API_BASE}/fleet/proxies/test-all`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetTestSingleProxy: (id) =>
    fetch(`${API_BASE}/fleet/proxies/test/${id}`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetGetCookies: () =>
    fetch(`${API_BASE}/fleet/cookies`).then(handleResponse),

  fleetDeleteCookie: (platform, filename) =>
    fetch(`${API_BASE}/fleet/cookies/${platform}/${filename}`, { method: 'DELETE', headers: getHeaders() }).then(handleResponse),

  fleetGetCookieLeases: () =>
    fetch(`${API_BASE}/fleet/cookies/leases`).then(handleResponse),

  fleetVaultSearch: (params) => {
    const qs = new URLSearchParams(params).toString();
    return fetch(`${API_BASE}/fleet/vault/search?${qs}`).then(handleResponse);
  },

  fleetVaultEntitiesSummary: () =>
    fetch(`${API_BASE}/fleet/vault/entities/summary`).then(handleResponse),

  fleetGetGraph: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return fetch(`${API_BASE}/fleet/graph/network${qs ? '?' + qs : ''}`).then(handleResponse);
  },

  fleetGetGraphStats: () =>
    fetch(`${API_BASE}/fleet/graph/stats`).then(handleResponse),

  fleetGetPlatforms: () =>
    fetch(`${API_BASE}/fleet/data/platforms`).then(handleResponse),

  fleetGetTargets: (platform) =>
    fetch(`${API_BASE}/fleet/data/${platform}`).then(handleResponse),

  fleetGetProfile: (platform, target) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/profile`).then(handleResponse),

  fleetGetPosts: (platform, target) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/posts`).then(handleResponse),

  fleetGetPostDetails: (platform, target, postId) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/post/${postId}`).then(handleResponse),

  fleetSyncToVault: (platform, target) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/sync-to-vault`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetGetStories: (platform, target) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/stories`).then(handleResponse),

  fleetGetHighlights: (platform, target) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/highlights`).then(handleResponse),

  fleetGetNetwork: (platform, target, type) =>
    fetch(`${API_BASE}/fleet/data/${platform}/${target}/network/${type}`).then(handleResponse),

  fleetAutoSyncStatus: () =>
    fetch(`${API_BASE}/fleet/auto-sync/status`).then(handleResponse),

  fleetAutoSyncTargets: () =>
    fetch(`${API_BASE}/fleet/auto-sync/targets`).then(handleResponse),

  fleetAutoSyncSetInterval: (targetKey, interval) =>
    fetch(`${API_BASE}/fleet/auto-sync/targets/${targetKey}/interval`, { method: 'POST', headers: getHeaders(), body: JSON.stringify({ interval }) }).then(handleResponse),

  fleetAutoSyncToggle: (targetKey) =>
    fetch(`${API_BASE}/fleet/auto-sync/targets/${targetKey}/toggle`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetAutoSyncScanNow: (targetKey) =>
    fetch(`${API_BASE}/fleet/auto-sync/targets/${targetKey}/scan-now`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetAutoSyncUpdateConfig: (data) =>
    fetch(`${API_BASE}/fleet/auto-sync/config`, { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }).then(handleResponse),

  fleetAutoSyncStart: () =>
    fetch(`${API_BASE}/fleet/auto-sync/start`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetAutoSyncStop: () =>
    fetch(`${API_BASE}/fleet/auto-sync/stop`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  fleetTelemetryStats: () =>
    fetch(`${API_BASE}/fleet/telemetry/stats`).then(handleResponse),

  fleetExportPDF: (params) => {
    const qs = new URLSearchParams(params).toString();
    return fetch(`${API_BASE}/fleet/export/pdf?${qs}`);
  },

  fleetExportGraph: (format) =>
    fetch(`${API_BASE}/fleet/export/graph/${format}`),

  // ─── Configuration Management ──────────────────────────────────────────────
  getConfig: () =>
    fetch(`${API_BASE}/config/all`, { headers: getHeaders() }).then(handleResponse),

  getConfigSection: (section) =>
    fetch(`${API_BASE}/config/${section}`, { headers: getHeaders() }).then(handleResponse),

  updateConfig: (section, values) =>
    fetch(`${API_BASE}/config/${section}`, { method: 'PATCH', headers: getHeaders(), body: JSON.stringify({ values }) }).then(handleResponse),

  resetConfig: (section) =>
    fetch(`${API_BASE}/config/reset/${section}`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  restartScheduler: () =>
    fetch(`${API_BASE}/config/restart-scheduler`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  testConnection: (service) =>
    fetch(`${API_BASE}/config/test-connection/${service}`, { method: 'POST', headers: getHeaders() }).then(handleResponse),

  getSystemInfo: () =>
    fetch(`${API_BASE}/config/system-info`, { headers: getHeaders() }).then(handleResponse),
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
