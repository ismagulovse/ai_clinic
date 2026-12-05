import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchHealth } from '../api/health';
import { apiUrl, healthUrl } from '../config';

describe('health URL', () => {
  it('uses same-origin by default and accepts only a bare API origin', () => {
    expect(healthUrl('')).toBe('/api/health');
    expect(healthUrl('http://127.0.0.1:8000')).toBe('http://127.0.0.1:8000/api/health');
    expect(healthUrl('https://user:pass@example.com/private')).toBe('/api/health');
    expect(apiUrl('/api/health', 'https://example.com')).toBe('https://example.com/api/health');
  });
});

describe('fetchHealth', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn());
  });

  it.each([
    [200, { api: 'ok', database: 'ok' }, 'healthy'],
    [503, { api: 'ok', database: 'unavailable' }, 'database_unavailable'],
    [200, { api: 'ok', database: 'unavailable' }, 'invalid_response'],
    [503, { api: 'ok', database: 'ok' }, 'invalid_response'],
    [500, { api: 'ok', database: 'ok' }, 'invalid_response'],
    [200, { api: 'ok' }, 'invalid_response'],
  ] as const)('maps HTTP %i response to %s', async (status, body, expected) => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status }));
    expect(await fetchHealth()).toBe(expected);
    expect(fetch).toHaveBeenCalledWith('/api/health', expect.objectContaining({ method: 'GET' }));
  });

  it('handles malformed JSON without exposing it', async () => {
    vi.mocked(fetch).mockResolvedValue(new Response('{private data', { status: 200 }));
    expect(await fetchHealth()).toBe('invalid_response');
  });

  it('handles network failure', async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError('private address'));
    expect(await fetchHealth()).toBe('server_unavailable');
  });
});
