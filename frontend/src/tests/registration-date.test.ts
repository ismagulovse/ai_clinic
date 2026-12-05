import { describe, expect, it } from 'vitest';
import { clinicToday } from '../registration/date';

describe('clinicToday', () => {
  it('uses the Moscow day across midnight regardless of the browser zone', () => {
    expect(clinicToday(new Date('2026-12-04T20:59:00Z'), 'Europe/Moscow')).toBe('2026-12-04');
    expect(clinicToday(new Date('2026-12-04T21:01:00Z'), 'Europe/Moscow')).toBe('2026-12-05');
  });
});
