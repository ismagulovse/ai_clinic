# HTTP и данные сеанса TASK-007

Все вызовы клиента идут same-origin через `/api/access/`. Изменяющие запросы требуют `Origin`, точно равный серверному `PUBLIC_ORIGIN`; для локального Compose он формируется из `CLIENT_PORT`. Пароли и токен не входят в URL и JSON-ответ. Cookie `clinic_session=<random>` выдаётся только `Set-Cookie` и отправляется браузером автоматически; в БД находится только SHA-256 отпечаток. Ответы ниже имеют `Cache-Control: no-store`.

| Операция | Успех | Отказ |
|---|---|---|
| `POST /login` `{login,password}` | `200 {role,next_step:'account'|'change_password'}` + новый cookie | `401 {error:{code:'invalid_credentials',message:'Неверный логин или пароль'}}` одинаково для неверной пары/неизвестного/неактивного; без сеанса |
| `GET /session` | `200 {role,must_change_initial_password}` для действующего, в том числе ограниченного сеанса | `401 session_required` |
| `GET /me` | `200 {user_id,role}` для действующего полного сеанса; никаких медицинских полей | `401 session_required`, `403 password_change_required` для ограниченного |
| `POST /change-initial-password` `{current_password,new_password}` | `204` + новый cookie после успешной транзакции | `400 invalid_password_change`, `401 session_required`; старый токен остаётся отозванным только после успешной смены |
| `POST /logout` | `204` + удаление cookie; текущий токен отозван в БД | Идемпотентный `204` без cookie также допустим; чужой Origin отклоняется |

Срок сеанса: 30 минут от создания, без автоматического продления. Сервер проверяет срок, `revoked_at`, `user_account.is_active` и флаг смены при каждом обращении. На смене пароля прежний токен отзывается и выдаётся новый. Один logout отзывает текущий сеанс; остальные сессии пользователя не объявляются отозванными. Для остальных модулей `require_full_session` возвращает проверенный `user_id/role` и не выполняет предметную авторизацию TASK-009.

Cookie: `HttpOnly; SameSite=Strict; Path=/`, без `Domain`; в HTTPS `Secure=true`. Локальный `127.0.0.1` HTTP для демонстрации имеет `Secure=false` и не публикуется наружу. В production-конфигурации запрещено отключать `Secure`; настоящий HTTPS предоставит TASK-055. Никакой токен не помещается в Web Storage. На `pageshow` после browser back UI повторно запрашивает `/session` и `/me`, а личное содержимое по умолчанию скрыто до подтверждения.

В `auth_session`: `session_id BIGINT PK`, `user_id BIGINT FK RESTRICT`, `token_hash CHAR(64) UNIQUE NOT NULL`, `created_at DATETIME NOT NULL`, `expires_at DATETIME NOT NULL`, `revoked_at DATETIME NULL`; `CHECK expires_at > created_at`. Токен создаётся `secrets.token_urlsafe(32)`, отпечаток считается `sha256(token)`; оба действия выполняет сервер. Цепочка миграций: TASK-051 `003_schedule_appointment` → TASK-003 `004_immutable_consent_form` → TASK-007 `005_auth_session`, без второго Alembic head. TASK-052 затем планирует свою ревизию от `005`.
