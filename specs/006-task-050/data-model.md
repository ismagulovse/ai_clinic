# Предлагаемая SQL-схема TASK-050

Этот документ фиксирует утверждённую студентом схему, реализованную миграциями TASK-050. Типы ориентированы на MySQL 8.4 и SQLAlchemy 2.1. PK `BIGINT` с `AUTO_INCREMENT`, FK `BIGINT`, текстовые ключи `VARCHAR` с указанными пределами, даты `DATE`, время `DATETIME` в UTC. FK `ON DELETE RESTRICT`; каскадного удаления истории нет. Имена ограничений фиксируются в ревизиях и тестах.

| Таблица | Поля сверх PK | Ограничения |
|---|---|---|
| `user_account(user_id)` | `login VARCHAR(191) NOT NULL`, `password_hash VARCHAR(255) NOT NULL`, `role VARCHAR(16) NOT NULL`, `is_active BOOL NOT NULL DEFAULT TRUE`, `two_factor_enabled BOOL NOT NULL DEFAULT FALSE`, `must_change_initial_password BOOL NOT NULL DEFAULT FALSE` | UNIQUE `login`, CHECK `role IN ('patient','doctor','admin')`; исходного пароля нет |
| `patient(patient_id)` | `user_id`, `patient_number VARCHAR(32)`, `full_name VARCHAR(255)`, `birth_date DATE`, `phone VARCHAR(32) NULL`, `email VARCHAR(255) NULL`, `archived_at DATETIME NULL` | Все кроме контактов/архива NOT NULL; UNIQUE `user_id`, `patient_number`; FK `user_id → user_account`; хотя бы один непустой контакт проверяет TASK-002 на сервере |
| `doctor(doctor_id)` | `user_id`, `full_name VARCHAR(255)`, `position VARCHAR(120)`, `specialty VARCHAR(120)`, `archived_at DATETIME NULL` | Все кроме архива NOT NULL; UNIQUE `user_id`; FK `user_id → user_account` |
| `admin_profile(admin_id)` | `user_id`, `full_name VARCHAR(255)`, `position VARCHAR(120)` | NOT NULL; UNIQUE `user_id`; FK `user_id → user_account`; новая рабочая сущность для Q02 |
| `insurance_policy(policy_id)` | `patient_id`, `policy_type VARCHAR(16)`, `policy_number VARCHAR(64)`, `insurer_name VARCHAR(255)`, `valid_from DATE NULL`, `valid_until DATE NULL`, `check_status VARCHAR(16) NOT NULL DEFAULT 'unknown'`, `checked_at DATETIME NULL`, `check_source VARCHAR(120) NULL` | Обязательные поля NOT NULL и CHECK trimmed non-empty; UNIQUE (`policy_type`,`insurer_name`,`policy_number`); FK `patient_id → patient`; CHECK периода и `check_status IN ('unknown','active','inactive','error')` |
| `consent_form(consent_form_id)` | `document_number VARCHAR(64)`, `version VARCHAR(32)`, `title VARCHAR(255)`, `document_ref VARCHAR(512)`, `effective_from DATE`, `is_required BOOL` | NOT NULL; UNIQUE (`document_number`,`version`) |
| `patient_consent(consent_id)` | `patient_id`, `consent_form_id`, `signed_at DATETIME`, `signing_method VARCHAR(64)`, `evidence_ref VARCHAR(512)` | NOT NULL; UNIQUE (`patient_id`,`consent_form_id`); FK к `patient` и `consent_form` |
| `service(service_id)` | `code VARCHAR(64)`, `name VARCHAR(255)`, `kind VARCHAR(32)`, `default_analyte_code VARCHAR(64) NULL`, `archived_at DATETIME NULL` | `code`, `name`, `kind` NOT NULL; UNIQUE `code`; CHECK `kind IN ('consultation','analysis')` |
| `doctor_service` | `doctor_id`, `service_id` | Составной PK (`doctor_id`,`service_id`); оба NOT NULL и FK к `doctor`/`service` |

Ревизия A создаёт первые восемь таблиц. Ревизия B добавляет `doctor_service`, что позволяет проверить сохранность заполненных профилей при следующей миграции. Рабочие `docs/current/data-model.md` и все три DBML-листа дополнены `admin_profile`, `doctor.position`, `user_account.must_change_initial_password` и владельцами таблиц. Повторяющиеся определения таблиц в DBML-листах согласованы.

`doctor.full_name` является единственным хранимым ФИО врача; `admin_profile.full_name` — администратора. Отдельная общая `employee_profile` не создаётся, чтобы не дублировать ФИО врача. Соответствие `role` и наличия профильной строки проверят операции TASK-002/005/006, а не отдельная миграция. Запрет пустого страховщика реализован CHECK в БД и нормализацией trim в будущей операции TASK-012; миграция не объявляет страховую проверку действующей.
