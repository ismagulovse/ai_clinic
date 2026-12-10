import { useEffect, useState } from 'react';
import { fetchConsentDocuments, fetchConsentStatus, signConsents, type ConsentDocumentsResult, type ConsentStatus } from './api';

export function ConsentPage() {
  const [result, setResult] = useState<ConsentDocumentsResult | null>(null);
  const [checked, setChecked] = useState<Record<number, boolean>>({});
  const [status, setStatus] = useState<ConsentStatus | null>(null);
  const [gate, setGate] = useState<'loading' | 'ready' | 'login' | 'error'>('loading');
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    void fetchConsentStatus(controller.signal).then(async (own) => {
      if (controller.signal.aborted) return;
      if (own.kind !== 'ok') { setGate(own.kind === 'login' ? 'login' : 'error'); return; }
      setStatus(own.value);
      setResult(await fetchConsentDocuments(controller.signal));
      if (!controller.signal.aborted) setGate('ready');
    });
    return () => controller.abort();
  }, []);

  const documents = result?.kind === 'ready' ? result.documents : [];
  const allChecked = documents.length === 3 && documents.every((document) => checked[document.id]);

  async function submit() {
    if (pending || !allChecked) return;
    setPending(true); setMessage('');
    const signed = await signConsents(documents.map((document) => document.id));
    if (signed.kind === 'changed') {
      setChecked({}); setResult(await fetchConsentDocuments());
      const fresh = await fetchConsentStatus();
      if (fresh.kind === 'ok') setStatus(fresh.value);
      setMessage('Редакции изменились. Прочитайте актуальные документы.');
    } else if (signed.kind === 'ok') {
      const fresh = await fetchConsentStatus();
      if (fresh.kind === 'ok') { setStatus(fresh.value); setMessage(fresh.value.complete ? 'Согласия оформлены.' : 'Подтверждение не завершено.'); }
      else setMessage('Не удалось проверить подтверждение. Обновите страницу.');
    } else if (signed.kind === 'login') setGate('login');
    else setMessage(signed.kind === 'incomplete' ? 'Отметьте все документы.' : 'Не удалось подтвердить согласия. Повторите попытку.');
    setPending(false);
  }

  return (
    <main className="page consent-page">
      <section className="card consent-card" aria-labelledby="page-title">
        <p className="eyebrow">АС «Клиника»</p>
        <h1 id="page-title">Согласия пациента</h1>
        <p className="intro">Ознакомьтесь с каждой действующей редакцией. Представленные тексты — учебные образцы.</p>
        {gate === 'loading' && <p role="status">Проверяем сеанс и загружаем документы…</p>}
        {gate === 'login' && <p role="alert">Для подтверждения согласий <a href="/login">войдите в аккаунт</a>.</p>}
        {gate === 'error' && <p role="alert">Не удалось проверить сеанс пациента. Обновите страницу.</p>}
        {gate === 'ready' && result?.kind === 'error' && <p role="alert" className="submit-error">Не удалось загрузить документы. Повторите попытку позже.</p>}
        {gate === 'ready' && status?.complete && <p role="status">Все действующие согласия оформлены.</p>}
        {gate === 'ready' && status && !status.complete && <p role="status">Не подтверждены: {status.missing.map((item) => `№ ${item.number} (${item.version})`).join(', ')}.</p>}
        {documents.map((document) => (
          <article className="consent-document" key={document.id} aria-labelledby={`consent-title-${document.id}`}>
            <h2 id={`consent-title-${document.id}`}>{document.title}</h2>
            <p className="consent-meta">№ {document.number} · редакция {document.version} · действует с {document.effective_from} · обязательный учебный образец</p>
            <div className="consent-text">{document.text}</div>
            <label className="consent-checkbox">
              <input type="checkbox" checked={Boolean(checked[document.id])} disabled={pending} onChange={(event) => { setChecked((current) => ({ ...current, [document.id]: event.target.checked })); setMessage(''); }} />
              <span>Я ознакомился(ась) с документом № {document.number}</span>
            </label>
          </article>
        ))}
        {gate === 'ready' && <button type="button" disabled={!allChecked || pending} onClick={() => { void submit(); }}>{pending ? 'Подтверждаем…' : 'Подтвердить согласия'}</button>}
        {message && <p role="status" className="consent-notice">{message}</p>}
        <a className="page-link" href="/account">Вернуться в аккаунт</a>
      </section>
    </main>
  );
}
