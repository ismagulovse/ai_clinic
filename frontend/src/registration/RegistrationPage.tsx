import { useEffect, useRef, useState, type FormEvent } from 'react';
import { submitRegistration } from './api';
import type { RegistrationErrors, RegistrationResult, RegistrationValues } from './types';
import { toPayload, validateRegistration } from './validate';

const initialValues: RegistrationValues = {
  login: '', password: '', confirm_password: '', full_name: '', birth_date: '', phone: '', email: '',
};

const errorMessage: Record<Extract<RegistrationResult, { kind: 'error' }>['reason'], string> = {
  login_taken: 'Логин уже занят. Выберите другой.',
  invalid_registration: 'Проверьте данные формы и попробуйте ещё раз.',
  unavailable: 'Не удалось создать профиль. Попробуйте позже.',
};

function localToday(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

export function RegistrationPage() {
  const [values, setValues] = useState<RegistrationValues>(initialValues);
  const [errors, setErrors] = useState<RegistrationErrors>({});
  const [pending, setPending] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [patientNumber, setPatientNumber] = useState<string | null>(null);
  const requestId = useRef(0);
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => {
    ++requestId.current;
    active.current?.abort();
  }, []);

  function change(field: keyof RegistrationValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setServerError(null);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const found = validateRegistration(values, localToday());
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    const id = ++requestId.current;
    setPending(true);
    setServerError(null);
    void submitRegistration(toPayload(values), controller.signal)
      .then((result) => {
        if (requestId.current !== id) return;
        if (result.kind === 'created') {
          setPatientNumber(result.patientNumber);
          setValues((current) => ({ ...current, password: '', confirm_password: '' }));
        } else {
          setServerError(errorMessage[result.reason]);
          setValues((current) => ({ ...current, password: '', confirm_password: '' }));
        }
      })
      .catch(() => {
        if (requestId.current !== id) return;
        setServerError(errorMessage.unavailable);
        setValues((current) => ({ ...current, password: '', confirm_password: '' }));
      })
      .finally(() => {
        if (requestId.current === id) setPending(false);
      });
  }

  if (patientNumber !== null) {
    return (
      <main className="page">
        <section className="card registration-card" aria-labelledby="page-title">
          <p className="eyebrow">АС «Клиника»</p>
          <h1 id="page-title">Профиль создан</h1>
          <p>Номер пациента: {patientNumber}</p>
          <p>Следующий шаг — согласия. До их подтверждения запись на приём недоступна.</p>
        </section>
      </main>
    );
  }

  return (
    <main className="page">
      <section className="card registration-card" aria-labelledby="page-title">
        <p className="eyebrow">АС «Клиника»</p>
        <h1 id="page-title">Регистрация пациента</h1>
        <p className="intro">Введите данные для создания профиля</p>
        <form noValidate onSubmit={submit}>
          <div className="form-field">
            <label htmlFor="login">Логин</label>
            <input id="login" name="login" autoComplete="username" required value={values.login} onChange={(event) => change('login', event.target.value)} aria-invalid={Boolean(errors.login)} aria-describedby={errors.login ? 'login-error' : undefined} />
            {errors.login && <p className="field-error" id="login-error">{errors.login}</p>}
          </div>
          <div className="form-field">
            <label htmlFor="password">Пароль</label>
            <input id="password" name="password" type="password" autoComplete="new-password" required value={values.password} onChange={(event) => change('password', event.target.value)} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? 'password-error' : undefined} />
            {errors.password && <p className="field-error" id="password-error">{errors.password}</p>}
          </div>
          <div className="form-field">
            <label htmlFor="confirm-password">Повторите пароль</label>
            <input id="confirm-password" name="confirm_password" type="password" autoComplete="new-password" required value={values.confirm_password} onChange={(event) => change('confirm_password', event.target.value)} aria-invalid={Boolean(errors.confirm_password)} aria-describedby={errors.confirm_password ? 'confirm-password-error' : undefined} />
            {errors.confirm_password && <p className="field-error" id="confirm-password-error">{errors.confirm_password}</p>}
          </div>
          <div className="form-field">
            <label htmlFor="full-name">ФИО</label>
            <input id="full-name" name="full_name" autoComplete="name" required value={values.full_name} onChange={(event) => change('full_name', event.target.value)} aria-invalid={Boolean(errors.full_name)} aria-describedby={errors.full_name ? 'full-name-error' : undefined} />
            {errors.full_name && <p className="field-error" id="full-name-error">{errors.full_name}</p>}
          </div>
          <div className="form-field">
            <label htmlFor="birth-date">Дата рождения</label>
            <input id="birth-date" name="birth_date" type="date" max={localToday()} required value={values.birth_date} onChange={(event) => change('birth_date', event.target.value)} aria-invalid={Boolean(errors.birth_date)} aria-describedby={errors.birth_date ? 'birth-date-error' : undefined} />
            {errors.birth_date && <p className="field-error" id="birth-date-error">{errors.birth_date}</p>}
          </div>
          <div className="form-field">
            <label htmlFor="phone">Телефон</label>
            <input id="phone" name="phone" type="tel" autoComplete="tel" value={values.phone} onChange={(event) => change('phone', event.target.value)} aria-invalid={Boolean(errors.phone)} aria-describedby={errors.phone ? 'phone-error' : 'phone-hint'} />
            {errors.phone && <p className="field-error" id="phone-error">{errors.phone}</p>}
            {!values.phone.trim() && <p className="field-hint" id="phone-hint">Без телефона SMS недоступны</p>}
          </div>
          <div className="form-field">
            <label htmlFor="email">Электронная почта</label>
            <input id="email" name="email" type="email" autoComplete="email" value={values.email} onChange={(event) => change('email', event.target.value)} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? 'email-error' : undefined} />
            {errors.email && <p className="field-error" id="email-error">{errors.email}</p>}
          </div>
          {serverError && <p className="submit-error" role="alert">{serverError}</p>}
          <button type="submit" disabled={pending}>{pending ? 'Создаём профиль…' : 'Создать профиль'}</button>
        </form>
      </section>
    </main>
  );
}
