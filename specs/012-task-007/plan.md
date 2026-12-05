# TASK-007 Implementation Plan

> **For agentic workers:** выполнять шаги из [tasks.md](tasks.md) только после явного утверждения студентом и записи решения в `.ai-log/TASK-007.md`. Использовать проектные `implement-task`, `test-and-fix`, `policy-check`; независимое `code-review` выполняет другой агент.

**Goal:** парольный вход, ограниченный сеанс до смены начального пароля и необратимый для текущего токена выход.
**Architecture:** модуль «Доступ» проверяет Argon2id-хеш TASK-002 и выдаёт случайный cookie-токен; MySQL хранит лишь отпечаток, срок и отзыв. React показывает вход, обязательную смену и минимальный раздел по роли. Миграция `auth_session` линейно следует за TASK-051.
**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, MySQL 8.4, `pwdlib[argon2]` из TASK-002; React/TypeScript/Vite.
**Spec:** [spec.md](spec.md), [impact.md](impact.md), [контракт](contracts/auth.md), [основания](research.md).
**Status:** план утверждён студентом 2026-12-05; реализация после слияния TASK-002/051/003 с фактическим Alembic head `004_immutable_consent_form`.

## Global Constraints

- `Lab-2/` и 73 исходные карточки неизменны. Один backend/одна MySQL; браузер работает через API.
- Ветка обновлена от принятого `main` после TASK-002/051/003. Фактический порядок Alembic: TASK-051 `003_schedule_appointment` → TASK-003 `004_immutable_consent_form` → TASK-007 `005_auth_session` → TASK-052 `006`. Перенумерация не меняет утверждённую схему сеанса.
- Использовать хешер TASK-002, не заводить второй формат паролей. Сотрудников для интеграционных тестов создавать лишь синтетически в отдельной `*_test` БД: TASK-005/054 ещё не завершены.
- Не объявлять 2FA реализованной: Q03/ADR-005 фиксируют учебное отклонение от исходного п. 4.1.5. Права на конкретные данные — TASK-009.
- Локальный cookie действует только на loopback HTTP. Внешний режим требует HTTPS/`Secure`; TASK-055 обеспечивает развёртывание. Изменяющие auth-запросы проверяют `Origin` по явному `PUBLIC_ORIGIN`.
- Проверки: build → unit → integration → Ruff/typecheck → `policy-check` → независимое ревью → решение студента → merge.

## Review Focus

1. Неизвестный логин, неверный пароль и неактивный аккаунт возвращают одинаковый `401`, не создают сеанс и не раскрывают существование аккаунта.
2. Сотрудник до смены не проходит `/me`, включая прямой запрос без UI; смена отзывает прежний токен и делает старый пароль недействительным.
3. Logout отзывает текущий отпечаток в БД; сохранённый старый cookie и история браузера не возвращают доступ.
4. Сырой токен/пароль/хеш не появляются в БД не там, где требуется, ответах, URL, Web Storage или логах; cookie защищён и не кэшируется.
5. Чужой или отсутствующий `Origin`, истёкший/отозванный токен, отключение аккаунта после входа и сбой БД дают отказ без ложного успеха.

## File Map and Interfaces

| Путь | Ответственность |
|---|---|
| `backend/src/clinic_api/modules/access/models.py` | `AuthSession`: FK user, уникальный `token_hash`, срок, отзыв |
| `backend/alembic/versions/005_auth_session.py` | новая линейная ревизия после фактического head TASK-003 `004` |
| `backend/src/clinic_api/modules/access/sessions.py` | `issue_session(session,user_id,now)->(raw_token,AuthSession)`, `resolve_session(session,token,now)->UserAccount|None`, `revoke_session(...)`; криптостойкая генерация и SHA-256 отпечаток |
| `backend/src/clinic_api/modules/access/auth.py` | `require_session` и `require_full_session` для серверных маршрутов; повторная проверка активности/флага |
| `backend/src/clinic_api/modules/access/router.py`, `schemas.py`, `passwords.py` | login, session, me, change-initial-password, logout; единый хешер из TASK-002, общий отказ 401 |
| `backend/src/clinic_api/settings.py` | `PUBLIC_ORIGIN`, TTL 1800 секунд и политика `Secure` по окружению; производственный режим не разрешает `Secure=false` |
| `backend/tests/unit/test_auth.py`, `test_session_security.py` | ответы/хеш/валидация Origin/cookie/no-store, ограниченный сеанс |
| `backend/tests/integration/test_auth_mysql.py` | живая отдельная MySQL: токен/отзыв/срок/неактивность/смена/старый пароль и отсутствие секретов |
| `frontend/src/auth/{api.ts,AuthPages.tsx,navigation.ts}`, `frontend/src/App.tsx`, `styles.css` | безопасный UI и маршруты `/login`, `/change-password`, `/account`, клиент не читает cookie |
| `frontend/src/tests/{AuthPages.test.tsx,auth-api.test.ts}` | роли, ошибки, pending, browser back, cache-safe загрузка |
| `docker-compose.yml`, `.env.example`, `frontend/nginx.conf`, README, `docs/current/adr/ADR-006-server-sessions.md` | публичный origin, локальный режим cookie, no-store для защищённого UI, решение и ограничения |

## Execution

### 1. Утверждение и миграция

- [x] Записать явное утверждение этого плана и решений по таблице/TTL/Origin/cookie в журнал **до** кода. Обновить ветку от принятых TASK-002/051/003, сверить интерфейс хешера и Alembic head; фактическую цепочку миграций отразить до реализации.
- [x] Добавить metadata-тест таблицы `auth_session` и инварианта отсутствия сырого токена. Добавить модель и ревизию по цепочке `003_schedule_appointment` → `004_immutable_consent_form` → `005_auth_session`; повторить unit и `alembic heads/check` на отдельной БД. Создать рабочий ADR о серверном отзыве.

### 2. Проверка пароля и серверный сеанс

- [ ] Добавить красные тесты общего `401` для отсутствующего/неверного/неактивного аккаунта, cookie-флагов, no-store и `Origin`. Реализовать `POST /login` с хешером TASK-002, `issue_session` и фиксированным ответом; роль берётся только из БД.
- [ ] Добавить красные тесты истечения, отзыва и отключения аккаунта после входа. Реализовать `GET /session`, `GET /me`, `require_session`, `require_full_session`; restricted staff получает 403 на `/me`.
- [ ] Добавить красные тесты logout и смены начального пароля: старый токен/пароль перестают работать, новый работает; неверный текущий пароль не меняет запись. Реализовать атомарную смену хеша, снятие флага и отзыв прежнего токена, затем новый сеанс; `POST /logout` идемпотентно отзывает текущий.

### 3. Клиент и совместная проверка

- [ ] Добавить тесты `/login`, `/change-password`, `/account`: UI по ролям, отказ, loading, обязательная смена, выход и возврат через browser back без личных сведений. Реализовать формы и API fetch с `credentials:'same-origin'`, `Origin` выставляет браузер; токен в JS не читается.
- [ ] Настроить `PUBLIC_ORIGIN` в Compose из `CLIENT_PORT`, тестовый Vite origin в README, локальный cookie без Secure только на loopback; в HTTPS режим Secure обязателен. Для защищённого ответа и статической страницы входа/раздела исключить кэширование личного состояния. Проверить UI на 360/1280 px и реальный вход/выход через новый Compose-проект.

### 4. Проверки и приёмка

- [ ] Build backend+frontend → unit → живые интеграционные тесты на выделенной `*_test` MySQL/Compose → Ruff/typecheck → `policy-check`; записать команды, результаты и ограничения в журнал. Секреты/токены не печатать.
- [ ] Сделать содержательные коммиты `TASK-007`, получить независимое read-only ревью, предъявить существенные замечания студенту, исправить принятые и повторить проверки. После итоговой приёмки слить ветку в `main`; TASK-008 и TASK-052 могут опираться на принятый результат.

## Decisions for Student Approval

1. Сеанс хранится в MySQL как отпечаток случайного токена, срок 30 минут, отзыв на logout и при смене пароля; cookie `HttpOnly`, `SameSite=Strict`, `Secure` в HTTPS. Локальный loopback HTTP — учебный режим без `Secure`, не публичный запуск.
2. Все изменяющие auth-маршруты требуют точного совпадения `Origin` с `PUBLIC_ORIGIN`; отсутствие или чужой origin отклоняется. Браузер и API работают через один origin; настройки Compose/Vite будут отражены в README.
3. Из-за общей цепочки Alembic реализация TASK-007 идёт после принятых TASK-002, TASK-051 и TASK-003, ревизия `005_auth_session`; TASK-052 следует после неё с `006`. Это рабочая координация сверх прямых зависимостей исходной карточки. Исходная реальная 2FA остаётся невыполненной согласно Q03.
