# Внутренний контракт guard TASK-009-CORE (предлагаемый)

Это серверный Python-интерфейс, не HTTP API и не источник новых прав у браузера. Точные импорты типа `Principal` сверить с принятой TASK-007 до кода; семантику не менять без нового решения студента.

```python
AccessAction = Literal[
    "read_card", "read_visit", "read_document",
    "write_diagnosis", "write_prescription", "issue_document",
    "start_visit", "sign_consents", "manage_staff", "manage_schedule",
]
ResourceKind = Literal[
    "patient", "visit", "document", "appointment",
    "staff_collection", "schedule_collection",
]
@dataclass(frozen=True)
class ResourceRef:
    kind: ResourceKind
    id: int | None  # None допустим только для двух collection-ресурсов.

def require_access(
    db: Session,
    principal: FullSessionPrincipal | None,  # результат require_full_session TASK-007
    action: AccessAction,
    resource: ResourceRef,
) -> None: ...
```

Разрешённые пары `(kind,action)` ровно соответствуют строкам матрицы [spec.md](../spec.md). Сторонний модуль передаёт серверно полученный ID ресурса; guard сам связывает:

- `patient` → `patient.user_id`;
- `visit` → `visit.appointment_id → appointment.patient_id`;
- `document` → `medical_document.visit_id → visit.appointment_id → appointment.patient_id`;
- `appointment` → `appointment.slot_id → schedule_slot.doctor_id`;
- `staff_collection`/`schedule_collection` → только текущая роль admin из БД.

Guard отвергает `None`, перечитывает `user_account` по `principal.user_id`, проверяет активность/флаг смены и соответствующий профиль. Для **чтения истории** он определяет `doctor.doctor_id` по `user_id` и ищет любую `appointment.status IN ('booked','confirmed')` с этим врачом и целевым patient; регистр значения проверяется точно. Для `write_diagnosis`, `write_prescription`, `issue_document` требуется, чтобы **appointment именно переданного visit** имел этого врача и статус `booked/confirmed`: другая актуальная запись к пациенту даёт чтение истории, но не разрешает менять старый/чужой визит. Никакой `booking_source`, ID врача или role из запроса не заменяет join. Если строка отсутствует, связь неизвестна, роль/профиль противоречивы или БД недоступна, успех невозможен.

`AccessDenied` имеет только машинный тип `forbidden`/`not_found`; `StorageUnavailable` отделён от него. Не вкладывать в исключение ФИО, диагноз, ID чужого пациента, SQL, файл или cookie. Route отображает отказ согласно [spec.md](../spec.md), с `Cache-Control: no-store` для медицинского ответа. Guard не создаёт session/cookie, не изменяет таблицы и не выдаёт файл. Для write route guard вызывается внутри транзакции предметного модуля после блокировки/повторного чтения целевой записи; тот же `db` используется для изменения. Фактическую защиту файлов и вызовы route проверяет VERIFY.
