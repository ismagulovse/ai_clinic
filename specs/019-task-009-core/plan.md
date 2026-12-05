# TASK-009-CORE Implementation Plan

> **Для исполняющего агента:** студент утвердил только разделение CORE/VERIFY. Этот детальный план, матрица прав и добавление TASK-052 как технического предшественника ждут отдельного утверждения. До него только MD. После утверждения работать через проектные `implement-task`, `test-and-fix`, `policy-check`; независимый `code-review` выполняет другой агент.

**Goal:** создать внутренний deny-by-default guard роли и связи с конкретным patient/visit/document/appointment, пригодный для предметных маршрутов.
**Architecture:** один модуль `access.authorization` перечитывает текущий account и связывает ресурсы через реальную MySQL; маршруты будущих модулей вызывают его в контексте полного сеанса TASK-007. Данные владельцев остаются за scheduling/medical_records; guard только читает.
**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, MySQL 8.4, pytest, Ruff.
**Spec:** [spec.md](spec.md), [контракт](contracts/authorization.md), [impact.md](impact.md), [исходная TASK-009](../../Lab-3/Задачи/TASK-009.md).

## Global Constraints

- До кода принять TASK-007/052, обновить ветку от фактического `main`, сверить `require_full_session`, Alembic head, модели и правила; TASK-051 уже принята. Существенное расхождение с матрицей — новое решение студента.
- `Lab-2/` и 73 исходные карточки не меняются. Новые таблицы, публичные медицинские API и статическая раздача файлов вне CORE.
- Субъект только из полного сеанса; guard повторно читает роль/активность/профиль из БД. Нет прав из JSON, `booking_source`, клиентского `doctor_id`, кэша роли или демо-2FA.
- Для врача действуют только `booked`/`confirmed`. `late_notice_at` не закрывает; закрытые статусы не дают доступ. Другая активная запись того же пациента к тому же врачу сохраняет связь.
- Build → unit → integration на отдельной `*_test` MySQL → static/Ruff → иные проверки → `policy-check`; независимое ревью, решения студента, повтор принятых исправлений. Исходная 009 остаётся открытой до VERIFY.

## Review Focus

1. После doctor→admin или отключения аккаунта старый сеанс на следующем вызове не получает врачебные права.
2. Врач с двумя записями к одному пациенту сохраняет доступ после закрытия одной, теряет после закрытия обеих.
3. `late_notice_at` не равен `no_show`; `booking_source=live_queue` без действующего статуса не даёт доступ.
4. Чужой/несуществующий visit/document одинаково не раскрывает содержимое и наличие объекта; неизвестная пара action/resource отказывает.
5. Ошибка MySQL и несогласованный профиль не превращаются в ALLOW; будущий route не может использовать `file_ref` как необработанный публичный путь.

## Карта файлов

| Путь | Ответственность |
|---|---|
| `backend/src/clinic_api/modules/access/authorization.py` | `AccessAction`, `ResourceRef`, `require_access`, типизированные отказы, read-only SQLAlchemy-запросы |
| `backend/src/clinic_api/modules/access/auth.py` TASK-007 | только если фактический `FullSessionPrincipal` требует адаптера; не дублировать проверку сеанса |
| `backend/tests/unit/test_authorization.py` | матрица роли/действия, неизвестные пары, профиль/активность, mapping ошибок |
| `backend/tests/integration/test_authorization_mysql.py` | реальная MySQL: joins, статусы, другая запись, live_queue, document status, смена роли/сбой |
| `docs/current/` контракт или ADR и `backend/README.md` | интерфейс для потребителей и запрет обхода; рабочая документация |
| `.ai-log/TASK-009-CORE.md`, `specs/019-task-009-core/tasks.md` | решения, команды, результаты, связь с исходной 009 |

## Исполнение

1. **Предусловия и контракт.** После принятия предшественников сверить поля моделей и тип principal, обновить MD при расхождении; записать утверждение студента до кода. Зафиксировать типы и исключения из [contracts/authorization.md](contracts/authorization.md).
2. **Матрица и свежий субъект.** Красные unit-тесты для всех десяти пар resource/action, трёх ролей, неизвестной пары, отсутствующего/ограниченного/отключённого account, несоответствия профиля и смены роли. Реализовать проверку subject и role capabilities без медицинских запросов. Проверить unit и отдельный коммит.
3. **Связь с пациентом.** Красные тесты на `patient:read_card`/`sign_consents`, `visit:read_visit`, `appointment:start_visit`, две врачебные записи и закрытие каждого статуса. Реализовать joins через реальные `patient`, `doctor`, `appointment`, `schedule_slot`, `visit`; статус сравнивать точно. Проверить unit и отдельный коммит.
4. **Документы и запреты записи.** Красные тесты `document:read_document` для `issued`/`draft` и трёх ролей; `write_diagnosis`/`write_prescription`/`issue_document` только для врача записи **этого** открытого визита, отказ для admin/patient и врача с другой актуальной записью к тому же пациенту. Реализовать provenance `medical_document → visit → appointment`; без доступа к файлам. Проверить unit и отдельный коммит.
5. **Живая MySQL.** На выделенной `*_test` БД создать безличные account/patient/doctor/admin, два слота/записи, visit/document. Проверить все пять Review Focus, включая смену роли/активности между вызовами, `late_notice_at`, `live_queue`, несуществующий ID, сбой БД. Не сбрасывать рабочие тома. Добавить документацию вызова guard для TASK-004/005/010/021/026/029; отдельный коммит.
6. **Проверки и приёмка.** Build → unit → integration → static/Ruff → policy-check; команды и результаты в журнал. Независимый рецензент проверяет матрицу, joins, границы CORE/VERIFY, ошибки и защищённые пути; студент решает существенные замечания. Принятые исправления перепроверить. После приёмки CORE слить его в `main`, оставить исходную 009 открытой до VERIFY.

## Решение студента по этому пакету

Утвердить точную матрицу [spec.md](spec.md), внутренний контракт [contracts/authorization.md](contracts/authorization.md) и TASK-052 как технический предшественник CORE для проверки реальных `visit`/`medical_document`. Это **не** утверждение и не выполнение VERIFY и не закрытие исходной TASK-009.
