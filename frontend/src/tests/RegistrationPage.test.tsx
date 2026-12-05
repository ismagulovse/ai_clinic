import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import App from '../App';
import { RegistrationPage } from '../registration/RegistrationPage';
import { submitRegistration } from '../registration/api';

vi.mock('../registration/api', () => ({ submitRegistration: vi.fn() }));
beforeEach(() => { vi.mocked(submitRegistration).mockReset(); });
afterEach(() => window.history.replaceState({}, '', '/'));

function fillValidEmailOnly() {
  fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'patient_1' } });
  fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'secret' } });
  fireEvent.change(screen.getByLabelText('Повторите пароль'), { target: { value: 'secret' } });
  fireEvent.change(screen.getByLabelText('ФИО'), { target: { value: 'Иванов Иван Иванович' } });
  fireEvent.change(screen.getByLabelText('Дата рождения'), { target: { value: '2000-01-15' } });
  fireEvent.change(screen.getByLabelText('Электронная почта'), { target: { value: 'patient@example.test' } });
}

it('binds required errors to fields and blocks empty submission', () => {
  render(<RegistrationPage />);
  fireEvent.click(screen.getByRole('button', { name: 'Создать профиль' }));
  expect(submitRegistration).not.toHaveBeenCalled();
  const login = screen.getByLabelText('Логин');
  const description = login.getAttribute('aria-describedby');
  expect(description).toBeTruthy();
  expect(document.getElementById(description!)?.textContent).toContain('Укажите логин');
  expect(screen.getByText('Укажите дату рождения')).toBeTruthy();
});

it('allows email without phone, informs about SMS, and blocks repeated submission', async () => {
  let resolve!: (value: { kind: 'created'; patientNumber: string }) => void;
  vi.mocked(submitRegistration).mockReturnValue(new Promise((done) => { resolve = done; }));
  render(<RegistrationPage />);
  fillValidEmailOnly();
  expect(screen.getByText('Без телефона SMS недоступны')).toBeTruthy();
  const button = screen.getByRole('button', { name: 'Создать профиль' });
  fireEvent.click(button);
  expect(button.hasAttribute('disabled')).toBe(true);
  fireEvent.click(button);
  expect(submitRegistration).toHaveBeenCalledTimes(1);
  expect(submitRegistration).toHaveBeenCalledWith(expect.objectContaining({ phone: null, email: 'patient@example.test' }), expect.any(AbortSignal));
  resolve({ kind: 'created', patientNumber: '000001' });
  expect(await screen.findByText(/Следующий шаг — согласия/)).toBeTruthy();
  expect(screen.getByText(/Профиль создан/)).toBeTruthy();
});

it('keeps non-password fields after failure and never shows false success', async () => {
  vi.mocked(submitRegistration).mockResolvedValue({ kind: 'error', reason: 'unavailable' });
  render(<RegistrationPage />);
  fillValidEmailOnly();
  fireEvent.click(screen.getByRole('button', { name: 'Создать профиль' }));
  expect((await screen.findByRole('alert')).textContent).toContain('Не удалось создать профиль');
  expect((screen.getByLabelText('ФИО') as HTMLInputElement).value).toBe('Иванов Иван Иванович');
  expect((screen.getByLabelText('Электронная почта') as HTMLInputElement).value).toBe('patient@example.test');
  expect((screen.getByLabelText('Пароль') as HTMLInputElement).value).toBe('');
  expect((screen.getByLabelText('Повторите пароль') as HTMLInputElement).value).toBe('');
  expect(screen.queryByText(/Профиль создан/)).toBeNull();
});

it('does not submit a future birth date', () => {
  render(<RegistrationPage />);
  fillValidEmailOnly();
  fireEvent.change(screen.getByLabelText('Дата рождения'), { target: { value: '2999-01-01' } });
  fireEvent.click(screen.getByRole('button', { name: 'Создать профиль' }));
  expect(submitRegistration).not.toHaveBeenCalled();
  expect(screen.getByText(/корректную дату рождения/)).toBeTruthy();
});

it('does not submit a separator-only phone even when email is valid', () => {
  render(<RegistrationPage />);
  fillValidEmailOnly();
  fireEvent.change(screen.getByLabelText('Телефон'), { target: { value: '---' } });
  fireEvent.click(screen.getByRole('button', { name: 'Создать профиль' }));
  expect(submitRegistration).not.toHaveBeenCalled();
  expect(screen.getByText('Проверьте формат телефона')).toBeTruthy();
});

it('opens the form directly at /register', () => {
  window.history.replaceState({}, '', '/register');
  render(<App />);
  expect(screen.getByRole('heading', { name: 'Регистрация пациента' })).toBeTruthy();
  expect(screen.queryByText('Состояние системы')).toBeNull();
});

it('aborts a pending request when the form is removed', () => {
  vi.mocked(submitRegistration).mockImplementation((_payload, signal) => new Promise((resolve) => {
    signal?.addEventListener('abort', () => resolve({ kind: 'error', reason: 'unavailable' }));
  }));
  const view = render(<RegistrationPage />);
  fillValidEmailOnly();
  fireEvent.click(screen.getByRole('button', { name: 'Создать профиль' }));
  const signal = vi.mocked(submitRegistration).mock.calls[0][1];
  expect(signal?.aborted).toBe(false);
  view.unmount();
  expect(signal?.aborted).toBe(true);
});
