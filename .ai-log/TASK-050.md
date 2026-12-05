# TASK-050

## Использованный агент и модель

Codex desktop, субагент подготовки плана и реализации; модель GPT-6.

## Использованные навыки агента

`change-impact-analysis` и `writing-plans` при подготовке, затем project-local `implement-task`, `test-and-fix`, `policy-check` и рабочий процесс Spec Kit. Независимый `code-review` ещё предстоит отдельному агенту. `.specify/extensions.yml` отсутствует, дополнительных hooks нет. Проверка предпосылок Spec Kit с `SPECIFY_FEATURE_DIRECTORY=specs/006-task-050` вернула ожидаемый каталог и документы; без этой переменной скрипт не находил каталог из-за имени ветки.

## Инструмент и ссылки на спецификацию, план и задачи

Ветка `feature/TASK-050`; [спецификация](../specs/006-task-050/spec.md), [анализ влияния](../specs/006-task-050/impact.md), [план](../specs/006-task-050/plan.md), [исполнимые задачи](../specs/006-task-050/tasks.md), [схема](../specs/006-task-050/data-model.md), [проверка](../specs/006-task-050/quickstart.md).

## Исходная задача

[TASK-050](../Lab-3/Задачи/TASK-050.md): миграции общих пользователей, профилей, полисов, согласий и услуг после TASK-049. Требования ТЗ пп. 4.1.8 и 4.3.1, таблицы 9–11.

## Прочитанный контекст

Исходная карточка, `Lab-2/ТЗ.docx` (п. 4.3.1), `Lab-2/data-model.md`, DBML-снимки, `Lab-2/architecture.md`, `Lab-2/policies.md`, ADR-001/002, Q02/Q09 в `Lab-2/planning/decisions.md`, рабочие `docs/current/data-model.md` и DBML, конституция, TASK-049 backend/Alembic/Docker, `planning/scenarios.md`. Также сверен контракт соседней TASK-001 `specs/005-task-001/contracts/registration-api.md` из её отдельной ветки: login/password/full_name/birth_date/phone/email и строковый `patient_number` совместимы со схемой; серверный endpoint остаётся за TASK-002. На старте не было ревизий Alembic и моделей предметных таблиц. Снимки прошлых работ не менялись.

## План агента

[plan.md](../specs/006-task-050/plan.md): модели и две ревизии, интеграционные тесты на отдельной MySQL, runtime upgrade до запуска backend, синхронизация рабочей ER-модели. Предлагается размещение служебных полей без дублирования ФИО врача: `doctor.position`, новый `admin_profile`, `user_account.must_change_initial_password`.

## Решение студента по плану

Студент 2026-12-05 явно ответил «Утверждаю план и схему TASK-050 (рекомендуется)». Утверждены `doctor.full_name`/`position`, `admin_profile.full_name`/`position`, `user_account.must_change_initial_password`, две ревизии и запуск Alembic перед Uvicorn. Решение записано отдельным коммитом до первого изменения файлов реализации.

## Изменённые файлы

До утверждения плана менялись только `specs/006-task-050/` и этот журнал. После отдельного коммита решения студента добавлены `backend/src/clinic_api/models.py`, модели в `modules/access/` и `modules/scheduling/`, две ревизии `backend/alembic/versions/`, два теста `backend/tests/`; обновлены `backend/alembic/env.py`, `alembic.ini`, `Dockerfile`, оба README, `docs/current/data-model.md`, три рабочие DBML и документы Spec Kit. Код `frontend/`, исходные `Lab-2/` и `Lab-3/Задачи/` не менялись.

## Результаты сборки и тестов

Проверки 2026-12-05 на Python 3.12.16, MySQL 8.4.13 и Docker Compose v2.40.2. Для TASK-050 создан отдельный контейнер MySQL `clinic-task050-integration` на `127.0.0.1:13350`, БД `clinic_task050_test`; для Compose — отдельный проект `clinic_task050_compose`, собственный том и клиентский порт `127.0.0.1:18050`. Локальные случайные реквизиты хранятся только в игнорируемых `.env`/`.env.task050-integration`, значения не записаны в Git и журнал. Сервис TASK-049 на 8080 не затронут.

| Порядок | Команда/проверка | Результат |
|---|---|
| Подготовка | `uv sync --locked --all-groups` | exit 0, 32 зависимости из lockfile; unit-тест metadata до моделей завершился ожидаемой ошибкой `ModuleNotFoundError` |
| Сборка | `docker build --quiet --target runtime -t clinic-task050-runtime .` из `backend/` | exit 0; ранее `docker compose up --build -d --wait` также собрал backend и client и поднял три healthy-сервиса |
| Модульные | `uv run pytest -m 'not integration' -q` | 9 passed, 3 deselected; 2 предупреждения сторонних зависимостей |
| Интеграционные | `TASK050_DEDICATED_TEST_DB=1 uv run pytest -m 'integration and not integration_down' -q` с отдельными `DATABASE_URL` и `TEST_DATABASE_URL` | 2 passed: миграция A → безличные связанные строки → B, ограничения UNIQUE/FK/CHECK, ведущие нули, повтор head без дублей; прежний тест доступной MySQL тоже прошёл |
| Интеграционные, отказ | Остановлен **тот же отдельный** MySQL-контейнер; `uv run pytest -m integration_down -q` с прежним URL | 1 passed; контейнер после этого запущен обратно |
| Compose | `docker compose config --quiet`, `up --build -d --wait`, `exec -T backend alembic current`, `exec -T backend alembic check` | exit 0; 3 healthy, версия `002_doctor_service (head)`, drift не найден, HTTP 200 `api=ok/database=ok` |
| Сохранность | Безличный `service.code=TASK050_MARKER`, затем `docker compose down` / `up -d --wait` без удаления тома | маркер остался ровно в одной строке, Alembic снова показал тот же head |
| Сбой запуска | Runtime-образ в отдельном `docker run --network none` с вымышленным недоступным URL | exit 1 из-за соединения MySQL; строка `Uvicorn running` отсутствует |
| Статический анализ | `uv run ruff check .`; `uv run ruff format --check` по восьми изменённым Python-файлам | PASS; общий `ruff format --check .` нашёл три ранее неформатированных unit-теста TASK-049, не затронутых этой задачей |
| Git | `git diff main...HEAD --check`; diff путей `Lab-2/`, `Lab-3/Задачи/`, `frontend/`; `git ls-files` для `.env` | PASS: запрещённых изменений и локальных env-файлов в Git нет |

Первоначальный Ruff нашёл только формат новых файлов; они отформатированы, повторный `ruff check` прошёл. Первая команда вставки тестового маркера ошиблась из-за использования контекстного менеджера как соединения; команда исправлена и маркер проверен после рестарта. Полный набор проверок финально выполнен в порядке сборка → unit → integration → static → policy-check.

### Policy-check

| Правило | Статус и доказательство |
|---|---|
| Конституция III, отдельная ветка и утверждение плана | **выполнено**: `feature/TASK-050`, решение студента в коммите `5ee4679` раньше кода `634b2aa` |
| Правило 1, ADR-001, шесть модулей и владельцы | **выполнено**: модели только в `modules/access` и `modules/scheduling`, один `Base`, таблица владельцев в `docs/current/data-model.md`, новых серверных процессов нет |
| Правило 2, ADR-002, данные и секреты | **выполнено**: MySQL доступна backend внутри Compose, у БД нет host port; клиент не менялся; `.env` игнорируется, в Git только примеры без настоящих секретов |
| Правило 7, миграции/ER/ограничения | **выполнено**: `001_common_core` и `002_doctor_service`, три обновлённые рабочие DBML, живая проверка UNIQUE/FK/CHECK, сохранности строк и повторного head; `alembic check` не нашёл drift |
| Правило 13, параметры SQL | **выполнено**: вставки и запросы теста используют `text()` с bind-параметрами или SQLAlchemy Core; пользовательского ввода в SQL нет |
| Доступ/роли, правило 4 | **не проверено в этой задаче**: схема ограничивает значения роли, но авторизация и соответствие роли профильной строке реализуются TASK-002/005/006/009; бизнес-endpoint не добавлен |
| Правила 3, 5–6, 8–11, 14–16 | **не применимо к текущему diff**: контракт API, бронирование, импорт, отправка, резервирование и действующая 2FA не менялись; их выполнение не заявляется |

Итог policy-check: применимые ограничения выполнены; открытого нарушения в объёме TASK-050 нет. Непроверенную авторизацию не объявлять готовой.

## Замечания независимого рецензента

Независимое read-only ревью реализации ожидается после коммита проверки; разработчик его не выполняет.

## Принятые и отклонённые замечания

Решений по замечаниям нет.

## Итоговый результат

Миграции, модели, документация и проверки реализованы в ветке TASK-050. Семь критериев исходной карточки подтверждены безличными тестами на отдельной MySQL и Compose; независимое ревью и приёмка студента ещё открыты, поэтому исходная карточка не объявлена завершённой и в `main` не слита.
