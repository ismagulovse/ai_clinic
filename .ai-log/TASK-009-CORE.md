# TASK-009-CORE

## Использованный агент и модель

Codex, GPT-6; отдельный субагент планирования.

## Использованные навыки агента

Проектный `change-impact-analysis`, `writing-plans`, Spec Kit. `implement-task`, `test-and-fix`, `policy-check` и независимый `code-review` — после утверждения и реализации.

## Инструмент и ссылки на спецификацию, план и задачи

Git worktree `feature/TASK-009-CORE` от `main` `06ad465`; [impact](../specs/019-task-009-core/impact.md), [spec](../specs/019-task-009-core/spec.md), [contract](../specs/019-task-009-core/contracts/authorization.md), [plan](../specs/019-task-009-core/plan.md), [tasks](../specs/019-task-009-core/tasks.md).

## Исходная задача

[TASK-009](../Lab-3/Задачи/TASK-009.md), шесть критериев. Студент утвердил разделение CORE/VERIFY; исходная карточка остаётся открытой до VERIFY.

## Прочитанный контекст

Исходная TASK-009, Q04/Q05/Q07, архитектура/политики/конституция, принятая TASK-051, рабочие планы TASK-007/052 и предварительный пакет TASK-009 в соседней ветке, утверждённые планы TASK-004/005; текущие модели `access`/`scheduling`. 007/052 пока не приняты как код.

## План агента

Единый read-only guard с матрицей роли/действия/ресурса и живой MySQL-проверкой; потребители и фактические файлы остаются VERIFY. Детали в плане.

## Решение студента по плану

2026-12-05 студент утвердил детальный CORE план, точную матрицу роли/ресурса/действия, внутренний guard-контракт и TASK-052 как технического предшественника после TASK-007. Это не приёмка CORE и не закрытие исходной TASK-009. До принятых 007/052 и сверки `main` код не менялся.

## Изменённые файлы

Только `specs/019-task-009-core/**` и этот журнал; код и материалы прошлых работ не менялись.

## Результаты сборки и тестов

Не запускались: этап планирования. Git diff и protected paths проверить перед передачей.

## Замечания независимого рецензента

Ожидаются после реализации; self-review плана не является независимым code-review.

## Принятые и отклонённые замечания

Нет.

## Итоговый результат

Детальный CORE пакет утверждён; реализация, приёмка CORE и VERIFY впереди. Исходная TASK-009 открыта.

## Реализация 2026-12-10 — шаг 05

Ветка обновлена до `main` с принятыми TASK-007/052. Сверены `Principal`,
`require_full_session`, таблицы account, patient, doctor, appointment, slot,
visit и medical_document. Существенного расхождения с матрицей нет. Добавлен
read-only `require_access` с повторным чтением account и профиля, точными
статусами записи, связями ресурсов и deny-by-default. Добавлен контракт
потребителя в `docs/current/authorization.md`.

План проверок по `planning/verification-waves.md`: сборка backend; unit
`tests/unit/test_authorization.py`; интеграция на отдельной `*_test` MySQL;
Ruff и `git diff --check`; адресный сценарий смены роли и двух записей.
`policy-check` и независимое ревью выполняются отдельно.

Фактически: `uv run pytest tests/unit/test_authorization.py -q` — 19 passed;
`uv run ruff check` двух изменённых Python-файлов — passed;
`git diff --check` — passed. `uv run` собрал локальный пакет. `docker ps`
не показал работающей MySQL, `TEST_DATABASE_URL` не задан. Живые MySQL
сценарии, независимое ревью и policy-check ещё не выполнены; CORE не принят.
