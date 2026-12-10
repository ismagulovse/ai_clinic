import { consentsUrl } from '../config';

export type ConsentDocument = {
  id: number;
  number: string;
  version: string;
  title: string;
  effective_from: string;
  required: true;
  educational: true;
  text: string;
};

export type ConsentDocumentsResult =
  | { kind: 'ready'; documents: ConsentDocument[] }
  | { kind: 'error' };

const expectedNumbers = ['123/2021', '456/2022', '789/2023'];

function isDocument(value: unknown, number: string): value is ConsentDocument {
  if (typeof value !== 'object' || value === null) return false;
  const item = value as Record<string, unknown>;
  return Number.isSafeInteger(item.id) && Number(item.id) > 0 && item.number === number
    && typeof item.version === 'string' && item.version.trim().length > 0
    && typeof item.title === 'string' && item.title.trim().length > 0
    && typeof item.effective_from === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(item.effective_from)
    && item.required === true && item.educational === true
    && typeof item.text === 'string' && item.text.trim().length > 0;
}

export async function fetchConsentDocuments(signal?: AbortSignal): Promise<ConsentDocumentsResult> {
  try {
    const response = await fetch(consentsUrl(), { method: 'GET', signal, headers: { Accept: 'application/json' } });
    if (!response.ok) return { kind: 'error' };
    const body: unknown = await response.json();
    if (typeof body !== 'object' || body === null || !('documents' in body)) return { kind: 'error' };
    const documents = body.documents;
    if (!Array.isArray(documents) || documents.length !== 3 || !documents.every((item, index) => isDocument(item, expectedNumbers[index]))) return { kind: 'error' };
    if (new Set(documents.map((document) => document.id)).size !== 3) return { kind: 'error' };
    return { kind: 'ready', documents };
  } catch {
    return { kind: 'error' };
  }
}

export type ConsentStatus = { complete: boolean; missing: Array<Pick<ConsentDocument, 'id' | 'number' | 'version' | 'title'>> };
export type ConsentActionResult<T> = { kind: 'ok'; value: T } | { kind: 'login' | 'password' | 'forbidden' | 'changed' | 'incomplete' | 'error' };

export async function fetchConsentStatus(signal?: AbortSignal): Promise<ConsentActionResult<ConsentStatus>> {
  try {
    const response = await fetch('/api/access/consents/status', { credentials: 'same-origin', cache: 'no-store', signal });
    if (response.status === 401) return { kind: 'login' };
    if (response.status === 403) return { kind: 'forbidden' };
    if (!response.ok) return { kind: 'error' };
    const body: unknown = await response.json();
    if (!body || typeof body !== 'object' || !('complete' in body) || typeof body.complete !== 'boolean' || !('missing' in body) || !Array.isArray(body.missing)) return { kind: 'error' };
    if (!body.missing.every((item: unknown) => item && typeof item === 'object' && 'id' in item && Number.isSafeInteger(item.id) && 'number' in item && typeof item.number === 'string' && 'version' in item && typeof item.version === 'string' && 'title' in item && typeof item.title === 'string')) return { kind: 'error' };
    return { kind: 'ok', value: body as ConsentStatus };
  } catch { return { kind: 'error' }; }
}

export async function signConsents(ids: number[], signal?: AbortSignal): Promise<ConsentActionResult<true>> {
  try {
    const response = await fetch('/api/access/consents', { method: 'POST', credentials: 'same-origin', cache: 'no-store', signal,
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ document_ids: ids }) });
    if (response.status === 401) return { kind: 'login' };
    if (response.status === 403) return { kind: 'forbidden' };
    if (response.status === 409) return { kind: 'changed' };
    if (response.status === 400) return { kind: 'incomplete' };
    if (!response.ok) return { kind: 'error' };
    const body: unknown = await response.json();
    return body && typeof body === 'object' && 'complete' in body && body.complete === true ? { kind: 'ok', value: true } : { kind: 'error' };
  } catch { return { kind: 'error' }; }
}
