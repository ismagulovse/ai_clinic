import { useEffect, useState, type FormEvent } from 'react';
import { identity, session } from '../auth/api';
import { navigate } from '../auth/navigation';

type Staff = { user_id: number; login: string; role: 'doctor' | 'admin'; is_active: boolean; full_name: string; position: string; specialty: string | null };

async function staffRequest(method: 'GET' | 'POST', body?: object): Promise<Response> {
  return fetch('/api/access/staff', { method, credentials: 'same-origin', cache: 'no-store',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined });
}

export function StaffPage() {
  const [allowed, setAllowed] = useState(false);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const [role, setRole] = useState<'doctor' | 'admin'>('doctor');
  const [login, setLogin] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [position, setPosition] = useState('');
  const [specialty, setSpecialty] = useState('');

  useEffect(() => {
    let active = true;
    void (async () => {
      const current = await session();
      if (!active) return;
      if (current.kind === 'unauthorized') { navigate('/login'); return; }
      if (current.kind === 'ok' && current.value.must_change_initial_password) { navigate('/change-password'); return; }
      if (current.kind !== 'ok' || current.value.role !== 'admin') { setError('Доступ запрещён.'); return; }
      const me = await identity();
      if (!active) return;
      if (me.kind !== 'ok' || me.value.role !== 'admin') { setError('Доступ запрещён.'); return; }
      setAllowed(true);
      try {
        const response = await staffRequest('GET');
        if (!active) return;
        if (!response.ok) { setAllowed(false); setError('Не удалось загрузить сотрудников.'); return; }
        setStaff(await response.json() as Staff[]);
      } catch { if (active) setError('Не удалось загрузить сотрудников.'); }
    })();
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (!login.trim() || !password || !fullName.trim() || !position.trim() || (role === 'doctor' && !specialty.trim())) {
      setError('Заполните обязательные поля.'); return;
    }
    setPending(true); setError('');
    try {
      const response = await staffRequest('POST', { login, initial_password: password, full_name: fullName, position, role,
        ...(role === 'doctor' ? { specialty } : {}) });
      setPassword('');
      if (response.ok) {
        const created = await response.json() as Staff;
        setStaff((rows) => [...rows, created]);
        setLogin(''); setFullName(''); setPosition(''); setSpecialty('');
      } else if (response.status === 409) setError('Логин уже занят.');
      else if (response.status === 403 || response.status === 401) { setAllowed(false); setError('Доступ запрещён.'); }
      else setError('Не удалось создать сотрудника. Проверьте поля.');
    } catch { setPassword(''); setError('Не удалось создать сотрудника.'); }
    finally { setPending(false); }
  }

  return <main className="page"><section className="card" aria-labelledby="page-title">
    <p className="eyebrow">АС «Клиника»</p><h1 id="page-title">Сотрудники</h1>
    {error && <p role="alert" className="submit-error">{error}</p>}
    {allowed && <>
      <form className="auth-form" onSubmit={(event) => { void submit(event); }}>
        <div className="form-field"><label htmlFor="staff-role">Роль</label><select id="staff-role" value={role} onChange={(event) => setRole(event.target.value as 'doctor' | 'admin')}><option value="doctor">Врач</option><option value="admin">Администратор</option></select></div>
        <div className="form-field"><label htmlFor="staff-login">Логин</label><input id="staff-login" value={login} onChange={(event) => setLogin(event.target.value)} required maxLength={191} /></div>
        <div className="form-field"><label htmlFor="staff-password">Начальный пароль</label><input id="staff-password" type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></div>
        <div className="form-field"><label htmlFor="staff-name">ФИО</label><input id="staff-name" value={fullName} onChange={(event) => setFullName(event.target.value)} required maxLength={255} /></div>
        <div className="form-field"><label htmlFor="staff-position">Должность</label><input id="staff-position" value={position} onChange={(event) => setPosition(event.target.value)} required maxLength={120} /></div>
        {role === 'doctor' && <div className="form-field"><label htmlFor="staff-specialty">Специальность</label><input id="staff-specialty" value={specialty} onChange={(event) => setSpecialty(event.target.value)} required maxLength={120} /></div>}
        <button type="submit" disabled={pending}>{pending ? 'Сохраняем…' : 'Создать сотрудника'}</button>
      </form>
      <h2>Список сотрудников</h2>
      <ul>{staff.map((person) => <li key={person.user_id}>{person.full_name} — {person.role === 'doctor' ? 'Врач' : 'Администратор'}, {person.position}{person.specialty ? `, ${person.specialty}` : ''} ({person.login}) <a href={`/staff/settings?id=${person.user_id}`}>Настроить</a></li>)}</ul>
    </>}
  </section></main>;
}
