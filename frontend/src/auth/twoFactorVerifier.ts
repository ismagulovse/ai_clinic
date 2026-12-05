/** Contract for the TASK-008 demonstration. A result is never an authentication credential. */
export type TwoFactorRequest = { code: string };
export type TwoFactorResult = { status: 'demo_success' | 'demo_error' };

export interface TwoFactorVerifier {
  verify(request: TwoFactorRequest): Promise<TwoFactorResult>;
}
