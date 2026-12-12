import { useEffect, useState, type FormEvent } from 'react';
import { identity, session } from '../auth/api';
import { navigate } from '../auth/navigation';

type Detail = { user_id: number; login: string; role: 'doctor' | 'admin'; full_name: string; position: string; specialty: string | null; service_codes: string[] };
type Service = { code: string; name: string };

export function StaffSettingsPage() {
  const userId = Number(new URLSearchParams(window.location.search).get('id'));
  const [detail, setDetail] = useState<Detail | null>(null);
  const [catalog, setCatalog] = useState<Service[]>([]);
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let active = true;
    void (async () => {
      const current = await session();
      if (!active) return;
      if (current.kind === 'unauthorized') { navigate('/login'); return; }
      if (current.kind === 'ok' && current.value.must_change_initial_password) { navigate('/change-password'); return; }
      const me = await identity();
      if (!active) return;
      if (me.kind !== 'ok' || me.value.role !== 'admin' || !Number.isInteger(userId) || userId <= 0) { setMessage('Доступ запрещён.'); return; }
      try {
        const [staffResult, servicesResult] = await Promise.all([
          fetch(`/api/access/staff/${userId}`, { credentials: 'same-origin', cache: 'no-store' }),
          fetch('/api/scheduling/services', { credentials: 'same-origin', cache: 'no-store' }),
        ]);
        if (!active) return;
        if (!staffResult.ok || !servicesResult.ok) { setMessage('Не удалось загрузить данные.'); return; }
        setDetail(await staffResult.json() as Detail);
        setCatalog(await servicesResult.json() as Service[]);
      } catch { if (active) setMessage('Не удалось загрузить данные.'); }
    })();
    return () => { active = false; };
  }, [userId]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!detail || pending) return;
    setPending(true); setMessage('');
    try {
      const response = await fetch(`/api/access/staff/${userId}`, {
        method: 'PATCH', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role: detail.role, full_name: detail.full_name, position: detail.position,
          specialty: detail.role === 'doctor' ? detail.specialty : null,
          service_codes: detail.role === 'doctor' ? detail.service_codes : [] }),
      });
      if (!response.ok) { setMessage(response.status === 409 ? 'Изменение конфликтует с действующими данными.' : 'Не удалось сохранить сотрудника.'); return; }
      setDetail(await response.json() as Detail); setMessage('Сохранено.');
    } catch { setMessage('Не удалось сохранить сотрудника.'); }
    finally { setPending(false); }
  }

  return <main className="page"><section className="card">
    <h1>Настройка сотрудника</h1><a href="/staff">К списку сотрудников</a>
    {message && <p role="status">{message}</p>}
    {detail && <form onSubmit={(event) => void save(event)}>
      <p>{detail.login}</p>
      <label>Роль <select value={detail.role} onChange={(event) => setDetail({ ...detail, role: event.target.value as Detail['role'] })}><option value="doctor">Врач</option><option value="admin">Администратор</option></select></label>
      <label>ФИО <input required value={detail.full_name} onChange={(event) => setDetail({ ...detail, full_name: event.target.value })} /></label>
      <label>Должность <input required value={detail.position} onChange={(event) => setDetail({ ...detail, position: event.target.value })} /></label>
      {detail.role === 'doctor' && <><label>Специальность <input required value={detail.specialty ?? ''} onChange={(event) => setDetail({ ...detail, specialty: event.target.value })} /></label>
        <fieldset><legend>Услуги врача</legend>{catalog.map((service) => <label key={service.code}><input type="checkbox" checked={detail.service_codes.includes(service.code)} onChange={(event) => setDetail({ ...detail, service_codes: event.target.checked ? [...detail.service_codes, service.code] : detail.service_codes.filter((code) => code !== service.code) })} />{service.name}</label>)}</fieldset></>}
      <button disabled={pending} type="submit">{pending ? 'Сохранение…' : 'Сохранить'}</button>
    </form>}
  </section></main>;
}
