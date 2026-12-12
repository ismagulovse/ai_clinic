# TASK-013 — внутренний контракт проверки полиса (предложение)

```python
PolicyState = Literal["unknown", "active", "inactive", "error"]

@dataclass(frozen=True)
class PolicyCheckRequest:
    policy_id: int
    policy_type: Literal["oms", "dms"]
    policy_number: str

@dataclass(frozen=True)
class PolicyCheckResult:
    status: PolicyState
    checked_at: datetime  # naive UTC для MySQL DATETIME
    source: str             # например, educational-format-v1
    reason: str | None      # обязательно непустая при error

class PolicyVerifier(Protocol):
    source: str
    def verify(self, request: PolicyCheckRequest, now: datetime) -> PolicyCheckResult: ...

def refresh_policy_check(
    db: Session, request: PolicyCheckRequest, verifier: PolicyVerifier, now: datetime
) -> PolicyCheckResult: ...
```

`EducationalFormatVerifier` возвращает `unknown` для номера, допустимого по TASK-012, и `error/invalid_policy_number` для недопустимого входа, не выполняя HTTP/DNS/SDK вызовов. Учебная проверка формата никогда не возвращает `active` и не означает действующий договор страхования. Для контрактных тестов сценарный адаптер через тот же Protocol воспроизводит четыре состояния; исключение адаптера оркестратор преобразует в `error/adapter_unavailable`, а не в `inactive`.

`refresh_policy_check` получает существующую транзакцию, блокирует строку по `policy_id`, сверяет тип и номер, проверяет результат адаптера, записывает только `insurance_policy.check_status`, `checked_at`, `check_source`, возвращает результат и не вызывает `commit`/`flush` за владельца транзакции. Неизвестное состояние, пустая причина `error` и пустой/слишком длинный источник отклоняются до мутации. Для отсутствующей или несовпадающей строки — типизированный `PolicyNotFoundOrMismatch` без раскрытия чужого полиса. Детали ошибки адаптера не сохраняются: схема не содержит `check_error_reason`; `reason` живёт в результате вызова. Если студент потребует исторический журнал причин, до кода нужен отдельный план миграции.

`appointment.policy_status_at_booking` и `appointment.policy_checked_at` — снимок момента бронирования; текущая проверка полиса не обновляет записи. TASK-014 не должен считать `unknown` запретом, пока принятое учебное правило TASK-012 проверяет формат и принадлежность. Изменение этого правила требует отдельного решения студента.
