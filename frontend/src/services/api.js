const API_BASE_URL = 'http://127.0.0.1:8000';

/**
 * Utility to make HTTP GET requests with query parameters.
 */
async function fetchJson(endpoint, params = {}) {
  const url = new URL(`${API_BASE_URL}${endpoint}`);
  Object.keys(params).forEach(key => {
    if (params[key] !== undefined && params[key] !== null && params[key] !== 'All' && params[key] !== '') {
      url.searchParams.append(key, params[key]);
    }
  });

  try {
    const res = await fetch(url.toString(), {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`API Error ${res.status}: ${errText || res.statusText}`);
    }

    return await res.json();
  } catch (error) {
    console.error(`Fetch error on ${endpoint}:`, error);
    throw error;
  }
}

export const api = {
  // Health
  checkHealth: () => fetchJson('/api/health'),

  // Executive Overview (Page 1)
  getFilterOptions: () => fetchJson('/api/overview/filters'),
  getExecutiveSummary: (filters = {}) => fetchJson('/api/overview/summary', filters),
  getKPIs: (filters = {}) => fetchJson('/api/overview/kpis', filters),
  getPriorityCustomers: (filters = {}, limit = 50) => fetchJson('/api/overview/priority-customers', { ...filters, limit }),

  // Churn Analysis (Page 2)
  getChurnSummary: (filters = {}) => fetchJson('/api/churn/summary', filters),

  // Customer Risk & Retention (Page 3)
  getRiskSummary: (filters = {}) => fetchJson('/api/risk/summary', filters),
  getRetentionProtocols: () => fetchJson('/api/risk/protocols'),

  // Model Performance & Explainable AI (Page 4)
  getModelPerformance: () => fetchJson('/api/model/performance'),
  getModelKPIs: () => fetchJson('/api/model/kpis'),
  getModelConfusionMatrix: () => fetchJson('/api/model/confusion-matrix'),
  getModelFeatures: () => fetchJson('/api/model/features'),
};

export default api;
