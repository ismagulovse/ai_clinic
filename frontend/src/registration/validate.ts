import type { RegistrationErrors, RegistrationPayload, RegistrationValues } from './types';

const phonePattern = /^\+?\d{7,15}$/;
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function normalizedPhone(value: string): string {
  return value.trim().replace(/[\s()-]/g, '');
}

function validDate(value: string, today: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value > today) return false;
  const [year, month, day] = value.split('-').map(Number);
  if (year < 100) return false;
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.toISOString().slice(0, 10) === value;
}

export function validateRegistration(values: RegistrationValues, today: string): RegistrationErrors {
  const errors: RegistrationErrors = {};
  if (!values.login.trim()) errors.login = 'Укажите логин';
  if (!values.password) errors.password = 'Укажите пароль';
  if (!values.full_name.trim()) errors.full_name = 'Укажите ФИО';
  if (!values.birth_date) errors.birth_date = 'Укажите дату рождения';
  else if (!validDate(values.birth_date, today)) errors.birth_date = 'Укажите корректную дату рождения не позже сегодняшнего дня';
  if (values.confirm_password !== values.password) errors.confirm_password = 'Пароли не совпадают';

  const phoneProvided = Boolean(values.phone.trim());
  const phone = normalizedPhone(values.phone);
  const email = values.email.trim();
  if (!phoneProvided && !email) {
    errors.phone = 'Укажите телефон или электронную почту';
    errors.email = 'Укажите телефон или электронную почту';
  } else {
    if (phoneProvided && !phonePattern.test(phone)) errors.phone = 'Проверьте формат телефона';
    if (email && !emailPattern.test(email)) errors.email = 'Проверьте формат электронной почты';
  }
  return errors;
}

export function toPayload(values: RegistrationValues): RegistrationPayload {
  return {
    login: values.login.trim(),
    password: values.password,
    full_name: values.full_name.trim(),
    birth_date: values.birth_date,
    phone: normalizedPhone(values.phone) || null,
    email: values.email.trim() || null,
  };
}
