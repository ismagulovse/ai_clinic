# TASK-049-DOCKER

## Использованный агент и модель

Codex desktop, отдельный субагент, модель GPT-6: анализ и Spec Kit. Docker scaffold реализован Codex CLI v0.174.0, модель `gpt-6-sol`, 2026-12-05.

## Использованные навыки агента

`change-impact-analysis` и рабочий процесс Spec Kit для подготовки. В сеансе scaffold прочитаны и применены `implement-task` и `test-and-fix`. `policy-check` выполнен после совместных проверок; независимый `code-review` проводится перед приёмкой.

## Инструмент и ссылки на спецификацию, план и задачи

Отдельная ветка `feature/TASK-049-DOCKER`; [спецификация](../specs/004-task-049-docker/spec.md), [анализ влияния](../specs/004-task-049-docker/impact.md), [план](../specs/004-task-049-docker/plan.md), [задачи](../specs/004-task-049-docker/tasks.md), [проверка](../specs/004-task-049-docker/quickstart.md).

## Исходная задача

Подзадача [TASK-049-DOCKER](../Lab-3/Задачи/TASK-049-DOCKER.md) закрывает часть исходной [TASK-049](../Lab-3/Задачи/TASK-049.md): единый локальный запуск. Зависит от TASK-049-BE и TASK-049-FE, а для будущей TASK-055 оставляет HTTPS и эксплуатационное развёртывание.

## Прочитанный контекст

Исходные карточки TASK-049/BE/FE/DOCKER, `Lab-2/architecture.md`, `Lab-2/policies.md`, `Lab-2/planning/decisions.md`, рабочие архитектура/правила и ADR-001–003, стек, конституция, контракт `/api/health` и план BE из основного worktree. На момент подготовки backend/frontend ещё не были слиты в этот worktree. Затем BE принята студентом и получена из `main` коммитом слияния `ea70a96`; FE-код получен из локальной ветки `feature/TASK-049-FE` на `a2a212b` до завершения независимого FE-ревью. `main` и чужие worktree не менялись.

## План агента

[plan.md](../specs/004-task-049-docker/plan.md): после принятых BE/FE и подтверждения плана создать три сервиса Compose, внутреннюю MySQL с томом, сборочные образы клиента/сервера и прокси, затем проверить запуск, отказ БД и сохранность данных.

## Решение студента по плану

Студент явно подтвердил конкретный план TASK-049-DOCKER ответом «Утверждаю план Docker» 2026-12-05. Решение получено после коммита плана `0234f61` и записано до первого изменения `docker-compose.yml`, Dockerfile и `.dockerignore`. Исходные работы не меняются. Подготовка независимых Docker-файлов может идти до слияния BE/FE; сборка и совместный запуск проверяются после появления зависимых файлов.

## Изменённые файлы

Добавлены корневые `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/Dockerfile`, `backend/.dockerignore`, `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`. Обновлены корневой `README.md`, этот журнал и `specs/004-task-049-docker/tasks.md`. `Lab-2/` и `Lab-3/Задачи/` не менялись; другие worktree только читались.

## Результаты сборки и тестов

Предыдущая подготовка: проверены 36 локальных ссылок новых Markdown-файлов — все существуют.

Проверки scaffold 2026-12-05:

- Сверка с защитой интеграционных тестов BE выявила, что пример `MYSQL_DATABASE=clinic_demo` не оканчивался на `_test`. Исправлены `.env.example` и пример SQL в корневом `README.md`: используется `clinic_demo_test`; правило для локального имени БД пояснено в README. Проверка конфигурации Compose повторена после правки.

- `docker compose --env-file .env.example config --quiet` — exit 0, без вывода подставленных значений. Использованы только учебные заполнители; действующий `.env` не создавался.
- Проверка обязательного значения: при пустом `MYSQL_PASSWORD` та же команда завершилась exit 1 с сообщением `Set MYSQL_PASSWORD in .env`; после проверки временная переменная окружения удалена.
- Структурный просмотр JSON-конфигурации (без печати переменных окружения) — ровно `backend`, `client`, `db`; `mysql:8.4.13`; один порт клиента на `127.0.0.1:8080`; у backend и db поля `ports` отсутствуют; `clinic_mysql_data` подключён к `/var/lib/mysql`.
- `git check-ignore .env backend/.env frontend/.env` — все три локальных файла игнорируются. `.env.example` не игнорируется.
- `git diff --check` — exit 0; `git diff --name-only -- Lab-2 'Lab-3/Задачи'` — пусто.
- При просмотре Dockerfile обнаружен риск editable-установки Python-пакета: runtime-контейнер не копирует исходный `src/`. Финальная сборка backend использует `uv sync --locked --no-dev --no-editable`, чтобы пакет находился внутри `.venv` без ссылки на путь сборщика. Параметр подтверждён `uv sync --help`; сам образ ещё не собран.

До слияния BE/FE сборка и совместный запуск не выполнялись; после слияния BE проведены отдельные проверки backend ниже. Push и слияние Docker-ветки в `main` не выполнялись.

После слияния BE из `main` (2026-12-05) выполнены:

- `docker build --target test -t clinic-backend-test ./backend` — exit 0.
- `docker run --rm clinic-backend-test` — 7 модульных тестов прошли, 2 интеграционных ожидаемо исключены; 2 предупреждения из зависимостей.
- `docker build --target runtime -t clinic-backend-runtime ./backend` — exit 0.
- Импорт `clinic_api.main` в runtime-образе с учебным `DATABASE_URL` — exit 0; первая попытка без переменной дала ожидаемую ошибку обязательной настройки. Соединение с БД этой проверкой не устанавливалось.
- `docker run --rm clinic-backend-test ruff check .` — exit 0.
- `docker compose --env-file .env.example config --quiet` — exit 0.

На этом промежуточном этапе T004 была выполнена; совместный запуск ожидал FE-код.

Совместная проверка с локальным FE-кодом `a2a212b` (2026-12-05):

- Создан локальный игнорируемый `.env` с новыми случайными учебными паролями; значения в Git и журнал не записывались. `docker compose config --quiet` — exit 0.
- `docker compose up --build -d --wait` — exit 0, клиент, backend и MySQL стали healthy. Страница через `127.0.0.1:8080` вернула HTTP 200; проксированный `/api/health` вернул HTTP 200 и `{"api":"ok","database":"ok"}`.
- После `docker compose stop db` тот же API вернул HTTP 503 и `{"api":"ok","database":"unavailable"}`. В работающей странице Edge отображалось «Сервер отвечает, база данных недоступна». После `docker compose start db` и `docker compose up -d --wait` API снова вернул HTTP 200.
- У db и backend нет опубликованных портов в Compose-конфигурации и `docker compose ps`; клиент имеет единственный порт `127.0.0.1:8080`. В скомпилированных клиентских файлах не найдены строки `DATABASE_URL` и `mysql+pymysql`.
- Безличный маркер `docker_marker.id=1` создан в `clinic_demo_test`, прочитан после обычных `docker compose down` и `docker compose up -d --wait`. Именованный том сохранился; `down --volumes` не выполнялся.
- `docker build --target test -t clinic-client-test ./frontend` — exit 0; `docker run --rm clinic-client-test` — 15 тестов прошли; `docker run --rm clinic-client-test npm run typecheck` — exit 0.
- В том же локальном Compose-томе создана отдельная пустая `clinic_integration_test`: BE требует для `TEST_DATABASE_URL` другую БД, даже если обычная `MYSQL_DATABASE` уже оканчивается на `_test`. В backend test-образе на внутренней сети Compose прошёл один интеграционный тест доступной MySQL; после остановки той же MySQL прошёл один тест отказа. БД возвращена, все три сервиса healthy. Учебные реквизиты в вывод не помещались.

На этом этапе FE-ревью ещё шло. Принятое замечание по dev proxy потребовало обновления Docker-ветки и повторной проверки.

После принятого исправления FE (`6df4c15`) ветка обновлена локальным слиянием. Повторная проверка 2026-12-05:

- `docker compose config --quiet` и `docker compose up --build -d --wait` — exit 0; backend, client, db healthy.
- Через клиентский `/api/health` получены HTTP 200/`{"api":"ok","database":"ok"}` и, после `docker compose stop db`, HTTP 503/`{"api":"ok","database":"unavailable"}`. После возврата БД все три сервиса снова healthy.
- После повторных `docker compose down`/`up -d --wait` без удаления тома `SELECT id FROM docker_marker` снова вернул `1`.
- Клиентская тестовая стадия пересобрана; 15 тестов и `npm run typecheck` прошли. FE-правка затронула dev proxy, а не собранный Nginx-клиент; повторный runtime-образ также успешно собран.

Повторное независимое FE-ревью дало PASS; студент принял TASK-049-FE. После слияния FE в `main` Docker-ветка обновлена merge-коммитом `06b85fe` от `main` (`a1febec`); код BE/FE и lockfile соответствуют принятым веткам, контракт `/api/health` и команды запуска совпадают с планом. Предыдущие совместные проверки уже выполнены на том же исправленном FE-коде. T001/T011 завершены.

`policy-check` 2026-12-05: один процесс FastAPI с шестью модулями (`access`, `scheduling`, `medical_records`, `notifications`, `reporting`, `imports`), одна MySQL; в Compose опубликован лишь клиентский порт на `127.0.0.1`, у backend/db опубликованных портов нет. `.env` игнорируется и не отслеживается Git, в собранном клиенте нет `DATABASE_URL`; сравнение `git diff main...HEAD --name-only -- Lab-2 Lab-3/Задачи` пустое. Локальный HTTP соответствует границе учебной задачи. Результат: PASS.

## Замечания независимого рецензента

Независимый read-only рецензент проверил HEAD `8ede88d` относительно `main` 2026-12-05: **PASS**, блокирующих и существенных замечаний нет. Подтверждены все шесть критериев TASK-049-DOCKER по коду и журналу: три healthy-сервиса, живые HTTP 200/503 и восстановление, внутренние порты backend/MySQL, сохранение маркера при `down/up`, игнорирование `.env` и стадии сборки, тесты, статические проверки и policy-check. После предварительного замечания об устаревших README/Spec Kit статусах документация исправлена коммитом `8ede88d`, повторная сверка дала PASS. Рецензент сам Docker повторно не запускал; использовал записанные фактические проверки.

## Принятые и отклонённые замечания

Предварительное замечание рецензента о документации принято агентом и исправлено до итогового ревью. Итоговых замечаний для решения студента нет. Студент ответил «Принимаю обе задачи и слияние (рекомендуется)» на вопрос о TASK-049-DOCKER и исходной TASK-049 2026-12-05; слияние ветки разрешено.

## Итоговый результат

План утверждён. Docker-образы, совместный запуск, отказ и восстановление БД, сохранность данных, тесты и policy-check прошли на принятом BE/FE-коде. Независимое ревью дало PASS, студент принял Docker и исходную TASK-049. Ветка `feature/TASK-049-DOCKER` слита в `main` fast-forward до `6533410` 2026-12-05.
