import { afterEach, expect, it, vi } from 'vitest';
import { changeInitialPassword, identity, login, logout, session } from '../auth/api';

afterEach(() => vi.unstubAllGlobals());

function reply(status: number, body?: unknown) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
  });
}

it('sends credentials only in a same-origin POST and interprets a required password change', async () => {
  const fetchMock = vi.fn().mockResolvedValue(reply(200, { role: 'doctor', next_step: 'change_password' }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await login('doctor', 'initial-secret')).toEqual({ kind: 'ok', value: 'change_password' });
  const [url, options] = fetchMock.mock.calls[0];
  expect(url).toBe('/api/access/login');
  expect(options).toMatchObject({ method: 'POST', credentials: 'same-origin', cache: 'no-store' });
  expect(JSON.parse(options.body)).toEqual({ login: 'doctor', password: 'initial-secret' });
  expect(options.headers).toEqual({ 'Content-Type': 'application/json' });
});

it('does not treat malformed login success or invalid identity as a signed-in user', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(reply(200, { role: 'hacker', next_step: 'account' }))
    .mockResolvedValueOnce(reply(200, { user_id: 1, role: 'hacker' }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await login('x', 'x')).toEqual({ kind: 'error' });
  expect(await identity()).toEqual({ kind: 'error' });
});

it('distinguishes expired and limited sessions without storing a token', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(reply(401, { error: { code: 'session_required' } }))
    .mockResolvedValueOnce(reply(200, { role: 'admin', must_change_initial_password: true }))
    .mockResolvedValueOnce(reply(403, { error: { code: 'password_change_required' } }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await session()).toEqual({ kind: 'unauthorized' });
  expect(await session()).toEqual({ kind: 'ok', value: { role: 'admin', must_change_initial_password: true } });
  expect(await identity()).toEqual({ kind: 'password_change_required' });
  expect(fetchMock.mock.calls.every(([url]) => !String(url).includes('token'))).toBe(true);
});

it('requires 204 for password change and logout', async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(reply(400)).mockResolvedValueOnce(reply(204)).mockResolvedValueOnce(reply(204));
  vi.stubGlobal('fetch', fetchMock);
  expect(await changeInitialPassword('old', 'new')).toBe('invalid');
  expect(await changeInitialPassword('old', 'new')).toBe('ok');
  expect(await logout()).toBe(true);
  expect(fetchMock.mock.calls[2][1].method).toBe('POST');
});
