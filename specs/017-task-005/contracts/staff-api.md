# Сотрудники: административный API

`POST /api/access/staff` и `GET /api/access/staff` требуют действующего полного сеанса администратора и разрешения `manage_staff`. Запись также требует заголовок `Origin`, совпадающий с `PUBLIC_ORIGIN`. Cookie сеанса передаётся автоматически; клиентские поля субъекта доступа запрещены.

POST принимает JSON `login`, `initial_password`, `full_name`, `position`, `role` (`doctor` или `admin`), а для врача также `specialty`. Логин, ФИО, должность и специальность обрезаются по краям. Пароль сохраняется через общий хешер, в ответе не появляется. Для администратора специальность запрещена.

Успех POST: `201`, объект `{user_id, login, role, is_active, full_name, position, specialty}`. Для администратора `specialty` равно `null`. GET возвращает массив таких объектов. Оба ответа содержат `Cache-Control: no-store`.

Ошибки: `400 invalid_staff` при неверном JSON/полях, `401 session_required` при отсутствии сеанса, `403 password_change_required` при начальном пароле, `403 forbidden` при отсутствии права, `403 origin_forbidden` при неверном Origin, `409 login_taken` при занятом логине. Тело ошибки имеет вид `{ "error": { "code": "...", "message": "..." } }` и не содержит пароль или хеш.
