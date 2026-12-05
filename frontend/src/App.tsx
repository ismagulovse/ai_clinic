import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchHealth, type HealthState } from './api/health';
import { HealthStatus } from './components/HealthStatus';
import { ConsentPage } from './consents/ConsentPage';
import { RegistrationPage } from './registration/RegistrationPage';

function StatusPage() {
  const [state, setState] = useState<HealthState | 'loading'>('loading');
  const active = useRef<AbortController | null>(null);
  const requestId = useRef(0);

  const check = useCallback(() => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    const id = ++requestId.current;
    setState('loading');
    const timeout = window.setTimeout(() => controller.abort(), 10_000);
    void fetchHealth(controller.signal).then((result) => {
      if (requestId.current === id) setState(result);
    }).finally(() => window.clearTimeout(timeout));
  }, []);

  useEffect(() => {
    check();
    return () => {
      ++requestId.current;
      active.current?.abort();
    };
  }, [check]);

  return (
    <main className="page">
      <section className="card" aria-labelledby="page-title">
        <p className="eyebrow">АС «Клиника»</p>
        <h1 id="page-title">Состояние системы</h1>
        <p className="intro">Проверка доступности сервера и базы данных</p>
        <HealthStatus state={state} />
        <button type="button" onClick={check} disabled={state === 'loading'}>Повторить проверку</button>
        <a className="page-link" href="/register">Регистрация пациента</a>
      </section>
    </main>
  );
}

export default function App() {
  if (window.location.pathname === '/register') return <RegistrationPage />;
  if (window.location.pathname === '/consents') return <ConsentPage />;
  return <StatusPage />;
}
