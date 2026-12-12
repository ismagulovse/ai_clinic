# TASK-006-CORE

## Использованный агент и модель

Codex GPT-6.2, реализация в отдельной ветке `feature/TASK-006`.

## Использованные навыки агента

Проектные `change-impact-analysis`, `implement-task`, `test-and-fix`, `policy-check`; независимый `code-review` ожидается.

## Инструмент и ссылки на спецификацию, план и задачи

[Исходная задача](../Lab-3/Задачи/TASK-006.md), [impact](../specs/020-task-006/impact.md), [spec](../specs/020-task-006/spec.md), [plan](../specs/020-task-006/plan.md), [контракт](../specs/020-task-006/contracts/staff-settings-api.md).

## Исходная задача

Администратор меняет роли, профили и полный набор услуг сотрудников. CORE закрывает серверную и клиентскую основу; VERIFY на реальных выборе врача, брони и приёме остаётся открытым.

## Прочитанный контекст

Приняты TASK-005, TASK-009-CORE и TASK-039-CORE. Сверены `UserAccount`, `Doctor`, `AdminProfile`, `DoctorService`, каталог услуг, `Appointment`, `ScheduleSlot`, действующий `manage_staff`, API TASK-005 и план TASK-006.

## План агента

Добавить GET/PATCH сотрудника с атомарной транзакцией; сохранить старые профили, применять полный набор услуг через scheduling, учесть утверждённые 409; добавить admin UI, адресные проверки и журнал.

## Решение студента по плану

Студент ранее утвердил CORE/VERIFY и два ограничения 409, сохранение профилей/назначений и явный полный набор услуг при возврате в роль врача. См. [план](../specs/020-task-006/plan.md). Итоговая приёмка реализации ещё не получена.

## Изменённые файлы

`backend/src/clinic_api/modules/access/{staff_router,staff_schemas,staff_settings}.py`, `backend/src/clinic_api/modules/scheduling/doctor_services.py`, `backend/src/clinic_api/errors.py`, `backend/tests/unit/test_staff_settings.py`, `frontend/src/staff/{StaffPage,StaffSettingsPage}.tsx`, `frontend/src/App.tsx`, контракт и этот журнал. Исходные Lab-2/ и Lab-3/Задачи/ не менялись.

## Результаты сборки и тестов

`uv build backend` PASS (wheel+sdist); `uv run pytest backend/tests/unit/test_staff_settings.py -q` — 2 passed на каждом из двух адресных прогонов, всего 4 индивидуальных исполнения из лимита 5. Ruff по изменённым Python-файлам PASS, `npm run typecheck` и `npm run build` PASS. Живую MySQL, конкурентную смену ролей, браузер и Compose не проверяли; эти ограничения остаются до приёмки CORE/VERIFY.

## Policy-check

Один backend, права проверяются по свежей БД через `manage_staff`, роль/автор не принимаются из браузера как доказательство доступа. `doctor_service` изменяет модуль scheduling в общей транзакции; неизвестный код не создаёт услугу. Исторические профили не удаляются; пароли/хеши в ответе не раскрываются. Новых миграций/секретов нет. Protected diff Lab-2/ и Lab-3/Задачи/ пустой. Нарушений по изменённому объёму статически не обнаружено; живая БД не проверена.

## Замечания независимого рецензента

Ожидаются от отдельного агента после коммита.

## Принятые и отклонённые замечания

Решений по замечаниям пока нет.

## Итоговый результат

CORE реализована в отдельной ветке, не слита. Исходная TASK-006 остаётся открытой до VERIFY на TASK-011/014/021 и итоговой приёмки.
