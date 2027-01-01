/* Client of the Concordance API (routes in docs/api.md). The JWT token is kept in
 * localStorage and sent in the Authorization header. */

const TOKEN_KEY = 'concordance.token';

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

/* FastAPI returns `detail` as a string (HTTPException) or as a list (validation errors,
 * 422). */
function formatDetail(detail) {
  if (!detail) return null;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
  return JSON.stringify(detail);
}

async function request(path, { method = 'GET', body, headers = {}, raw = false } = {}) {
  const token = tokenStore.get();
  const h = { ...headers };
  if (token) h.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(path, { method, body, headers: h });
  } catch {
    throw new ApiError(
      "The server cannot be reached. Check that the application is running (docker compose up).",
      0,
    );
  }

  if (res.status === 401 && token) {
    tokenStore.clear();
    onUnauthorized();
    throw new ApiError('Your session has expired, please log in again.', 401);
  }
  if (!res.ok) {
    let msg = res.statusText || `Error ${res.status}`;
    try {
      msg = formatDetail((await res.json()).detail) || msg;
    } catch {
      /* the body is not JSON */
    }
    if (res.status >= 500 && res.status !== 503 && msg === res.statusText) {
      msg = `Internal server error (${res.status}). See the logs: docker compose logs app`;
    }
    throw new ApiError(msg, res.status);
  }
  if (raw) return res;
  if (res.status === 204) return null;
  return res.json();
}

/* ------------------------------------------------------------ auth */

export async function login(email, password) {
  tokenStore.clear();
  const body = new URLSearchParams({ username: email, password });
  const data = await request('/api/auth/token', { method: 'POST', body });
  tokenStore.set(data.access_token);
  return data.user;
}

/* Create an account. The response has the same form as /token, so the session opens
 * directly. */
export async function register(name, email, password) {
  tokenStore.clear();
  const data = await request('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password }),
  });
  tokenStore.set(data.access_token);
  return data.user;
}

export const me = () => request('/api/auth/me');

/* -------------------------------------------------------- analyses */

export const getStats = () => request('/api/stats');
export const listAnalyses = () => request('/api/analyses');
export const getAnalysis = (id) => request(`/api/analyses/${id}`);
export const getJob = (jobId) => request(`/api/analyses/jobs/${jobId}`);

export function uploadAnalysis(file) {
  const form = new FormData();
  form.append('file', file, file.name);
  return request('/api/analyses', { method: 'POST', body: form });
}

/* The body is the COMPLETE state of the revisions, not a change. */
export function saveRevisions(id, revisions) {
  return request(`/api/analyses/${id}/revisions`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(revisions),
  });
}

export async function downloadReport(id, fileName) {
  const res = await request(`/api/analyses/${id}/report`, { raw: true });
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `report_${(fileName || 'analysis').replace(/\.pdf$/i, '')}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
