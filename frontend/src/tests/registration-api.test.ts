import { beforeEach, describe, expect, it, vi } from 'vitest';
import { registrationUrl } from '../config';
import { submitRegistration } from '../registration/api';
import type { RegistrationPayload } from '../registration/types';

const payload: RegistrationPayload = {
  login: 'patient_1', password: 'secret', full_name: 'Иванов Иван Иванович',
  birth_date: '2000-01-15', phone: null, email: 'patient@example.test',
};

describe('registration URL', () => {
  it('uses the same safe API origin rules as health', () => {
    expect(registrationUrl('')).toBe('/api/access/register');
    expect(registrationUrl('https://api.example.test')).toBe('https://api.example.test/api/access/register');
    expect(registrationUrl('https://user:pass@api.example.test/private')).toBe('/api/access/register');
  });
});

describe('submitRegistration', () => {
  beforeEach(() => vi.stubGlobal('fetch', vi.fn()));

  it('posts only the agreed payload and accepts valid 201', async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ patient_number: '000001', next_step: 'consents' }), { status: 201 }));
    expect(await submitRegistration(payload)).toEqual({ kind: 'created', patientNumber: '000001' });
    expect(fetch).toHaveBeenCalledWith('/api/access/register', expect.objectContaining({
      method: 'POST', headers: expect.objectContaining({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    }));
  });

  it.each([
    [400, 'invalid_registration', 'invalid_registration'],
    [409, 'login_taken', 'login_taken'],
  ] as const)('maps expected HTTP %i error', async (status, code, reason) => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ error: { code, message: 'private server text' } }), { status }));
    expect(await submitRegistration(payload)).toEqual({ kind: 'error', reason });
  });

  it.each([
    [201, { patient_number: '', next_step: 'consents' }],
    [201, { patient_number: '1', next_step: 'unknown' }],
    [200, { patient_number: '1', next_step: 'consents' }],
    [404, { error: { code: 'not_found' } }],
    [500, { error: { code: 'internal_error', message: 'secret' } }],
  ] as const)('does not turn HTTP %i into a false success', async (status, body) => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status }));
    expect(await submitRegistration(payload)).toEqual({ kind: 'error', reason: 'unavailable' });
  });

  it('treats malformed JSON and network failures as unavailable', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response('{secret', { status: 201 })).mockRejectedValueOnce(new Error('secret'));
    expect(await submitRegistration(payload)).toEqual({ kind: 'error', reason: 'unavailable' });
    expect(await submitRegistration(payload)).toEqual({ kind: 'error', reason: 'unavailable' });
  });
});
