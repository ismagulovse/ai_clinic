# TASK-053 Implementation Plan — утверждённый

> **Статус:** план и `recipient_contact NULL` утверждены студентом 2026-12-05; код после принятой TASK-052. Перед реализацией дождаться принятой TASK-052, обновить ветку от фактического `main` и сверить один Alembic head. Затем применять проектные `implement-task`, `test-and-fix`, `policy-check`; независимый `code-review` делает другой агент.

**Goal:** создать три таблицы происхождения лабораторных данных и устойчивых заданий уведомлений с FK, уникальностью, XOR и допустимыми состояниями.
**Architecture:** `imports` владеет `import_batch/import_row`, `notifications` владеет `notification`; модели импортируются в общий SQLAlchemy metadata. Одна линейная Alembic-ревизия после TASK-052 создаёт таблицы без изменения `visit/lab_result`.
**Stack:** Python 3.12, SQLAlchemy 2, Alembic, MySQL 8.4, pytest, Ruff, Docker Compose.
**Sources:** [исходная TASK-053](../../Lab-3/Задачи/TASK-053.md), [spec](spec.md), [схема](data-model.md), [анализ влияния](impact.md), планы TASK-052/040/041.

## Ворота и решение студента

1. Утвердить схему и разрешение конфликта исходников: `notification.recipient_contact` **NULL допустим** для `failed` без телефона. ER PDF показывает `NOT NULL`; текст модели и критерий 7 требуют отсутствующий контакт. В журнале сохранить решение до кода.
2. Дождаться принятой TASK-052. Планируемая ревизия `007_import_notification` следует за `006_medical_history`, но фактические имена/head сверить перед реализацией. Если порядок изменился, обновить MD до кода; второго head не создавать.
3. TASK-040 и TASK-041 пока планы, а не реализованные компоненты. Не подгонять миграцию под непроверенные сигнатуры без сверки; существенное расхождение предъявить студенту.

## Исполнимые этапы после утверждения

1. В отдельной ветке `feature/TASK-053` записать утверждение и фактический head в `.ai-log/TASK-053.md`; обновить ветку от принятой TASK-052. Проверить реальные ORM-модели `UserAccount`, `Patient`, `Appointment`, `LabResult`, имена PK и `ON DELETE`.
2. Создать красные metadata/unit-тесты для полей, FK, `UNIQUE`, `CHECK`, case-sensitive статусов/ключа и отсутствия уникальности `file_sha256/result_id`. Написать модели в `modules/imports/models.py` и `modules/notifications/models.py`, включить их в общий `backend/src/clinic_api/models.py`.
3. Создать одну ревизию `backend/alembic/versions/007_import_notification.py` (название скорректировать по head). Создать родительскую `import_batch` до `import_row`, затем `notification`; downgrade в обратном порядке. Не удалять и не менять существующие `visit/lab_result`. Сверить `alembic heads/current/check` на отдельной тестовой БД.
4. На **отдельной пустой** `*_test` MySQL применить всю цепочку и проверить восемь критериев [матрицы](impact.md): два batch с одинаковым хешем, duplicate row в одном batch, две строки разных batch на один результат, один batch с результатами двух визитов, FK/RESTRICT и сохранность обеих строк при отказе удаления результата, XOR, уникальный ключ, отрицательные попытки, `failed` без телефона/0 попыток. Явно проверить `PENDING`/`SENT` и `Event` в другой раскладке регистра, чтобы DB не принимала неверный статус и не смешивала ключи при нечувствительной коллации. Проверить отсутствие дрейфа Alembic.
5. Проверить интерфейсные предположения: TASK-040 сможет вставить `pending`/`failed` без самостоятельного commit, а TASK-041 — два задания одной записи с разными ключами. Это schema/contract тест, не реализация очереди или планировщика. Обновить `docs/current/data-model.md` с принятой схемой, без правок `Lab-2/` и исходных карточек `Lab-3/Задачи/`.
6. Запустить проверки по методичке: build → unit → integration на выделенной MySQL → Ruff/статический анализ → иные применимые проверки → `policy-check`. Команды, результаты и пропуски вне объёма записать в журнал. Независимый агент проводит `code-review`; существенные замечания решает студент, принятые исправляются с повторной проверкой.
7. После выполнения всех восьми критериев предъявить студенту итог для приёмки. Только принятая TASK-053 сливается в `main`; TASK-040/041 затем обновляют свои ветки от неё.

## Файлы и пределы

| Файл | Назначение |
|---|---|
| `backend/src/clinic_api/modules/imports/models.py` | `ImportBatch`, `ImportRow` |
| `backend/src/clinic_api/modules/notifications/models.py` | `Notification` |
| `backend/src/clinic_api/models.py` | регистрация metadata |
| `backend/alembic/versions/007_import_notification.py` | линейная миграция после фактического TASK-052 head |
| `backend/tests/{unit,integration}/` | metadata и MySQL ограничения |
| `docs/current/data-model.md`, `.ai-log/TASK-053.md` | рабочая схема и доказательства |

Парсер CSV/Excel, импорт результатов, API, фоновые задачи, доставка SMS, планировщик и переходы статусов остаются будущими задачами. Ссылки на локальный HTTP/Compose не объявляют готовым внешнее развёртывание.
