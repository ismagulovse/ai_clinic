# TASK-003

## Использованный агент и модель

Codex desktop, отдельный субагент, GPT-6; план и реализация 2026-12-05. Независимый рецензент будет записан отдельно.

## Использованные навыки агента

Проектный `change-impact-analysis` и `writing-plans` для подготовки; `implement-task`, `test-and-fix`, `policy-check` для реализации. Независимый `code-review` выполняет другой агент.

## Инструмент и ссылки на спецификацию, план и задачи

Ветка `feature/TASK-003`; [спецификация](../specs/011-task-003/spec.md), [анализ влияния](../specs/011-task-003/impact.md), [план](../specs/011-task-003/plan.md), [задачи](../specs/011-task-003/tasks.md), [API](../specs/011-task-003/contracts/consent-documents-api.md), [проверка](../specs/011-task-003/quickstart.md).

## Исходная задача

[TASK-003](../Lab-3/Задачи/TASK-003.md): показать три действующих учебных акта с отдельными флажками, сохранив прежнюю редакцию при публикации новой. Не записывать факт согласия (TASK-004).

## Прочитанный контекст

TASK-003, ТЗ таблица 1/таблица 8 п. 1.2, Q01, `Lab-2/architecture.md`, `data-model.md`, `policies.md`, ADR-001/002/003, рабочая `docs/current/data-model.md`, конституция, frontend/backend/Compose и схема `consent_form` TASK-050. TASK-002 принята и слита в `main` (`0eab992`); ветка TASK-003 обновлена merge `5784092`. После реализации ветка повторно обновлена от `main` с принятой TASK-051 (`4177f44`) merge `6c0f356`. Схема расписания TASK-051 не меняет `consent_form`; повторные тесты и отдельный Compose прошли. Существенного расхождения с утверждённым планом нет.

## План агента

Читать [plan.md](../specs/011-task-003/plan.md): три текстовых ресурса с SHA-256 ссылками, идемпотентный seed, публичный read-only API текущих/старых редакций и React-экран с тремя локальными флажками. План содержит решения о дате клиники, неоднозначных версиях и сохранении старого ID без нового FK.

## Решение студента по плану

Студент 2026-12-05 ответил «Утверждаю план TASK-003 (рекомендуется)» на явный вопрос о трёх учебных актах, неизменяемых SHA-256 текстах, публичном read-only API, отдельных флажках, сохранении старого ID и выборе текущей версии по дате клиники. Решение записано коммитом `0645188` до изменения реализации. Сверка после TASK-002 проведена перед кодом.

## Изменённые файлы

`backend/Dockerfile`, `backend/README.md`, `backend/src/clinic_api/seed.py`, `backend/src/clinic_api/modules/access/router.py`, новая папка `backend/src/clinic_api/modules/access/consents/` с манифестом, сервисом, router, seed и четырьмя учебными ресурсами, unit/integration тесты. После ревью добавлена миграция `backend/alembic/versions/004_immutable_consent_form.py`, обновлены тесты прежних миграций TASK-050/051, `docker-compose.yml` и `docs/current/data-model.md`. `frontend/src/App.tsx`, `config.ts`, `styles.css`, `registration/RegistrationPage.tsx`, новая папка `consents/`, два теста и `frontend/README.md`; `.gitattributes`, `specs/011-task-003/`, этот журнал. Правило `.gitattributes` ограничено только `backend/src/clinic_api/modules/access/consents/texts/*.txt -text`: без него Git на Windows меняет LF на CRLF и нарушает SHA-256 ссылку на immutable текст. `backend/pyproject.toml` менять не понадобилось: wheel уже содержит ресурсы. `Lab-2/` и `Lab-3/Задачи/` не изменены (`git diff --name-only main...HEAD -- Lab-2 Lab-3/Задачи` пуст).

## Результаты сборки и тестов

Порядок после обновления от TASK-051: build → unit → integration/live Compose → static → policy-check.

- Build: `npm run build` — успешно; `uv build --wheel` — успешно, в wheel все четыре SHA-256 ресурса.
- Unit: `uv run pytest -m 'not integration' -q` — 32 passed; `npm test -- --run` — 46 passed, включая отклонение трёх актов с повторяющимися ID.
- Integration: отдельная пустая `clinic_task003_test` MySQL, отличная от обычного `DATABASE_URL`. Четыре suite запускались последовательно из-за самостоятельных empty-DB fixtures: TASK-050 1 passed, TASK-051 1 passed, TASK-002 5 passed, TASK-003 4 passed; всего 11. Новый тест подтверждает отказ MySQL `UPDATE document_ref` на другой **валидный** digest и `DELETE`, при этом INSERT версии v2 с будущей датой работает и старый ID/текст сохраняются. Начальная попытка миграции 004 получила MySQL 1419 при включённом binary log; после установки `log_bin_trust_function_creators=1` на выделенном тестовом контейнере все проверки прошли. Общий запуск всех suite одним pytest некорректен из-за отдельных требований пустой БД и прежних тестов с плавающим `head`; эти два теста закреплены за собственными ревизиями 002/003 и повторены зелёными.
- Live Compose: отдельный проект `clinic_task003_compose`, порт клиента `127.0.0.1:18003` (main Compose 18052/старый 8080 не затронут). После пересборки `docker compose ... up --build -d --wait` — db/backend/client healthy, Alembic `004_immutable_consent_form` + seed. В БД два триггера consent_form. Через клиентский порт `GET /api/health` — API/DB ok; `GET /api/access/consent-documents` — ровно три номера `123/2021,456/2022,789/2023`, полные тексты; `GET /api/access/consent-documents/{id}` — тот же текст; `/consents` — HTTP 200. Никаких реальных данных.
- Static: `uv run ruff check .` — успешно после исправления форматирования; `npm run typecheck` — успешно после уточнения типа тестового fixture.
- Визуальная проверка headless Edge через DevTools Emulation.setDeviceMetricsOverride и полный screenshot после загрузки API: 360 px — `scrollWidth=345 <= innerWidth=360`, высота 2593; 1280 px — `scrollWidth=1265 <= innerWidth=1280`, высота 1408. Оба снимка осмотрены: нет обрезки или горизонтального переполнения, все три текста (451/430/427 символов), заголовка и пустые checkbox видны, «Продолжить» disabled. Проверка повторена после исправления P2 с тем же результатом. Временный CDP-скрипт удалён из worktree.

`policy-check` после ревью: правило 1/ADR-001 — выполнено, запись `consent_form` и API только в модуле «Доступ»; правило 2 — выполнено для браузерного API, MySQL URL только в серверном окружении, локальный Compose использует HTTP на loopback (HTTPS для будущего стенда не проверено); правило 3 — выполнено, `contracts/consent-documents-api.md` совпадает с router/client; правило 4 — применимость ограничена: публичные учебные тексты не содержат персональных данных, `patient_consent` не читается и не пишется, защищённые операции не добавлены; правило 7 — выполнено: миграция 004 после 003, рабочая модель обновлена, тесты отказа UPDATE/DELETE и INSERT новой версии прошли; правило 12 — тип приложения/СУБД/границы модулей не менялись; правило 13 — выполнено, запросы SQLAlchemy параметризованы, SQL миграции константный. Правила 5–6, 8–11, 14–16 не относятся к этому read-only экрану/seed; 2FA, бронирование, импорт, SMS, страховщик, бэкапы и архив не затронуты. Секреты вне Git в `.env`, ответы ошибок фиксированы, тесты используют только вымышленные данные. Рабочий HTTPS не проверен на учебном локальном стенде.

## Замечания независимого рецензента

Другой агент выявил два P2: клиент принимал три акта с повторяющимся `id`, связывая checkbox; прежний `consent_form_id` мог вернуть иной уже упакованный текст, если `document_ref` изменить напрямую на другой валидный digest.

## Принятые и отклонённые замечания

Студент 2026-12-05 принял оба замечания. Исправлены клиентская проверка различных ID и миграция 004 с триггерами запрета UPDATE/DELETE опубликованных строк. Новые версии по-прежнему вставляются. Другой агент повторно проверил коммит `f77a618`: PASS, новых P1/P2 нет; собственный live MySQL/browser прогон рецензент не повторял, проверил код, тесты и журнал.

## Итоговый результат

Студент 2026-12-05 принял TASK-003 и разрешил слияние. Ветка `feature/TASK-003` слита fast-forward в `main` (`f77a618`). Общий Compose пересобран: db/backend/client healthy, Alembic `004_immutable_consent_form (head)`, `/api/health` и `/consents` ответили 200, публичный API вернул три действующие редакции. Три учебных текста и read-only API, защита старого ID и текста на уровне MySQL, экран с тремя локальными пустыми флажками и блокировкой при ошибке готовы.
