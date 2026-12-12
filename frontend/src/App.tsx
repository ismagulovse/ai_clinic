import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchHealth, type HealthState } from './api/health';
import { HealthStatus } from './components/HealthStatus';
import { ConsentPage } from './consents/ConsentPage';
import { RegistrationPage } from './registration/RegistrationPage';
import { AccountPage, ChangePasswordPage, LoginPage } from './auth/AuthPages';
import { TwoFactorDemoPage } from './auth/TwoFactorDemoPage';
import { demoTwoFactorVerifier } from './auth/demoTwoFactorVerifier';
import type { TwoFactorVerifier } from './auth/twoFactorVerifier';
import { StaffPage } from './staff/StaffPage';
import { StaffSettingsPage } from './staff/StaffSettingsPage';
import { PoliciesPage } from './policies/PoliciesPage';
import { AdminCardPage } from './medical/AdminCardPage';
import { LabUploadPage } from './imports/LabUploadPage';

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

export default function App({ demoVerifier = demoTwoFactorVerifier }: { demoVerifier?: TwoFactorVerifier | null }) {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const updatePath = () => setPath(window.location.pathname);
    window.addEventListener('popstate', updatePath);
    return () => window.removeEventListener('popstate', updatePath);
  }, []);
  if (path === '/register') return <RegistrationPage />;
  if (path === '/consents') return <ConsentPage />;
  if (path === '/login') return <LoginPage />;
  if (path === '/change-password') return <ChangePasswordPage />;
  if (path === '/account') return <AccountPage />;
  if (path === '/staff') return <StaffPage />;
  if (path === '/staff/settings') return <StaffSettingsPage />;
  if (path === '/policies') return <PoliciesPage />;
  if (path === '/admin/cards') return <AdminCardPage />;
  if (path === '/admin/lab-upload') return <LabUploadPage />;
  if (path === '/2fa-demo' && demoVerifier) return <TwoFactorDemoPage verifier={demoVerifier} />;
  return <StatusPage />;
}
