/** Calendar day in the clinic time zone, independent of the browser zone. */
export function clinicToday(
  now: Date = new Date(),
  zone: string = import.meta.env.VITE_CLINIC_TIMEZONE || 'Europe/Moscow',
): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(now);
  const value = (kind: 'year' | 'month' | 'day') => parts.find((part) => part.type === kind)?.value;
  return `${value('year')}-${value('month')}-${value('day')}`;
}
