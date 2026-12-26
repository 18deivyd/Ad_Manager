import type {
  ADGroup,
  ADUser,
  AuditLog,
  LoginResponse,
  OrganizationalUnit,
} from '@/types/ad';

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000/api/v1';

const TOKEN_KEY = 'ad_manager_token';
const USER_KEY = 'ad_manager_user';

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function saveSession(data: LoginResponse): void {
  localStorage.setItem(TOKEN_KEY, data.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(data.user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser(): LoginResponse['user'] | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && endpoint !== '/auth/login') {
    clearSession();
    if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
      window.location.replace('/login');
    }
    throw new ApiError('Sesión expirada. Redirigiendo a inicio de sesión...', 401);
  }

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new ApiError(
      body.error || body.msg || `Error HTTP ${response.status}`,
      response.status,
      body.details
    );
  }

  return body as T;
}

export const adApi = {
  login: (username: string, password: string) =>
    apiFetch<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),

  getUsers: (query?: string, signal?: AbortSignal) =>
    apiFetch<{ count: number; users: ADUser[] }>(
      query ? `/users/?q=${encodeURIComponent(query)}` : '/users/',
      { signal }
    ),

  createUser: (payload: {
    username: string;
    givenName: string;
    sn: string;
    mail: string;
    ou_dn: string;
    initial_password?: string;
  }) =>
    apiFetch<{ message: string; email_sent: boolean; user: ADUser }>('/users/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  toggleUserState: (username: string, enable: boolean) =>
    apiFetch<{ message: string; user: ADUser }>(
      `/users/${encodeURIComponent(username)}/${enable ? 'enable' : 'disable'}`,
      { method: 'PUT' }
    ),

  resetPassword: (username: string, new_password: string, must_change = true) =>
    apiFetch<{ message: string }>(
      `/users/${encodeURIComponent(username)}/reset-password`,
      {
        method: 'PUT',
        body: JSON.stringify({ new_password, must_change }),
      }
    ),

  getOUs: () =>
    apiFetch<{ count: number; ous: OrganizationalUnit[] }>('/groups/ous'),

  getGroups: () =>
    apiFetch<{ count: number; groups: ADGroup[] }>('/groups/'),

  manageGroupMember: (
    group_dn: string,
    username: string,
    action: 'add' | 'remove'
  ) =>
    apiFetch<{ message: string }>('/groups/members', {
      method: 'POST',
      body: JSON.stringify({ group_dn, username, action }),
    }),

  getAuditLogs: (params?: {
    admin_user?: string;
    action?: string;
    status?: string;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.admin_user) qs.set('admin_user', params.admin_user);
    if (params?.action) qs.set('action', params.action);
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiFetch<{ count: number; logs: AuditLog[] }>(`/audit/${suffix}`);
  },
};