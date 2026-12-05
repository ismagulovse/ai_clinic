# Tasks: TASK-051 — миграции расписания и записей

**Source:** [TASK-051](../../Lab-3/Задачи/TASK-051.md). **Spec/plan:** [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md). **Dependency:** TASK-050 завершена; TASK-039 seed не блокирует схему. **Role:** серверный агент, независимый рецензент. **Status:** план утверждён; реализация и локальные проверки завершены, ожидаются независимое ревью и приёмка.

## Phase 1 — согласование

- [x] T001 Записать утверждение именно этого плана и решений по generated active slot/composite policy FK/booking_source/порядку ревизий в `.ai-log/TASK-051.md` до изменения backend.
- [x] T002 Перечитать текущий Alembic head и TASK-039 план перед кодом; при изменении стратегии ревизий согласовать отклонение.

## Phase 2 — schema

- [x] T003 [US1] Добавить красный metadata unit-тест на новые таблицы, FK, UNIQUE, computed active slot, nullable reason и отдельное late notice.
- [x] T004 [US1] Добавить модели scheduling на общий Base и явную Alembic `003_schedule_appointment` после 002; сверить модели и ревизию, сохранить один head.
- [x] T005 [US1] Обновить рабочие ER/DBML и backend README; исходные материалы прошлых работ не менять.

## Phase 3 — real MySQL

- [x] T006 [US1] На выделенной пустой `*_test` БД применить 001→002, вставить профили/полис/услугу, затем 003; проверить сохранность и повтор head.
- [x] T007 [US2/US3] Проверить UNIQUE/FK/ownership, отдельные late notice и no_show, reason NULL/текст, cancelled→новая запись на том же слоте.
- [x] T008 [US1] Изолированный Compose startup на 003, health 200 и сохранность тестовой строки после down/up.

## Phase 4 — gates

- [x] T009 Build → unit → integration → Ruff → policy-check; точные результаты и отсутствие изменений `Lab-2/`/`Lab-3/Задачи/` в журнал.
- [ ] T010 Коммит `TASK-051`; независимый review, решения студента, исправления и повторные проверки.
- [ ] T011 Итоговая приёмка студента после всех семи критериев, затем merge в `main`; координация TASK-039 на новом head.

**Порядок:** T001→T002→T003→T004→T005→T006→T007→T008→T009→T010→T011. Живые DB-тесты используют одну выделенную БД и не запускаются параллельно на ней.
