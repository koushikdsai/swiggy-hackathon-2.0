import { demoRequest } from './demoApi';

const BASE = import.meta.env.VITE_API_BASE_URL || '/api';
const IS_STATIC_DEMO = import.meta.env.VITE_DEMO_STATIC === 'true';

export function getStoredToken() {
  return localStorage.getItem('cmp_token') || '';
}

export function setStoredToken(token) {
  if (token) localStorage.setItem('cmp_token', token);
  else localStorage.removeItem('cmp_token');
}

export async function apiRequest(path, options = {}) {
  if (IS_STATIC_DEMO) {
    return demoRequest(path, options);
  }

  const token = getStoredToken();
  const headers = {
    ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {})
  };

  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || `Request failed (${res.status})`);
  }
  return data;
}
