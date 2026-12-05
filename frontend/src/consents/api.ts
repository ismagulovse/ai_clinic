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
