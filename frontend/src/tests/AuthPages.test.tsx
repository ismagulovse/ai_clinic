import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import App from '../App';
import { changeInitialPassword, identity, login, logout, session } from '../auth/api';

vi.mock('../auth/api', () => ({
  changeInitialPassword: vi.fn(), identity: vi.fn(), login: vi.fn(), logout: vi.fn(), session: vi.fn(),
}));

beforeEach(() => {
  for (const method of [changeInitialPassword, identity, login, logout, session]) vi.mocked(method).mockReset();
  window.history.replaceState({}, '', '/login');
});

it('requires login and password, shows a generic credential error, then opens the account', async () => {
  vi.mocked(login).mockResolvedValueOnce({ kind: 'unauthorized' }).mockResolvedValueOnce({ kind: 'ok', value: 'account' });
  vi.mocked(session).mockResolvedValue({ kind: 'ok', value: { role: 'patient', must_change_initial_password: false } });
  vi.mocked(identity).mockResolvedValue({ kind: 'ok', value: { user_id: 7, role: 'patient' } });
  render(<App demoVerifier={null} />);
  fireEvent.click(screen.getByRole('button', { name: 'Войти' }));
  expect(login).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'patient' } });
  fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'wrong' } });
  fireEvent.click(screen.getByRole('button', { name: 'Войти' }));
  expect((await screen.findByRole('alert')).textContent).toContain('Неверный логин или пароль');
  expect((screen.getByLabelText('Пароль') as HTMLInputElement).value).toBe('');
  fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'correct' } });
  fireEvent.click(screen.getByRole('button', { name: 'Войти' }));
  expect(await screen.findByText('Учётная запись № 7')).toBeTruthy();
  expect(window.location.pathname).toBe('/account');
});

it('shows initial password change only after a limited session and clears password fields on failure', async () => {
  vi.mocked(login).mockResolvedValue({ kind: 'ok', value: 'change_password' });
  vi.mocked(session).mockResolvedValue({ kind: 'ok', value: { role: 'doctor', must_change_initial_password: true } });
  vi.mocked(changeInitialPassword).mockResolvedValueOnce('invalid').mockResolvedValueOnce('ok');
  vi.mocked(identity).mockResolvedValue({ kind: 'ok', value: { user_id: 8, role: 'doctor' } });
  render(<App demoVerifier={null} />);
  fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'doctor' } });
  fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'initial' } });
  fireEvent.click(screen.getByRole('button', { name: 'Войти' }));
  await screen.findByRole('heading', { name: 'Смена начального пароля' });
  expect(await screen.findByLabelText('Текущий пароль')).toBeTruthy();
  fireEvent.change(screen.getByLabelText('Текущий пароль'), { target: { value: 'initial' } });
  fireEvent.change(screen.getByLabelText('Новый пароль'), { target: { value: 'new-secret' } });
  fireEvent.change(screen.getByLabelText('Повторите новый пароль'), { target: { value: 'different' } });
  fireEvent.click(screen.getByRole('button', { name: 'Сменить пароль' }));
  expect(changeInitialPassword).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Повторите новый пароль'), { target: { value: 'new-secret' } });
  fireEvent.click(screen.getByRole('button', { name: 'Сменить пароль' }));
  expect((await screen.findByRole('alert')).textContent).toContain('Проверьте текущий');
  expect((screen.getByLabelText('Текущий пароль') as HTMLInputElement).value).toBe('');
  vi.mocked(session).mockResolvedValue({ kind: 'ok', value: { role: 'doctor', must_change_initial_password: false } });
  fireEvent.change(screen.getByLabelText('Текущий пароль'), { target: { value: 'initial' } });
  fireEvent.change(screen.getByLabelText('Новый пароль'), { target: { value: 'new-secret' } });
  fireEvent.change(screen.getByLabelText('Повторите новый пароль'), { target: { value: 'new-secret' } });
  fireEvent.click(screen.getByRole('button', { name: 'Сменить пароль' }));
  expect(await screen.findByText('Учётная запись № 8')).toBeTruthy();
});

it('hides identity before verification and after logout, including browser back', async () => {
  let resolve!: (value: { kind: 'ok'; value: { user_id: number; role: 'patient' } }) => void;
  vi.mocked(session).mockResolvedValue({ kind: 'ok', value: { role: 'patient', must_change_initial_password: false } });
  vi.mocked(identity).mockReturnValueOnce(new Promise((done) => { resolve = done; })).mockResolvedValueOnce({ kind: 'unauthorized' });
  vi.mocked(logout).mockResolvedValue(true);
  window.history.replaceState({}, '', '/account');
  render(<App demoVerifier={null} />);
  expect(screen.queryByText('Учётная запись № 9')).toBeNull();
  resolve({ kind: 'ok', value: { user_id: 9, role: 'patient' } });
  expect(await screen.findByText('Учётная запись № 9')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Выйти' }));
  expect(screen.queryByText('Учётная запись № 9')).toBeNull();
  await screen.findByRole('heading', { name: 'Вход' });
  window.history.pushState({}, '', '/account');
  fireEvent.popState(window);
  expect(screen.queryByText('Учётная запись № 9')).toBeNull();
  await waitFor(() => expect(window.location.pathname).toBe('/login'));
});

it('redirects a limited session away from the account before showing any identity', async () => {
  window.history.replaceState({}, '', '/account');
  vi.mocked(session).mockResolvedValue({ kind: 'ok', value: { role: 'admin', must_change_initial_password: true } });
  render(<App demoVerifier={null} />);
  expect(await screen.findByRole('heading', { name: 'Смена начального пароля' })).toBeTruthy();
  expect(identity).not.toHaveBeenCalled();
  expect(screen.queryByText(/Учётная запись/)).toBeNull();
});
