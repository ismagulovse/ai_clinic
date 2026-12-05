import { StrictMode } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import App from '../App';
import { fetchHealth } from '../api/health';

vi.mock('../api/health', () => ({ fetchHealth: vi.fn() }));

beforeEach(() => vi.mocked(fetchHealth).mockReset());

it('shows loading, then healthy status', async () => {
  let resolve!: (value: 'healthy') => void;
  vi.mocked(fetchHealth).mockReturnValue(new Promise((done) => { resolve = done; }));
  render(<App />);
  expect(screen.getByText('Проверяем состояние…')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Повторить проверку' }).hasAttribute('disabled')).toBe(true);
  resolve('healthy');
  expect(await screen.findByText('Сервер и база данных доступны')).toBeTruthy();
});

it.each([
  ['database_unavailable', 'Сервер отвечает, база данных недоступна'],
  ['server_unavailable', 'Не удалось связаться с сервером'],
  ['invalid_response', 'Не удалось проверить состояние системы'],
] as const)('shows %s safely', async (state, message) => {
  vi.mocked(fetchHealth).mockResolvedValue(state);
  render(<App />);
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', message);
});

it('rechecks without keeping stale success', async () => {
  vi.mocked(fetchHealth).mockResolvedValueOnce('healthy').mockResolvedValueOnce('server_unavailable');
  render(<App />);
  await screen.findByText('Сервер и база данных доступны');
  fireEvent.click(screen.getByRole('button', { name: 'Повторить проверку' }));
  expect(screen.queryByText('Сервер и база данных доступны')).toBeNull();
  expect(await screen.findByText('Не удалось связаться с сервером')).toBeTruthy();
});

it('ignores an older response after a newer check', async () => {
  let first!: (value: 'healthy') => void;
  vi.mocked(fetchHealth)
    .mockReturnValueOnce(new Promise((done) => { first = done; }))
    .mockResolvedValueOnce('database_unavailable');
  render(<StrictMode><App /></StrictMode>);
  expect(await screen.findByText('Сервер отвечает, база данных недоступна')).toBeTruthy();
  first('healthy');
  await waitFor(() => expect(screen.queryByText('Сервер и база данных доступны')).toBeNull());
});
