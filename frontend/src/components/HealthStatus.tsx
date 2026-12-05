import type { HealthState } from '../api/health';

type DisplayState = HealthState | 'loading';

const messages: Record<DisplayState, string> = {
  loading: 'Проверяем состояние…',
  healthy: 'Сервер и база данных доступны',
  database_unavailable: 'Сервер отвечает, база данных недоступна',
  server_unavailable: 'Не удалось связаться с сервером',
  invalid_response: 'Не удалось проверить состояние системы',
};

export function HealthStatus({ state }: { state: DisplayState }) {
  return (
    <div className={`status status--${state}`} role={state === 'loading' || state === 'healthy' ? 'status' : 'alert'} aria-live={state === 'loading' || state === 'healthy' ? 'polite' : 'assertive'}>
      <span className="status__indicator" aria-hidden="true" />
      <p>{messages[state]}</p>
    </div>
  );
}
