# Предлагаемая схема TASK-051

Это решение для утверждения, а не созданные таблицы. Владелец обеих таблиц — модуль «Запись и расписание». Типы рассчитаны на MySQL 8.4 / SQLAlchemy 2.1; время хранится в UTC как `DATETIME` без смещения, перевод в `Europe/Moscow` выполняют будущие серверные операции.

| Таблица | Поля | Ограничения |
|---|---|---|
| `schedule_slot` | `slot_id BIGINT` auto PK; `doctor_id BIGINT` NOT NULL; `starts_at`, `ends_at DATETIME` NOT NULL; `is_open BOOL` NOT NULL DEFAULT TRUE | FK `doctor_id → doctor.doctor_id ON DELETE RESTRICT`; UNIQUE `(doctor_id,starts_at)`; CHECK `ends_at > starts_at`. Точную длительность 30 минут, запрет пересечений и изменение занятого слота проверит TASK-010. |
| `appointment` | `appointment_id BIGINT` auto PK; `patient_id`, `slot_id`, `service_id`, `policy_id BIGINT` NOT NULL; `request_id VARCHAR(64)` NOT NULL; `status VARCHAR(16)` NOT NULL DEFAULT `booked`; `booking_source VARCHAR(16)` NOT NULL; `reason TEXT` NULL; `late_notice_at`, `policy_checked_at`, `created_at DATETIME` (только `created_at` NOT NULL); `policy_status_at_booking VARCHAR(16)` NULL; `archived_at DATETIME` NULL; `active_slot_id BIGINT` вычисляемое NULL | FK patient, slot, service с `RESTRICT`; составной FK `(patient_id,policy_id) → insurance_policy(patient_id,policy_id)`; UNIQUE `request_id`, UNIQUE `active_slot_id`; CHECK статуса и источника. |

Для составного FK ревизия добавляет `UNIQUE (patient_id,policy_id)` в `insurance_policy`; `policy_id` уже PK, поэтому существующие строки не конфликтуют. Этот FK доказывает принадлежность полиса пациенту на уровне БД. При `downgrade` он удаляется после удаления `appointment`.

`active_slot_id` — STORED generated column `CASE WHEN status = 'cancelled' THEN NULL ELSE slot_id END`. UNIQUE индекс допускает несколько `NULL`: отменённые записи сохраняются, а на один слот существует не более одной записи в любом другом состоянии (`booked`, `confirmed`, `completed`, `no_show`). После отмены можно вставить новую запись, не удаляя старую. Сама отмена и проверка допустимого времени относятся к TASK-018; начало приёма и фактическая неявка — к TASK-021/068.

Допустимые `status`: `booked`, `confirmed`, `completed`, `cancelled`, `no_show`. `late_notice_at` не является статусом; запись с этим полем может оставаться `booked`/`confirmed` до фактического решения. Предлагаемые `booking_source`: `patient`, `admin`, `offline`, `live_queue`; это способ поступления заявки, не авторизация пользователя. Оба CHECK используют `utf8mb4_bin`, чтобы MySQL отклоняла значения в другом регистре даже при стандартной нечувствительной к регистру collation базы. Настоящий создатель и право действия проверяются сервером в будущих задачах. `request_id` глобально уникален; хранение и повторный ответ по этому ключу реализует TASK-014.

`service_id` ссылается на справочник, но миграция не проверяет, что услуга назначена врачу конкретного слота: это межтабличное правило TASK-024/014. Проверки пересечений, дневного лимита, согласий, состояния полиса, одношагового бронирования и уведомлений также принадлежат будущим серверным задачам. `reason` допускает `NULL` и произвольный текст; нет причины — запись сохраняется.

Схему нужно отразить в `docs/current/data-model.md` и `docs/current/diagrams/visit-data.dbml`, включая вычисляемый ключ активного слота и составной FK. Исходные файлы прошлых работ не менять.
