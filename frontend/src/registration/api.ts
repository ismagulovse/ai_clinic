import { registrationUrl } from '../config';
import type { RegistrationPayload, RegistrationResult } from './types';

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export async function submitRegistration(payload: RegistrationPayload, signal?: AbortSignal): Promise<RegistrationResult> {
  try {
    const response = await fetch(registrationUrl(), {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    });
    const body: unknown = await response.json();
    if (!record(body)) return { kind: 'error', reason: 'unavailable' };
    if (response.status === 201 && typeof body.patient_number === 'string' && body.patient_number.trim() && body.next_step === 'consents') {
      return { kind: 'created', patientNumber: body.patient_number };
    }
    if (record(body.error)) {
      if (response.status === 400 && body.error.code === 'invalid_registration') return { kind: 'error', reason: 'invalid_registration' };
      if (response.status === 409 && body.error.code === 'login_taken') return { kind: 'error', reason: 'login_taken' };
    }
  } catch {
    // Network errors, aborted requests, and invalid JSON must not display raw data.
  }
  return { kind: 'error', reason: 'unavailable' };
}
