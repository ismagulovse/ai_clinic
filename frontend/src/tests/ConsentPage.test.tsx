import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { ConsentPage } from '../consents/ConsentPage';
import { fetchConsentDocuments, type ConsentDocument } from '../consents/api';

vi.mock('../consents/api', () => ({ fetchConsentDocuments: vi.fn() }));

const documents: ConsentDocument[] = [
  { id: 1, number: '123/2021', version: 'v1', title: 'Первый акт', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный текст первый целиком.' },
  { id: 2, number: '456/2022', version: 'v1', title: 'Второй акт', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный текст второй целиком.' },
  { id: 3, number: '789/2023', version: 'v1', title: 'Третий акт', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный текст третий целиком.' },
];

beforeEach(() => vi.mocked(fetchConsentDocuments).mockResolvedValue({ kind: 'ready', documents }));

it('shows three separate unchecked boxes and full educational texts', async () => {
  render(<ConsentPage />);
  expect(await screen.findByText('Учебный текст третий целиком.')).toBeTruthy();
  const boxes = screen.getAllByRole('checkbox') as HTMLInputElement[];
  expect(boxes).toHaveLength(3);
  expect(boxes.every((box) => !box.checked)).toBe(true);
  expect(screen.getByRole('button', { name: 'Продолжить' }).hasAttribute('disabled')).toBe(true);
  for (const box of boxes) fireEvent.click(box);
  expect(screen.getByRole('button', { name: 'Продолжить' }).hasAttribute('disabled')).toBe(false);
  fireEvent.click(screen.getByRole('button', { name: 'Продолжить' }));
  expect(screen.getByRole('status').textContent).toContain('не сохраняются');
});

it('blocks continuation and shows an error if documents cannot be loaded', async () => {
  vi.mocked(fetchConsentDocuments).mockResolvedValue({ kind: 'error' });
  render(<ConsentPage />);
  expect((await screen.findByRole('alert')).textContent).toContain('Не удалось загрузить');
  expect(screen.getByRole('button', { name: 'Продолжить' }).hasAttribute('disabled')).toBe(true);
  expect(screen.queryByRole('checkbox')).toBeNull();
});
