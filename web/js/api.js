// web/js/api.js
const BASE = '/api';

async function request(path, { method = 'GET', body } = {}) {
  const response = await fetch(BASE + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return null;
  let data = null;
  try { data = await response.json(); } catch (_) { /* пустое тело */ }
  if (!response.ok) {
    const detail = data && (data.detail || data.message);
    const text = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map(d => d.msg).join('; ')
        : `HTTP ${response.status}`;
    const error = new Error(text);
    error.status = response.status;
    throw error;
  }
  return data;
}

export const Api = {
  list: () => request('/circuits?limit=200'),
  get: id => request(`/circuits/${id}`),
  create: body => request('/circuits', { method: 'POST', body }),
  update: (id, body) => request(`/circuits/${id}`, { method: 'PUT', body }),
  remove: id => request(`/circuits/${id}`, { method: 'DELETE' }),
  analysis: id => request(`/circuits/${id}/analysis`),
  invert: (id, opts) => request(`/circuits/${id}/invert`, { method: 'POST', body: opts }),
  benchmark: caseKey => request('/benchmarks', { method: 'POST', body: { case_key: caseKey } }),
};
