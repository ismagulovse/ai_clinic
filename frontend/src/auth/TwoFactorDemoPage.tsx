import { useState, type FormEvent } from 'react';
import type { TwoFactorVerifier } from './twoFactorVerifier';

type Feedback = 'empty' | 'pending' | 'error' | 'failed' | 'success' | null;

export function TwoFactorDemoPage({ verifier }: { verifier: TwoFactorVerifier }) {
  const [code, setCode] = useState('');
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (feedback === 'pending') return;
    if (!code.trim()) { setFeedback('empty'); return; }
    setFeedback('pending');
    try {
      const result = await verifier.verify({ code });
      setFeedback(result.status === 'demo_success' ? 'success' : 'error');
      if (result.status === 'demo_success') setCode('');
    } catch {
      setFeedback('failed');
    }
  }

  return <main className="page"><section className="card auth-card" aria-labelledby="page-title">
    <p className="eyebrow">АС «Клиника» · учебная демонстрация</p>
    <h1 id="page-title">Шаблон второго фактора</h1>
    <p className="intro">Это демонстрация интерфейса. Код не подтверждает вход и не даёт доступ к аккаунту. Настоящая 2FA здесь не реализована.</p>
    <form className="auth-form" noValidate onSubmit={(event) => { void submit(event); }}>
      <div className="form-field">
        <label htmlFor="demo-code">Демонстрационный код</label>
        <input id="demo-code" type="text" inputMode="numeric" autoComplete="off" value={code} disabled={feedback === 'pending'} onChange={(event) => { setCode(event.target.value); setFeedback(null); }} aria-invalid={feedback === 'empty' || feedback === 'error' || feedback === 'failed'} aria-describedby="demo-hint" />
        <p id="demo-hint" className="field-hint">Для имитации успеха введите любые шесть цифр. Это проверка формата, не секрета.</p>
      </div>
      {feedback === 'empty' && <p role="alert" className="submit-error">Введите код.</p>}
      {feedback === 'pending' && <p role="status">Проверяем демонстрационный код…</p>}
      {feedback === 'error' && <p role="alert" className="submit-error">Код не прошёл демонстрационную проверку формата.</p>}
      {feedback === 'failed' && <p role="alert" className="submit-error">Не удалось выполнить демонстрационную проверку. Попробуйте снова.</p>}
      {feedback === 'success' && <p role="status" className="consent-notice">Демонстрационный успех: формат верный. Сеанс и доступ не предоставлены.</p>}
      <button type="submit" disabled={feedback === 'pending'}>{feedback === 'pending' ? 'Проверяем…' : 'Проверить'}</button>
    </form>
    <a className="page-link" href="/login">К парольному входу</a>
  </section></main>;
}
