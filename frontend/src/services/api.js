const rawEnvApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE_URL = (rawEnvApiBase !== undefined ? String(rawEnvApiBase) : '').trim().replace(/\/+$/, '');

function buildApiUrl(endpoint) {
  const path = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  return new URL(`${API_BASE_URL}${path}`, window.location.origin);
}

/** Retrieve stored JWT token */
function getToken() {
  return localStorage.getItem('rp_token');
}

/** Build fetch headers, injecting Authorization if token is present */
function buildHeaders(extra = {}) {
  const headers = { 'Accept': 'application/json', ...extra };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

async function fetchJson(endpoint, params = {}, method = 'GET', body = null) {
  const url = buildApiUrl(endpoint);
  if (method === 'GET') {
    Object.keys(params).forEach(key => {
      if (params[key] !== undefined && params[key] !== null && params[key] !== 'All' && params[key] !== '') {
        url.searchParams.append(key, params[key]);
      }
    });
  }

  try {
    const opts = { method, headers: buildHeaders() };
    if (body) {
      opts.body = body;
      // Don't set Content-Type for FormData (browser sets it with boundary)
      if (!(body instanceof FormData)) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
    }

    const res = await fetch(url.toString(), opts);

    if (res.status === 401 && endpoint !== '/api/auth/login') {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }

    if (!res.ok) {
      const errText = await res.text();
      let detailMsg = errText || res.statusText;
      try {
        const parsed = JSON.parse(errText);
        if (parsed?.detail) detailMsg = parsed.detail;
      } catch { /* plain text fallback */ }
      const httpErr = new Error(detailMsg);
      httpErr.status = res.status;
      throw httpErr;
    }

    return await res.json();
  } catch (error) {
    console.error(`Fetch error on ${endpoint}:`, error);
    throw error;
  }
}

export const api = {
  // ── Auth ──────────────────────────────────────────────────────────────────
  login: (username, password) => {
    const form = new FormData();
    form.append('username', username);
    form.append('password', password);
    return fetchJson('/api/auth/login', {}, 'POST', form);
  },
  getMe: () => fetchJson('/api/auth/me'),
  logout: () => fetchJson('/api/auth/logout', {}, 'POST'),

  // ── Health ────────────────────────────────────────────────────────────────
  checkHealth: () => fetchJson('/api/health'),

  // ── Executive Overview (Page 1) ───────────────────────────────────────────
  getFilterOptions: () => fetchJson('/api/overview/filters'),
  getExecutiveSummary: (filters = {}) => fetchJson('/api/overview/summary', filters),
  getKPIs: (filters = {}) => fetchJson('/api/overview/kpis', filters),
  getPriorityCustomers: (filters = {}, limit = 50) => fetchJson('/api/overview/priority-customers', { ...filters, limit }),

  // ── Churn Analysis (Page 2) ───────────────────────────────────────────────
  getChurnSummary: (filters = {}) => fetchJson('/api/churn/summary', filters),

  // ── Customer Risk & Retention (Page 3) ───────────────────────────────────
  getRiskSummary: (filters = {}) => fetchJson('/api/risk/summary', filters),
  getRetentionProtocols: () => fetchJson('/api/risk/protocols'),

  // ── Customer Management (Phase 2) ─────────────────────────────────────────
  getCustomers: (params = {}) => fetchJson('/api/customers', params),
  getCustomerDetail: (organizationId) => fetchJson(`/api/customers/${organizationId}`),

  // ── Data Import (Phase 3) ─────────────────────────────────────────────────
  validateImport: (file) => {
    const form = new FormData();
    form.append('file', file);
    return fetchJson('/api/imports/validate', {}, 'POST', form);
  },
  confirmImport: (validationId, duplicatePolicy = 'skip') =>
    fetchJson('/api/imports/confirm', {}, 'POST', {
      validation_id: validationId,
      duplicate_policy: duplicatePolicy,
    }),
  getImportHistory: () => fetchJson('/api/imports'),
  getImportBatchDetail: (batchId) => fetchJson(`/api/imports/${batchId}`),
  getImportTemplateSchema: () => fetchJson('/api/imports/template/schema'),
  downloadImportTemplateCsv: async () => {
    const res = await fetch(buildApiUrl('/api/imports/template').toString(), {
      method: 'GET',
      headers: buildHeaders({ Accept: 'text/csv' }),
    });
    if (res.status === 401) {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }
    if (!res.ok) {
      const text = await res.text();
      throw new Error(text || `Template download failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'retentionpilot_ml_import_template.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  // ── Churn Prediction Center (Phase 4 & Phase 10B) ─────────────────────────
  getPredictionBatches: () => fetchJson('/api/predictions/batches'),
  validatePredictionBatch: (batchId) => fetchJson(`/api/predictions/validate/${batchId}`, {}, 'POST'),
  runPrediction: (batchId, allowRerun = false, notes = null) =>
    fetchJson('/api/predictions/run', {}, 'POST', {
      batch_id: batchId,
      allow_rerun: allowRerun,
      notes,
    }),
  validateCanonicalCohort: () => fetchJson('/api/predictions/canonical/validate', {}, 'POST'),
  runCanonicalPrediction: (allowRerun = false, notes = null) =>
    fetchJson('/api/predictions/canonical/run', {}, 'POST', {
      allow_rerun: allowRerun,
      notes,
    }),
  getPredictionHistory: () => fetchJson('/api/predictions'),
  getPredictionRunDetail: (runId) => fetchJson(`/api/predictions/${runId}`),
  getPredictionRunResults: (runId, params = {}) => fetchJson(`/api/predictions/${runId}/results`, params),
  exportPredictionRunCsv: async (runId) => {
    const res = await fetch(buildApiUrl(`/api/predictions/${runId}/export`).toString(), {
      method: 'GET',
      headers: buildHeaders(),
    });
    if (res.status === 401) {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }
    if (!res.ok) {
      const text = await res.text();
      throw new Error(text || `Export failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `predictions_${runId}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  // ── Retention Action Center (Phase 5) ─────────────────────────────────────
  getActionAssignees: () => fetchJson('/api/actions/assignees'),
  lookupActionCustomers: (params = {}) => fetchJson('/api/actions/customers/lookup', params),
  getActionMetrics: () => fetchJson('/api/actions/metrics'),
  getActionTasks: (params = {}) => fetchJson('/api/actions/tasks', params),
  createActionTask: (payload) => fetchJson('/api/actions/tasks', {}, 'POST', payload),
  getActionTaskDetail: (taskId) => fetchJson(`/api/actions/tasks/${taskId}`),
  updateActionTask: (taskId, payload) => fetchJson(`/api/actions/tasks/${taskId}`, {}, 'PATCH', payload),
  updateActionTaskStatus: (taskId, status, outcome = null) =>
    fetchJson(`/api/actions/tasks/${taskId}/status`, {}, 'PATCH', { status, outcome }),
  reassignActionTask: (taskId, assignedTo) =>
    fetchJson(`/api/actions/tasks/${taskId}/assign`, {}, 'PATCH', { assigned_to: assignedTo }),
  addTaskInteraction: (taskId, payload) =>
    fetchJson(`/api/actions/tasks/${taskId}/interactions`, {}, 'POST', payload),
  listTaskInteractions: (taskId) => fetchJson(`/api/actions/tasks/${taskId}/interactions`),

  // ── Customer Value & CLV (Phase 6) ────────────────────────────────────────
  getValueOverview: (params = {}) => fetchJson('/api/value/overview', params),
  getValueSegments: (params = {}) => fetchJson('/api/value/segments', params),
  getValueDistribution: (params = {}) => fetchJson('/api/value/distribution', params),
  getValueCustomers: (params = {}) => fetchJson('/api/value/customers', params),
  getValueCustomerDetail: (organizationId, params = {}) => fetchJson(`/api/value/customers/${organizationId}`, params),
  getValueMethodology: () => fetchJson('/api/value/methodology'),
  exportValueCustomersCsv: async (params = {}) => {
    const url = buildApiUrl('/api/value/export');
    Object.keys(params).forEach(key => {
      if (params[key] !== undefined && params[key] !== null && params[key] !== 'All' && params[key] !== '') {
        url.searchParams.append(key, params[key]);
      }
    });
    const res = await fetch(url.toString(), { method: 'GET', headers: buildHeaders() });
    if (res.status === 401) {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }
    if (!res.ok) {
      const text = await res.text();
      throw new Error(text || `Export failed (${res.status})`);
    }
    const blob = await res.blob();
    const downloadUrl = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = downloadUrl;
    a.download = `customer_value_${params.source_type || 'baseline'}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(downloadUrl);
  },

  // ── Reports & Analytics (Phase 7) ─────────────────────────────────────────
  getReport: (reportType, params = {}) => fetchJson(`/api/reports/${reportType}`, params),
  fetchReportExportBlob: async (format, payload) => {
    const endpoint = format === 'pdf' ? '/api/reports/export/pdf' : '/api/reports/export/csv';
    const res = await fetch(buildApiUrl(endpoint).toString(), {
      method: 'POST',
      headers: buildHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    });
    if (res.status === 401) {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }
    if (!res.ok) {
      const text = await res.text();
      throw new Error(text || `Report export failed (${res.status})`);
    }
    const disposition = res.headers.get('content-disposition') || '';
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `retentionpilot_${payload.report_type}_report.${format}`;
    const blob = await res.blob();
    return { blob, filename };
  },

  // ── User Management & Settings (Phase 8) ──────────────────────────────────
  getRoleMatrix: () => fetchJson('/api/users/roles/matrix'),
  getUsers: (params = {}) => fetchJson('/api/users', params),
  getUserDetail: (userId) => fetchJson(`/api/users/${userId}`),
  createUser: (payload) => fetchJson('/api/users', {}, 'POST', payload),
  updateUser: (userId, payload) => fetchJson(`/api/users/${userId}`, {}, 'PATCH', payload),
  updateUserStatus: (userId, isActive) =>
    fetchJson(`/api/users/${userId}/status`, {}, 'PATCH', { is_active: isActive }),
  resetUserPassword: (userId, payload) =>
    fetchJson(`/api/users/${userId}/reset-password`, {}, 'POST', payload),
  getSettings: () => fetchJson('/api/settings'),
  updateSettings: (payload) => fetchJson('/api/settings', {}, 'PUT', payload),
  updateOwnProfile: (payload) => fetchJson('/api/settings/profile', {}, 'PATCH', payload),
  changeOwnPassword: (payload) => fetchJson('/api/settings/profile/password', {}, 'POST', payload),
  getAuditLogs: (params = {}) => fetchJson('/api/settings/audit-logs', params),

  // ── Model Performance & Explainable AI (Page 4) ──────────────────────────
  getModelPerformance: () => fetchJson('/api/model/performance'),
  getModelKPIs: () => fetchJson('/api/model/kpis'),
  getModelConfusionMatrix: () => fetchJson('/api/model/confusion-matrix'),
  getModelFeatures: () => fetchJson('/api/model/features'),
  fetchModelShapImageUrl: async (imageNameOrPath) => {
    const filename = String(imageNameOrPath || '').split('/').pop();
    const res = await fetch(buildApiUrl(`/api/model/shap/${encodeURIComponent(filename)}`).toString(), {
      method: 'GET',
      headers: buildHeaders({ Accept: 'image/png' }),
    });
    if (res.status === 401) {
      localStorage.removeItem('rp_token');
      localStorage.removeItem('rp_user');
      window.location.href = '/';
      throw new Error('Session expired. Please log in again.');
    }
    if (!res.ok) {
      throw new Error(`Failed to load SHAP plot (${res.status})`);
    }
    const blob = await res.blob();
    return window.URL.createObjectURL(blob);
  },
};

export default api;
