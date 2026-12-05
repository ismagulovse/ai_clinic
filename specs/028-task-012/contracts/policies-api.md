# TASK-012 — контракт полиса (предложение)

Только собственный пациент с полным серверным сеансом TASK-007. Модуль `scheduling` владеет данными, `access` предоставляет личность и после решения студента guard-действия `patient:read_policy`/`patient:manage_policy`. Все ответы с номером имеют `Cache-Control: no-store`; cookie HttpOnly и номер не пишутся в URL/логи.

| Операция | Запрос | Успех | Ошибки |
|---|---|---|---|
| `GET /api/scheduling/policies` | без `patient_id` | `200 {policies:[{policy_id,policy_type,policy_number,insurer_name,check_status}]}` только свои, стабильный порядок по ID | `401 session_required`, `403 password_change_required/role_forbidden`, `503 policy_unavailable` |
| `POST /api/scheduling/policies` | `{policy_type:'oms'|'dms',policy_number:string,insurer_name:string}` | `201` новая или `200` свой точный повтор, одинаковая форма `{policy_id,policy_type,policy_number,insurer_name,check_status}`; у новой строки статус `unknown`, у повтора сохраняется уже существующий статус | `400 invalid_policy_type/invalid_policy_number/invalid_insurer_name`, `401/403`, `409 policy_conflict` для глобальной тройки другого владельца без раскрытия владельца, `503 policy_unavailable` |

Для `400` тело `{"error":{"code":"invalid_policy_number","message":"Номер полиса должен содержать только цифры"}}` (аналогично для других полей). Для `409` единое безопасное сообщение без имени/ID другого пациента. Ошибка не меняет существующую строку. JSON с `patient_id`/`policy_id` в POST отвергается как лишнее поле, не используется для выбора владельца. После нормализации пустой номер и любой символ вне ASCII `0`–`9` отвергаются; `0012 3456` становится `00123456`. Полис хранится строкой, тип API lowercase, UI подписи «ОМС»/«ДМС».

## Внутренний контракт для TASK-014

```python
@dataclass(frozen=True)
class PolicyFormatEligibility:
    policy_id: int
    patient_id: int
    format_valid: Literal[True]
    insurer_confirmed: Literal[False]

def check_policy_for_booking(
    db: Session, patient_id: int, policy_id: int
) -> PolicyFormatEligibility: ...
```

Вызов выполняется с переданной транзакцией TASK-014; без полиса, с чужим полисом, неверным типом или форматом бросает один безопасный `PolicyNotUsable` без сведений о владельце. Он не меняет `insurance_policy.check_status` и не объявляет `unknown` активным. Бронирование отдельно проверяет сеанс, согласия, слот и остальные условия; эта функция не создаёт appointment и не отправляет запрос страховщику. Если TASK-013 установит иное принятое правило статуса до TASK-014, согласовать контракт до кода бронирования.
