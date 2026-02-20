const API_BASE_URL = typeof window === 'undefined' 
  ? 'http://api:8000'  // Server-side (SSR)
  : (import.meta.env.VITE_API_URL || 'http://localhost:8000');  // Client-side
const API_KEY = import.meta.env.VITE_API_KEY;

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(status: number, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

function buildUrl(endpoint: string): string {
  const path = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  return `${API_BASE_URL}${path}`;
}

function withDefaultHeaders(options: RequestInit): RequestInit {
  const headers = new Headers(options.headers);

  headers.set('Content-Type', 'application/json');

  if (API_KEY) {
    headers.set('X-API-Key', API_KEY);
  }

  return { ...options, headers };
}

export async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(buildUrl(endpoint), withDefaultHeaders(options));

  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    const message =
      payload && typeof payload === 'object' && 'detail' in payload
        ? String(payload.detail)
        : `Request failed with status ${response.status}`;

    throw new ApiError(response.status, message, payload);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}
