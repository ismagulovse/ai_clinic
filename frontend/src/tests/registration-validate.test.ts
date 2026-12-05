import { describe, expect, it } from 'vitest';
import { toPayload, validateRegistration } from '../registration/validate';
import type { RegistrationValues } from '../registration/types';

const today = '2026-12-05';
const valid: RegistrationValues = {
  login: 'patient_1', password: 'secret', confirm_password: 'secret',
  full_name: 'Иванов Иван Иванович', birth_date: '2000-01-15',
  phone: '', email: 'patient@example.test',
};

describe('registration validation', () => {
  it('reports each empty required field and missing contacts', () => {
    const errors = validateRegistration({ ...valid, login: ' ', password: '', full_name: ' ', birth_date: '', email: '' }, today);
    expect(errors).toMatchObject({ login: expect.any(String), password: expect.any(String), full_name: expect.any(String), birth_date: expect.any(String), email: expect.any(String), phone: expect.any(String) });
  });

  it('rejects future and nonexistent dates but accepts today', () => {
    expect(validateRegistration({ ...valid, birth_date: '2026-12-06' }, today).birth_date).toBeTruthy();
    expect(validateRegistration({ ...valid, birth_date: '2025-02-30' }, today).birth_date).toBeTruthy();
    expect(validateRegistration({ ...valid, birth_date: today }, today).birth_date).toBeUndefined();
  });

  it('accepts one valid contact and rejects a malformed filled contact', () => {
    expect(validateRegistration(valid, today)).toEqual({});
    expect(validateRegistration({ ...valid, phone: '+7 (999) 123-45-67', email: '' }, today)).toEqual({});
    expect(validateRegistration({ ...valid, phone: '12x', email: valid.email }, today).phone).toBeTruthy();
    expect(validateRegistration({ ...valid, phone: '---', email: valid.email }, today).phone).toBeTruthy();
    expect(validateRegistration({ ...valid, phone: '()', email: valid.email }, today).phone).toBeTruthy();
    expect(validateRegistration({ ...valid, email: 'bad@@mail' }, today).email).toBeTruthy();
  });

  it('rejects mismatched passwords and never includes confirmation or role in payload', () => {
    expect(validateRegistration({ ...valid, confirm_password: 'other' }, today).confirm_password).toBeTruthy();
    const payload = toPayload({ ...valid, full_name: ' Иванов Иван ', email: ' patient@example.test ' });
    expect(payload).toEqual({ login: 'patient_1', password: 'secret', full_name: 'Иванов Иван', birth_date: '2000-01-15', phone: null, email: 'patient@example.test' });
    expect(payload).not.toHaveProperty('confirm_password');
    expect(payload).not.toHaveProperty('role');
  });
});
