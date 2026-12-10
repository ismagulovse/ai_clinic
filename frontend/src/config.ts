type ApiPath = '/api/health' | '/api/access/register' | '/api/access/consent-documents';

/** Only an optional origin is accepted. Invalid values fall back to same-origin. */
export function apiUrl(path: ApiPath, baseUrl: string = import.meta.env.VITE_API_BASE_URL || ''): string {
  const value = baseUrl.trim();
  if (!value) return path;
  try {
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
      return path;
    }
    return `${url.origin}${path}`;
  } catch {
    return path;
  }
}

export function healthUrl(baseUrl?: string): string {
  return apiUrl('/api/health', baseUrl);
}

export function registrationUrl(baseUrl?: string): string {
  return apiUrl('/api/access/register', baseUrl);
}

export function consentsUrl(baseUrl?: string): string {
  return apiUrl('/api/access/consent-documents', baseUrl);
}
