# TASK-051 Implementation Plan

> **Для исполняющего агента:** применять проектные `implement-task`, `test-and-fix`, `policy-check` только после явного утверждения студентом этого плана. Шаги отмечать в [tasks.md](tasks.md); независимый `code-review` выполняет другой агент.

- **Goal:** добавить версионированные таблицы расписания и записей с базовой целостностью и историей отмен.
- **Architecture:** модели модуля scheduling регистрируются на общем SQLAlchemy `Base`; одна Alembic-ревизия после TASK-050 создаёт два объекта и составной FK полиса. Глобальная уникальность request ID и вычисляемого активного слота защищена MySQL; операции бронирования остаются будущими задачами.
- **Tech Stack:** Python 3.12, SQLAlchemy 2.1, Alembic 1.20, MySQL 8.4, pytest, Docker Compose V2.
**Spec:** [spec.md](spec.md), [схема](data-model.md), [исследование MySQL](research.md).

## Global Constraints

- `Lab-2/` и исходные `Lab-3/Задачи/` неизменны; рабочая ER/DBML обновляется в `docs/current/`.
- Одна MySQL и один backend; браузер не обращается к БД.
- На текущей ветке Alembic head — `002_doctor_service`; новая ревизия — `003_schedule_appointment` с единственным head.
- Тест миграции использует отдельную изначально пустую `*_test` БД и защиту, аналогичную TASK-050; существующую БД Compose/другого агента не очищать.
- Миграция не реализует HTTP, бронирование, права, 30-минутный слот, пересечения или дневной лимит.
- Проверки: build → unit → integration → Ruff → `policy-check` → независимый review → решение студента → merge.

## Review Focus

1. Сначала `cancelled` затем новая запись на том же слоте: две исторические строки допустимы; две неотменённые — нет.
2. Полис другого пациента при действительных patient/slot/service отклоняется DB, а не только будущим API.
3. `late_notice_at` не меняет `status` на `no_show`; `reason=NULL` и текст проходят roundtrip.
4. Миграция 003 на заполненной после TASK-050 БД не меняет общие профили, service или doctor_service.
5. Параллельная работа TASK-039 не создаёт второй Alembic head и не теряет изменения в общих файлах.

## Файлы и интерфейсы

| Путь | Ответственность |
|---|---|
| `backend/src/clinic_api/modules/scheduling/models.py` | Добавить `ScheduleSlot`, `Appointment`, составной FK и generated `active_slot_id`; расширить индекс policy. Публичные ORM-классы используют общий `Base`. |
| `backend/alembic/versions/003_schedule_appointment.py` | После 002 добавить policy index и таблицы; downgrade в обратном порядке только в изолированной учебной БД. |
| `backend/tests/unit/test_schedule_schema_metadata.py` | Проверить ORM metadata, nullable, CHECK/UNIQUE/FK и имена ограничений без MySQL. |
| `backend/tests/integration/test_schedule_migrations.py` | На выделенной MySQL проверить применение 003 к заполненной 002, все 7 критериев, повторный upgrade/head. |
| `docs/current/data-model.md`, `docs/current/diagrams/visit-data.dbml` | Зафиксировать фактическую схему и владельца, включая вычисляемое поле и composite FK. |
| `backend/README.md`, `.ai-log/TASK-051.md`, `specs/010-task-051/tasks.md` | Команды, точные результаты, решения, прогресс. |

## Task 1 — решение и metadata

- [ ] Записать явное утверждение студентом generated active slot, composite FK, booking_source и Alembic-порядка в журнал до правки кода.
- [ ] Написать красный unit-тест metadata: две новые таблицы, `reason` nullable, `late_notice_at`, `request_id` UNIQUE, generated `active_slot_id`, составной FK, policy unique.
- [ ] Добавить модели в scheduling и регистрацию на общем metadata; `backend/src/clinic_api/models.py` уже импортирует scheduling models, проверить это и не создавать второй Base. Повторить unit-тест до зелёного.

## Task 2 — ревизия 003

- [ ] Создать явную `003_schedule_appointment` после `002_doctor_service`; сначала уникальная пара policy, затем `schedule_slot`, затем `appointment`. Типы, имена ограничений и computed expression дословно сверить с ORM.
- [ ] `alembic history`, `alembic heads` (один head), unit-тест metadata и `alembic check` на отдельной тестовой БД должны пройти. Повтор `upgrade head` не меняет строки и количество таблиц.

## Task 3 — живая MySQL

- [ ] Тестовая fixture через `TestSettings` и отдельный флаг `TASK051_DEDICATED_TEST_DB=1` отклоняет пустую/не `*_test` БД; создаёт 001→002, вставляет безличные user/patient/doctor/policy/service/doctor_service, затем применяет 003. Очистку выполнять лишь для объектов, созданных тестом.
- [ ] Проверить исходные строки до/после 003; дубликат слота/request ID; неизвестные FK и чужой полис; `reason NULL`/текст; позднее оповещение отдельно от no_show; отмену и новую бронь на том же слоте; повтор head.
- [ ] На отдельном тестовом Compose-проекте без рабочего порта проверить startup `alembic current` = 003, `/api/health` = 200 и сохранность безличной строки после обычного down/up. Не запускать `down -v` для чужого проекта.

## Task 4 — документы, проверки, handoff

- [ ] Обновить рабочую ER/DBML и README; указать, что FK/UNIQUE не заменяют проверки будущих TASK-010/014/016/024/068.
- [ ] В порядке конституции выполнить build → unit → integration → Ruff → policy-check. Указать фактические команды, пропуски и результаты в журнале; проверить diff защищённых каталогов.
- [ ] Содержательные коммиты `TASK-051`, независимый read-only review, решения студента по существенным замечаниям и повторная проверка принятых исправлений.
- [ ] После проверки всех семи критериев и итоговой приёмки студента слить ветку в `main`; TASK-039 CORE перед своей реализацией обновляется от нового `main`.

**Решения до старта:** схема в [data-model.md](data-model.md) расширяет рабочую ER двумя защитными DB-механизмами и значениями `booking_source`. Студент утверждает их вместе с планом. Если TASK-039 меняет стратегию миграций, план пересматривается до кода.
