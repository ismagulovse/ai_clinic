import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { identity, session } from '../auth/api';
import { navigate } from '../auth/navigation';

type Policy = { policy_id: number; policy_type: 'oms' | 'dms'; policy_number: string; insurer_name: string; check_status: string };
type PolicyError = { error?: { code?: string } };

const messages: Record<string, string> = {
  invalid_policy_type: 'Выберите ОМС или ДМС.',
  invalid_policy_number: 'Номер полиса должен содержать только цифры.',
  invalid_insurer_name: 'Укажите страховую организацию.',
  policy_conflict: 'Полис уже зарегистрирован.',
};

export function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'forbidden'>('loading');
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const [type, setType] = useState<'oms' | 'dms'>('oms');
  const [number, setNumber] = useState('');
  const [insurer, setInsurer] = useState('');
  const active = useRef<AbortController | null>(null);

  const load = useCallback(() => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setState('loading'); setError('');
    void (async () => {
      try {
        const current = await session(controller.signal);
        if (controller.signal.aborted) return;
        if (current.kind === 'unauthorized') { navigate('/login'); return; }
        if (current.kind === 'ok' && current.value.must_change_initial_password) { navigate('/change-password'); return; }
        if (current.kind !== 'ok' || current.value.role !== 'patient') { setState('forbidden'); return; }
        const me = await identity(controller.signal);
        if (controller.signal.aborted) return;
        if (me.kind !== 'ok' || me.value.role !== 'patient') { setState('forbidden'); return; }
        const response = await fetch('/api/scheduling/policies', { credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
        if (controller.signal.aborted) return;
        if (response.status === 401) { navigate('/login'); return; }
        if (response.status === 403) { setState('forbidden'); return; }
        if (!response.ok) { setState('error'); return; }
        const body = await response.json() as { policies: Policy[] };
        if (!controller.signal.aborted) { setPolicies(body.policies); setState('ready'); }
      } catch { if (!controller.signal.aborted) setState('error'); }
    })();
  }, []);

  useEffect(() => { load(); return () => active.current?.abort(); }, [load]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const compact = [...number].filter((char) => !/\s/u.test(char)).join('');
    if (!compact || !/^[0-9]+$/u.test(compact)) { setError(messages.invalid_policy_number); return; }
    if (!insurer.trim()) { setError(messages.invalid_insurer_name); return; }
    setPending(true); setError('');
    try {
      const response = await fetch('/api/scheduling/policies', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ policy_type: type, policy_number: number, insurer_name: insurer }),
      });
      if (response.status === 401) { navigate('/login'); return; }
      if (response.status === 403) { setState('forbidden'); return; }
      if (response.ok) {
        const saved = await response.json() as Policy;
        setPolicies((rows) => rows.some((row) => row.policy_id === saved.policy_id) ? rows : [...rows, saved]);
        setNumber(''); setInsurer('');
      } else {
        const body = await response.json() as PolicyError;
        setError(messages[body.error?.code ?? ''] ?? 'Не удалось сохранить полис. Повторите попытку.');
      }
    } catch { setError('Нет связи с сервером. Повторите попытку.'); }
    finally { setPending(false); }
  }

  return <main className="page"><section className="card" aria-labelledby="page-title">
    <p className="eyebrow">АС «Клиника»</p><h1 id="page-title">Мои полисы</h1>
    {state === 'loading' && <p role="status">Загружаем полисы…</p>}
    {state === 'error' && <><p role="alert">Не удалось загрузить полисы.</p><button type="button" onClick={load}>Повторить</button></>}
    {state === 'forbidden' && <p role="alert">Доступ запрещён.</p>}
    {state === 'ready' && <>
      <form className="auth-form" onSubmit={(event) => { void submit(event); }}>
        <div className="form-field"><label htmlFor="policy-type">Тип</label><select id="policy-type" value={type} onChange={(event) => setType(event.target.value as 'oms' | 'dms')}><option value="oms">ОМС</option><option value="dms">ДМС</option></select></div>
        <div className="form-field"><label htmlFor="policy-number">Номер полиса</label><input id="policy-number" value={number} onChange={(event) => setNumber(event.target.value)} required /></div>
        <div className="form-field"><label htmlFor="policy-insurer">Страховая организация</label><input id="policy-insurer" value={insurer} onChange={(event) => setInsurer(event.target.value)} required maxLength={255} /></div>
        {error && <p className="submit-error" role="alert">{error}</p>}
        <button type="submit" disabled={pending}>{pending ? 'Сохраняем…' : 'Сохранить полис'}</button>
      </form>
      <h2>Сохранённые полисы</h2>
      {policies.length === 0 ? <p>Полисов пока нет.</p> : <ul>{policies.map((policy) => <li key={policy.policy_id}>{policy.policy_type === 'oms' ? 'ОМС' : 'ДМС'}: {policy.policy_number} — {policy.insurer_name}</li>)}</ul>}
    </>}
  </section></main>;
}
