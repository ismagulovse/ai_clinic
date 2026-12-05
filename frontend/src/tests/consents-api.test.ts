import { beforeEach, expect, it, vi } from 'vitest';
import { consentsUrl } from '../config';
import { fetchConsentDocuments } from '../consents/api';

const documents = [
  { id: 1, number: '123/2021', version: 'v1', title: 'Положение', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный образец первый' },
  { id: 2, number: '456/2022', version: 'v1', title: 'Регламент', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный образец второй' },
  { id: 3, number: '789/2023', version: 'v1', title: 'Согласие', effective_from: '2026-01-01', required: true, educational: true, text: 'Учебный образец третий' },
];

beforeEach(() => vi.stubGlobal('fetch', vi.fn()));

it('uses safe API origin and accepts only a full three-document response', async () => {
  expect(consentsUrl('')).toBe('/api/access/consent-documents');
  expect(consentsUrl('https://user:pass@example.test/private')).toBe('/api/access/consent-documents');
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ documents }), { status: 200 }));
  expect(await fetchConsentDocuments()).toEqual({ kind: 'ready', documents });
  expect(fetch).toHaveBeenCalledWith('/api/access/consent-documents', expect.objectContaining({ method: 'GET' }));
});

it.each([
  { documents: documents.slice(0, 2) },
  { documents: [documents[0], documents[0], documents[2]] },
  { documents: [documents[0], { ...documents[1], id: documents[0].id }, documents[2]] },
  { documents: [{ ...documents[0], text: '' }, documents[1], documents[2]] },
  { documents: [{ ...documents[0], required: false }, documents[1], documents[2]] },
])('rejects an incomplete or invalid document set', async (body) => {
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  expect(await fetchConsentDocuments()).toEqual({ kind: 'error' });
});

it('treats HTTP, malformed JSON and network failures as errors', async () => {
  vi.mocked(fetch)
    .mockResolvedValueOnce(new Response(JSON.stringify({ error: { message: 'private' } }), { status: 503 }))
    .mockResolvedValueOnce(new Response('{private', { status: 200 }))
    .mockRejectedValueOnce(new Error('private'));
  expect(await fetchConsentDocuments()).toEqual({ kind: 'error' });
  expect(await fetchConsentDocuments()).toEqual({ kind: 'error' });
  expect(await fetchConsentDocuments()).toEqual({ kind: 'error' });
});
