import type { TwoFactorVerifier } from './twoFactorVerifier';

/** Format-only, in-memory demonstration. It does not verify a secret or identity. */
export const demoTwoFactorVerifier: TwoFactorVerifier = {
  async verify({ code }) {
    return { status: /^[0-9]{6}$/.test(code) ? 'demo_success' : 'demo_error' };
  },
};
