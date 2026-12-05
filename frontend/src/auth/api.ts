export type Role = 'patient' | 'doctor' | 'admin';
export type Session = { role: Role; must_change_initial_password: boolean };
export type Identity = { user_id: number; role: Role };
export type AuthResult<T> = { kind: 'ok'; value: T } | { kind: 'unauthorized' } | { kind: 'password_change_required' } | { kind: 'error' };

const base = '/api/access';

function role(value: unknown): value is Role {
  return value === 'patient' || value === 'doctor' || value === 'admin';
}

async function request(path: string, init: RequestInit = {}): Promise<Response | null> {
  try {
    return await fetch(`${base}${path}`, { credentials: 'same-origin', cache: 'no-store', ...init });
  } catch {
    return null;
  }
}

export async function login(loginName: string, password: string, signal?: AbortSignal): Promise<AuthResult<'account' | 'change_password'>> {
  const response = await request('/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ login: loginName, password }), signal,
  });
  if (response?.status === 401) return { kind: 'unauthorized' };
  if (!response?.ok) return { kind: 'error' };
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'role' in body && role(body.role) && 'next_step' in body && (body.next_step === 'account' || body.next_step === 'change_password')) {
      return { kind: 'ok', value: body.next_step };
    }
  } catch { /* Malformed success is an error. */ }
  return { kind: 'error' };
}

export async function session(signal?: AbortSignal): Promise<AuthResult<Session>> {
  const response = await request('/session', { signal });
  if (response?.status === 401) return { kind: 'unauthorized' };
  if (!response?.ok) return { kind: 'error' };
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'role' in body && role(body.role) && 'must_change_initial_password' in body && typeof body.must_change_initial_password === 'boolean') {
      return { kind: 'ok', value: { role: body.role, must_change_initial_password: body.must_change_initial_password } };
    }
  } catch { /* Malformed success is an error. */ }
  return { kind: 'error' };
}

export async function identity(signal?: AbortSignal): Promise<AuthResult<Identity>> {
  const response = await request('/me', { signal });
  if (response?.status === 401) return { kind: 'unauthorized' };
  if (response?.status === 403) return { kind: 'password_change_required' };
  if (!response?.ok) return { kind: 'error' };
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'role' in body && role(body.role) && 'user_id' in body && Number.isSafeInteger(body.user_id) && (body.user_id as number) > 0) {
      return { kind: 'ok', value: { role: body.role, user_id: body.user_id as number } };
    }
  } catch { /* Malformed success is an error. */ }
  return { kind: 'error' };
}

export async function changeInitialPassword(currentPassword: string, newPassword: string, signal?: AbortSignal): Promise<'ok' | 'invalid' | 'unauthorized' | 'error'> {
  const response = await request('/change-initial-password', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }), signal,
  });
  if (response?.status === 204) return 'ok';
  if (response?.status === 400) return 'invalid';
  if (response?.status === 401) return 'unauthorized';
  return 'error';
}

export async function logout(signal?: AbortSignal): Promise<boolean> {
  const response = await request('/logout', { method: 'POST', signal });
  return response?.status === 204;
}
