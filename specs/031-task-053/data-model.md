# TASK-053 — предлагаемая схема

**Не существующие пока таблицы.** Все FK — `ON DELETE RESTRICT`; PK — `BIGINT`. Время — UTC `DATETIME`. Миграция ожидает принятые TASK-052 и её `lab_result`; текущий предполагаемый Alembic head перед ней — `006_medical_history`.

| Таблица | Колонки сверх PK | Ограничения |
|---|---|---|
| `import_batch(batch_id)` | `uploaded_by BIGINT NOT NULL`, `file_name VARCHAR(255) NOT NULL`, `file_sha256 CHAR(64) NOT NULL`, `uploaded_at DATETIME NOT NULL`, `status VARCHAR(16) NOT NULL` | FK `uploaded_by → user_account.user_id`; статусы `pending/completed/partial/failed`; `file_sha256` **не** UNIQUE. Проверка хеша как 64 hex — будущая серверная валидация. |
| `import_row(row_id)` | `batch_id BIGINT NOT NULL`, `row_number INT NOT NULL`, `raw_payload JSON NOT NULL`, `status VARCHAR(16) NOT NULL`, `error_message TEXT NULL`, `result_id BIGINT NULL` | FK `batch_id → import_batch`, FK `result_id → lab_result`; UNIQUE (`batch_id`,`row_number`); CHECK `row_number > 0`; статусы `pending/imported/duplicate/error/conflict`; индекс `result_id` без уникальности. |
| `notification(notification_id)` | `patient_id BIGINT NOT NULL`, `appointment_id BIGINT NULL`, `result_id BIGINT NULL`, `event_key VARCHAR(191) NOT NULL`, `kind VARCHAR(32) NOT NULL`, `channel VARCHAR(16) NOT NULL`, `recipient_contact VARCHAR(255) NULL`, `scheduled_at DATETIME NOT NULL`, `status VARCHAR(16) NOT NULL`, `attempt_count INT NOT NULL DEFAULT 0`, `sent_at DATETIME NULL`, `last_error TEXT NULL` | FK к `patient`, `appointment`, `lab_result`; UNIQUE `event_key` с бинарным сравнением; CHECK XOR двух предметных FK, `attempt_count >= 0`, статус `pending/sent/failed/cancelled`, `sent ⇒ sent_at NOT NULL`; индекс (`status`,`scheduled_at`) и на каждый предметный FK. |

При статусах `imported/duplicate` `result_id` обязателен; при `error/conflict` непустой `error_message` обязателен. Это **контракт будущего сервиса импорта**, который TASK-053 записывает и тестирует в unit-валидации, но не обещает выполнение самого импорта. `pending` может иметь оба поля пустыми. Если исполнитель предложит перенести условие в DB CHECK, он должен сохранить возможность промежуточного `pending` и подтвердить MySQL-поведение тестом.

Точное бинарное сравнение статусов и ключа события требуется проверить с фактической коллацией MySQL; простого `IN (...)` при нечувствительном сравнении недостаточно. `kind`/`channel` оставлены расширяемыми для будущих задач; TASK-040 ограничивает учебный канал SMS. `notification.patient_id` и предметный FK должны указывать на одного пациента, но это не выражено одиночным FK — сервер TASK-040 проверяет связь через join в той же транзакции.

`recipient_contact=NULL` является предложенным разрешением противоречия ER PDF и текстового правила о нулевых попытках без телефона. `last_error='Не указан телефон'`, `status='failed'`, `sent_at=NULL` образуют допустимый учебный случай. Никакой миграции существующих визитов здесь нет.
