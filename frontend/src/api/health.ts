import { healthUrl } from '../config';

export type HealthState = 'healthy' | 'database_unavailable' | 'server_unavailable' | 'invalid_response';

export async function fetchHealth(signal?: AbortSignal): Promise<HealthState> {
  let response: Response;
  try {
    response = await fetch(healthUrl(), { method: 'GET', signal, headers: { Accept: 'application/json' } });
  } catch {
    return 'server_unavailable';
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return 'invalid_response';
  }

  if (typeof body !== 'object' || body === null || Array.isArray(body)) return 'invalid_response';
  const { api, database } = body as Record<string, unknown>;
  if (response.status === 200 && api === 'ok' && database === 'ok') return 'healthy';
  if (response.status === 503 && api === 'ok' && database === 'unavailable') return 'database_unavailable';
  return 'invalid_response';
}
