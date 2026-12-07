import { API_URL } from '../config';

// Same backend address as the rest of the app (config.ts: port 8001), so the port is set in
// ONE place. Our routes all start with /api, e.g. '/auth/login' -> http://localhost:8001/api/auth/login.
const API_BASE = `${API_URL}/api`;

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}
