import { useEffect, useState, type FormEvent } from 'react';
import { identity, session } from '../auth/api';
import { navigate } from '../auth/navigation';

type RowError = { row_number: number; message: string };
type UploadResult = { batch_id: number; valid_rows: number; error_rows: number; errors: RowError[] };

export function LabUploadPage() {
  const [allowed, setAllowed] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<UploadResult | null>(null);

  useEffect(() => {
    let active = true;
    void (async () => {
      const current = await session();
      if (!active) return;
      if (current.kind === 'unauthorized') { navigate('/login'); return; }
      if (current.kind === 'ok' && current.value.must_change_initial_password) { navigate('/change-password'); return; }
      const me = await identity();
      if (active) setAllowed(me.kind === 'ok' && me.value.role === 'admin');
    })();
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || pending) return;
    if (file.size > 5 * 1024 * 1024) { setError('Файл превышает 5 МиБ.'); return; }
    setPending(true); setError(''); setResult(null);
    const body = new FormData(); body.append('file', file);
    try {
      const response = await fetch('/api/imports/lab-files', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        body,
      });
      if (response.ok) setResult(await response.json() as UploadResult);
      else if (response.status === 401 || response.status === 403) setError('Доступ запрещён.');
      else {
        const data = await response.json() as { error?: { message?: string } };
        setError(data.error?.message || 'Не удалось загрузить файл.');
      }
    } catch { setError('Не удалось связаться с сервером.'); }
    finally { setPending(false); }
  }

  return <main className="page"><section className="card">
    <p className="eyebrow">АС «Клиника»</p><h1>Загрузка анализов</h1>
    {!allowed ? <p>Доступно только администратору.</p> : <>
      <p>CSV или XLSX, не более 5 МиБ и 10 000 строк. Медицинские результаты на этом этапе не создаются.</p>
      <form onSubmit={(event) => { void submit(event); }}>
        <label htmlFor="lab-file">Лабораторный файл</label>
        <input id="lab-file" type="file" accept=".csv,.xlsx" onChange={(event) => setFile(event.target.files?.[0] || null)} />
        <button type="submit" disabled={pending || !file}>{pending ? 'Загружаем…' : 'Проверить файл'}</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && <div role="status"><p>Загрузка №{result.batch_id}: пригодных строк {result.valid_rows}, ошибок {result.error_rows}.</p>
        <ul>{result.errors.map((item) => <li key={item.row_number}>Строка {item.row_number}: {item.message}</li>)}</ul>
      </div>}
    </>}
  </section></main>;
}
