import { useEffect, useState } from 'react';
import { fetchConsentDocuments, type ConsentDocumentsResult } from './api';

export function ConsentPage() {
  const [result, setResult] = useState<ConsentDocumentsResult | null>(null);
  const [checked, setChecked] = useState<Record<number, boolean>>({});
  const [notice, setNotice] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 10_000);
    void fetchConsentDocuments(controller.signal).then(setResult).finally(() => window.clearTimeout(timeout));
    return () => { controller.abort(); window.clearTimeout(timeout); };
  }, []);

  const documents = result?.kind === 'ready' ? result.documents : [];
  const allChecked = documents.length === 3 && documents.every((document) => checked[document.id]);

  return (
    <main className="page consent-page">
      <section className="card consent-card" aria-labelledby="page-title">
        <p className="eyebrow">АС «Клиника»</p>
        <h1 id="page-title">Согласия пациента</h1>
        <p className="intro">Ознакомьтесь с каждой действующей редакцией. Представленные тексты — учебные образцы.</p>
        {result === null && <p role="status">Загружаем документы…</p>}
        {result?.kind === 'error' && <p role="alert" className="submit-error">Не удалось загрузить документы. Повторите попытку позже.</p>}
        {documents.map((document) => (
          <article className="consent-document" key={document.id} aria-labelledby={`consent-title-${document.id}`}>
            <h2 id={`consent-title-${document.id}`}>{document.title}</h2>
            <p className="consent-meta">№ {document.number} · редакция {document.version} · действует с {document.effective_from} · обязательный учебный образец</p>
            <div className="consent-text">{document.text}</div>
            <label className="consent-checkbox">
              <input type="checkbox" checked={Boolean(checked[document.id])} onChange={(event) => { setChecked((current) => ({ ...current, [document.id]: event.target.checked })); setNotice(false); }} />
              <span>Я ознакомился(ась) с документом № {document.number}</span>
            </label>
          </article>
        ))}
        <button type="button" disabled={!allChecked} onClick={() => setNotice(true)}>Продолжить</button>
        {notice && <p role="status" className="consent-notice">Отметки не сохраняются. Подтверждение согласий пока недоступно.</p>}
        <a className="page-link" href="/register">Вернуться к регистрации</a>
      </section>
    </main>
  );
}
