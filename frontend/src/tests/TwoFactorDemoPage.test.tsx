import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import App from '../App';
import { TwoFactorDemoPage } from '../auth/TwoFactorDemoPage';
import type { TwoFactorVerifier } from '../auth/twoFactorVerifier';
import { demoTwoFactorVerifier } from '../auth/demoTwoFactorVerifier';

beforeEach(() => {
  window.history.replaceState({}, '', '/2fa-demo');
  vi.restoreAllMocks();
});

it('keeps empty input in the form and does not invoke the adapter', () => {
  const verify = vi.fn();
  render(<TwoFactorDemoPage verifier={{ verify }} />);
  expect(screen.getByText(/не подтверждает вход/)).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Проверить' }));
  expect(screen.getByRole('alert').textContent).toContain('Введите код');
  expect(verify).not.toHaveBeenCalled();
});

it('shows pending, demo error and success with a replaceable verifier', async () => {
  let resolve!: (result: { status: 'demo_error' }) => void;
  const verify = vi.fn()
    .mockReturnValueOnce(new Promise((done) => { resolve = done; }))
    .mockResolvedValueOnce({ status: 'demo_success' });
  const verifier: TwoFactorVerifier = { verify };
  render(<TwoFactorDemoPage verifier={verifier} />);
  const input = screen.getByLabelText('Демонстрационный код');
  fireEvent.change(input, { target: { value: 'abc' } });
  fireEvent.click(screen.getByRole('button', { name: 'Проверить' }));
  expect(screen.getByRole('status').textContent).toContain('Проверяем');
  expect(screen.getByRole('button', { name: 'Проверяем…' }).hasAttribute('disabled')).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: 'Проверяем…' }));
  expect(verify).toHaveBeenCalledTimes(1);
  expect(verify).toHaveBeenCalledWith({ code: 'abc' });
  resolve({ status: 'demo_error' });
  expect((await screen.findByRole('alert')).textContent).toContain('не прошёл');
  fireEvent.change(input, { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Проверить' }));
  await waitFor(() => expect(screen.getByRole('status').textContent).toContain('Демонстрационный успех'));
  expect(window.location.pathname).toBe('/2fa-demo');
  expect(verify).toHaveBeenCalledTimes(2);
});

it('handles adapter failure without granting access', async () => {
  const verifier: TwoFactorVerifier = { verify: vi.fn().mockRejectedValue(new Error('test adapter failure')) };
  render(<TwoFactorDemoPage verifier={verifier} />);
  fireEvent.change(screen.getByLabelText('Демонстрационный код'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Проверить' }));
  expect((await screen.findByRole('alert')).textContent).toContain('Не удалось выполнить');
  expect(window.location.pathname).toBe('/2fa-demo');
});

it('uses only a local format check and does not call network or storage', async () => {
  const fetchSpy = vi.spyOn(globalThis, 'fetch');
  const localSpy = vi.spyOn(Storage.prototype, 'setItem');
  const cookieBefore = document.cookie;
  expect(await demoTwoFactorVerifier.verify({ code: '123456' })).toEqual({ status: 'demo_success' });
  expect(await demoTwoFactorVerifier.verify({ code: '１２３４５６' })).toEqual({ status: 'demo_error' });
  expect(await demoTwoFactorVerifier.verify({ code: '12345' })).toEqual({ status: 'demo_error' });
  expect(fetchSpy).not.toHaveBeenCalled();
  expect(localSpy).not.toHaveBeenCalled();
  expect(document.cookie).toBe(cookieBefore);
});

it('opens the demo route without auth API and does not navigate to a protected page', async () => {
  const fetchSpy = vi.spyOn(globalThis, 'fetch');
  render(<App />);
  fireEvent.change(screen.getByLabelText('Демонстрационный код'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Проверить' }));
  await waitFor(() => expect(screen.getByRole('status').textContent).toContain('Демонстрационный успех'));
  await waitFor(() => expect(fetchSpy).not.toHaveBeenCalled());
  expect(window.location.pathname).toBe('/2fa-demo');
  expect(screen.queryByText(/Учётная запись №/)).toBeNull();
});
