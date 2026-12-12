import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { changeInitialPassword, identity, login, logout, session, type Identity } from './api';
import { navigate } from './navigation';

function Frame({ title, intro, children }: { title: string; intro: string; children: React.ReactNode }) {
  return <main className="page"><section className="card auth-card" aria-labelledby="page-title">
    <p className="eyebrow">АС «Клиника»</p><h1 id="page-title">{title}</h1><p className="intro">{intro}</p>{children}
  </section></main>;
}

export function LoginPage() {
  const [loginName, setLoginName] = useState('');
  const [password, setPassword] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => active.current?.abort(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (!loginName.trim() || !password) { setError('Введите логин и пароль.'); return; }
    const controller = new AbortController();
    active.current = controller;
    setPending(true); setError('');
    const result = await login(loginName.trim(), password, controller.signal);
    if (controller.signal.aborted) return;
    setPassword(''); setPending(false);
    if (result.kind === 'ok') navigate(result.value === 'change_password' ? '/change-password' : '/account');
    else setError(result.kind === 'unauthorized' ? 'Неверный логин или пароль.' : 'Не удалось войти. Попробуйте позже.');
  }

  return <Frame title="Вход" intro="Войдите в свой аккаунт клиники">
    <form className="auth-form" noValidate onSubmit={(event) => { void submit(event); }}>
      <div className="form-field"><label htmlFor="auth-login">Логин</label>
        <input id="auth-login" autoComplete="username" value={loginName} onChange={(event) => { setLoginName(event.target.value); setError(''); }} required /></div>
      <div className="form-field"><label htmlFor="auth-password">Пароль</label>
        <input id="auth-password" type="password" autoComplete="current-password" value={password} onChange={(event) => { setPassword(event.target.value); setError(''); }} required /></div>
      {error && <p className="submit-error" role="alert">{error}</p>}
      <button type="submit" disabled={pending}>{pending ? 'Входим…' : 'Войти'}</button>
    </form>
    <a className="page-link" href="/register">Зарегистрировать пациента</a>
  </Frame>;
}

export function ChangePasswordPage() {
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [repeatPassword, setRepeatPassword] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    active.current = controller;
    void session(controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      if (result.kind === 'unauthorized') navigate('/login');
      else if (result.kind === 'ok' && !result.value.must_change_initial_password) navigate('/account');
      else setState(result.kind === 'ok' ? 'ready' : 'error');
    });
    return () => { controller.abort(); active.current?.abort(); };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (!currentPassword || !newPassword || !repeatPassword) { setError('Заполните все поля.'); return; }
    if (newPassword !== repeatPassword) { setError('Новые пароли не совпадают.'); return; }
    const controller = new AbortController();
    active.current = controller;
    setPending(true); setError('');
    const result = await changeInitialPassword(currentPassword, newPassword, controller.signal);
    if (controller.signal.aborted) return;
    setCurrentPassword(''); setNewPassword(''); setRepeatPassword(''); setPending(false);
    if (result === 'ok') navigate('/account');
    else if (result === 'unauthorized') navigate('/login');
    else setError(result === 'invalid' ? 'Проверьте текущий и новый пароль.' : 'Не удалось сменить пароль. Попробуйте позже.');
  }

  return <Frame title="Смена начального пароля" intro="Для продолжения задайте новый пароль">
    {state === 'loading' && <p role="status">Проверяем сеанс…</p>}
    {state === 'error' && <p role="alert" className="submit-error">Не удалось проверить сеанс. Обновите страницу.</p>}
    {state === 'ready' && <form className="auth-form" noValidate onSubmit={(event) => { void submit(event); }}>
      <div className="form-field"><label htmlFor="current-password">Текущий пароль</label><input id="current-password" type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => { setCurrentPassword(event.target.value); setError(''); }} /></div>
      <div className="form-field"><label htmlFor="new-password">Новый пароль</label><input id="new-password" type="password" autoComplete="new-password" value={newPassword} onChange={(event) => { setNewPassword(event.target.value); setError(''); }} /></div>
      <div className="form-field"><label htmlFor="repeat-password">Повторите новый пароль</label><input id="repeat-password" type="password" autoComplete="new-password" value={repeatPassword} onChange={(event) => { setRepeatPassword(event.target.value); setError(''); }} /></div>
      {error && <p className="submit-error" role="alert">{error}</p>}
      <button type="submit" disabled={pending}>{pending ? 'Сохраняем…' : 'Сменить пароль'}</button>
    </form>}
  </Frame>;
}

export function AccountPage() {
  const [person, setPerson] = useState<Identity | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [pending, setPending] = useState(false);
  const active = useRef<AbortController | null>(null);

  const verify = useCallback(() => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setPerson(null); setState('loading');
    void session(controller.signal).then(async (result) => {
      if (controller.signal.aborted) return;
      if (result.kind === 'unauthorized') { navigate('/login'); return; }
      if (result.kind === 'ok' && result.value.must_change_initial_password) { navigate('/change-password'); return; }
      if (result.kind !== 'ok') { setState('error'); return; }
      const me = await identity(controller.signal);
      if (controller.signal.aborted) return;
      if (me.kind === 'unauthorized') navigate('/login');
      else if (me.kind === 'password_change_required') navigate('/change-password');
      else if (me.kind === 'ok' && me.value.role === result.value.role) { setPerson(me.value); setState('ready'); }
      else setState('error');
    });
  }, []);

  useEffect(() => {
    verify();
    window.addEventListener('pageshow', verify);
    return () => { window.removeEventListener('pageshow', verify); active.current?.abort(); };
  }, [verify]);

  async function signOut() {
    if (pending) return;
    setPerson(null); setPending(true);
    const success = await logout();
    setPending(false);
    if (success) navigate('/login');
    else { setState('error'); verify(); }
  }

  return <Frame title="Аккаунт" intro="Сведения о текущем сеансе">
    {state === 'loading' && <p role="status">Проверяем сеанс…</p>}
    {state === 'error' && <p role="alert" className="submit-error">Не удалось проверить сеанс. Повторите попытку.</p>}
    {state === 'error' && <button type="button" onClick={verify}>Повторить проверку</button>}
    {state === 'ready' && person && <>
      <p>Учётная запись № {person.user_id}</p>
      <p>Роль: {person.role === 'patient' ? 'пациент' : person.role === 'doctor' ? 'врач' : 'администратор'}</p>
      {person.role !== 'patient' && <p>Клинические разделы появятся в следующих задачах. Демонстрация второго фактора не предоставляет доступ.</p>}
      {person.role === 'patient' && <a className="page-link" href="/consents">Подтвердить согласия</a>}
      {person.role === 'patient' && <a className="page-link" href="/policies">Мои полисы</a>}
      {person.role === 'admin' && <a className="page-link" href="/staff">Сотрудники</a>}
      {person.role === 'admin' && <a className="page-link" href="/admin/cards">Медицинские карты</a>}
      {person.role === 'admin' && <a className="page-link" href="/admin/lab-upload">Загрузка анализов</a>}
      <button type="button" disabled={pending} onClick={() => { void signOut(); }}>{pending ? 'Выходим…' : 'Выйти'}</button>
    </>}
  </Frame>;
}
