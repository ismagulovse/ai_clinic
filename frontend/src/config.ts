/** Only an optional origin is accepted. Invalid values fall back to same-origin. */
export function healthUrl(baseUrl: string = import.meta.env.VITE_API_BASE_URL || ''): string {
  const value = baseUrl.trim();
  if (!value) return '/api/health';
  try {
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
      return '/api/health';
    }
    return `${url.origin}/api/health`;
  } catch {
    return '/api/health';
  }
}
