# АС «Клиника» — лабораторная работа №4

- [ТЗ и проектная документация](Lab-2/project-context.md) — копии материалов работы №2.
- [Все карточки задач](Lab-3/Задачи/README.md) — 73 исходные задачи работы №3 и три рабочие подзадачи TASK-049 для работы №4 в одной папке.
- [Решение по технологическому стеку](planning/stack.md).

Оригиналы лабораторных работ №2 и №3 находятся вне этого репозитория. В репозитории сохранены копии для работы агента и воспроизводимости ссылок. Новые спецификации, планы, код и журналы работы агента создаются здесь по процессу лабораторной №4.

## Локальный запуск через Docker Compose

Docker Engine и Compose V2 нужны на компьютере. Python, Node.js и MySQL устанавливать на хосте не требуется. Сервер и клиент TASK-049-BE/FE входят в репозиторий. Локальный HTTP предназначен только для учебной проверки; HTTPS и эксплуатационное развёртывание относятся к TASK-055.

Из корня проекта скопируйте `.env.example` в `.env` (`Copy-Item .env.example .env` в PowerShell или `cp .env.example .env` в Unix shell). Замените все учебные заполнители на новые локальные значения. Имя тестовой БД должно оканчиваться на `_test`, как в примере `clinic_demo_test`: это требуется защитой интеграционных тестов BE. Для имени БД, пользователя и пароля используйте URL-безопасные символы (латинские буквы, цифры, `_`, `-`), поскольку Compose передаёт их в `DATABASE_URL`. Файл `.env` игнорируется Git; не используйте рабочие реквизиты или медицинские данные.

```sh
docker compose config --quiet
docker compose up --build -d --wait
```

При старте backend выполняет `alembic upgrade head` для общей схемы TASK-050, затем запускает API. Ошибка миграции останавливает сервер; перед обновлением схемы заполненной БД нужна резервная копия. Повторный запуск не добавляет таблицы и данные заново. Миграции не создают учебных пациентов или начальные услуги: четыре услуги добавит TASK-039.

`CLINIC_TIMEZONE` в `.env` задаёт календарный день клиники для проверки даты рождения (по умолчанию `Europe/Moscow`). Compose передаёт одно значение серверу и клиентской сборке. После изменения пояса пересоберите клиент командой запуска с `--build`.

После запуска откройте `http://127.0.0.1:8080/`. Порт можно изменить через `CLIENT_PORT` в `.env`, если 8080 занят. Доступен только клиентский порт на `127.0.0.1`; API и MySQL находятся во внутренней сети Compose. Браузер запрашивает относительный `/api/health`, который Nginx передаёт в `backend:8000`.

Откройте `/register` по этому адресу для самостоятельной регистрации пациента на синтетических данных. Успешный ответ TASK-002 создаёт учётную запись и профиль в одной транзакции и показывает номер пациента; повтор логина возвращает ошибку. Согласия и право бронирования реализуются отдельными задачами. [Серверный контракт](specs/008-task-002/contracts/registration-server.md) описывает ошибки и проверки.

## Проверка и остановка

```sh
docker compose ps
docker compose logs --tail=50 client backend db
curl -i http://127.0.0.1:8080/api/health
docker compose port db 3306
```

В URL команды `curl` подставьте ваш `CLIENT_PORT`. При готовой БД ожидается HTTP 200 с `{"api":"ok","database":"ok"}` и успешный статус на странице. `docker compose port db 3306` не должен выводить адрес хоста. Логи могут содержать сведения локальной среды; не публикуйте их вместе с `.env`.
В Windows PowerShell используйте `curl.exe -i` вместо `curl -i`.

Для проверки отказа выполните `docker compose stop db`, обновите страницу и запросите `/api/health` снова. Ожидается HTTP 503 с `{"api":"ok","database":"unavailable"}` и сообщение об ошибке на странице. Затем выполните `docker compose start db`, дождитесь готовности `docker compose ps` и повторите запрос.

Тестовые стадии образов:

```sh
docker build --target test -t clinic-backend-test ./backend
docker run --rm clinic-backend-test
docker build --target test -t clinic-client-test ./frontend
docker run --rm clinic-client-test
```

Для статических проверок запустите `docker run --rm clinic-backend-test ruff check .` и `docker run --rm clinic-client-test npm run typecheck`. Интеграционные тесты BE требуют отдельной БД `*_test` и `TEST_DATABASE_URL`; их порядок описан в `backend/README.md`.

Обычная остановка `docker compose down` сохраняет именованный том `clinic_mysql_data`. Чтобы проверить это без медицинских данных, откройте тестовую MySQL через `docker compose exec db mysql -u root -p`, введите локальный root-пароль из `.env` в интерактивном приглашении и выполните SQL, заменив `clinic_demo_test` на `MYSQL_DATABASE` из `.env`:

```sql
USE clinic_demo_test;
CREATE TABLE IF NOT EXISTS docker_marker (id INT PRIMARY KEY);
INSERT IGNORE INTO docker_marker VALUES (1);
SELECT id FROM docker_marker;
```

Завершите MySQL командой `exit`, выполните `docker compose down`, затем `docker compose up --build -d --wait` и снова проверьте `SELECT id FROM docker_marker;` в той же тестовой БД. Для **осознанного удаления всех локальных тестовых данных** используйте отдельную команду `docker compose down --volumes`; она удаляет том этого Compose-проекта. Не используйте её для обычной остановки.
