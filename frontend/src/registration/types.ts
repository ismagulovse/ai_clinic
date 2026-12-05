export type RegistrationValues = {
  login: string;
  password: string;
  confirm_password: string;
  full_name: string;
  birth_date: string;
  phone: string;
  email: string;
};

export type RegistrationPayload = Omit<RegistrationValues, 'confirm_password' | 'phone' | 'email'> & {
  phone: string | null;
  email: string | null;
};

export type RegistrationErrors = Partial<Record<keyof RegistrationValues, string>>;

export type RegistrationResult =
  | { kind: 'created'; patientNumber: string }
  | { kind: 'error'; reason: 'login_taken' | 'invalid_registration' | 'unavailable' };
