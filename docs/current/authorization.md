# Внутренний guard доступа (TASK-009-CORE)

Предметный route получает `Principal` через `require_full_session`, затем вызывает
`require_access(db, principal, action, ResourceRef(kind, id))` из
`clinic_api.modules.access.authorization`. Используется тот же `Session`, что и
для предметной операции. Для записи route сперва блокирует целевую строку,
вызывает guard в этой транзакции, затем изменяет данные. Guard не делает commit.

`AccessDenied.code` имеет значения `forbidden` и `not_found`. Чужой и
несуществующий медицинский ресурс отображаются одинаковым 404. `StorageUnavailable`
отображается безопасным 503. Медицинский ответ получает `Cache-Control: no-store`.
Маршрут не принимает роль, owner или doctor ID из запроса как доказательство
доступа. `file_ref` нельзя раздавать напрямую: чтение готового документа
проверяется по серверному `document_id`, а файловый маршрут отдельно проверяет
безопасный путь. Матрица и границы CORE описаны в `specs/019-task-009-core/spec.md`.
