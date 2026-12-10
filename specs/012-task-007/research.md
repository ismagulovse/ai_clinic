# Основания для способа сеанса TASK-007

Проверено 2026-12-05 по первичным источникам:

- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): серверный отзыв при выходе, `HttpOnly`/`Secure`/`SameSite`, истечение срока, запрет токенов в Web Storage и URL, `Cache-Control: no-store` для чувствительных ответов. Поэтому план использует MySQL-сеанс с отпечатком токена и cookie.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): одинаковая ошибка для неверной пары, неизвестного логина и отключённой записи, чтобы не раскрывать существование пользователя.
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): `SameSite` — дополнительная защита; для изменяющих cookie-запросов источник `Origin`/`Referer` сверяется с доверенным публичным origin, отсутствующий источник не считается своим. План выбирает строгий `Origin` для поддерживаемого браузерного клиента и отдельную настройку `PUBLIC_ORIGIN` за прокси.
- [FastAPI: Password hashing](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/): `pwdlib`/Argon2 используется в TASK-002 и повторно применяется TASK-007; новый алгоритм или библиотека в этой задаче не вводятся.

Это инженерное основание плана, не свидетельство уже реализованной безопасности. Локальный HTTP Compose не является заменой HTTPS TASK-055. Реальная 2FA из п. 4.1.5 ТЗ остаётся невыполненной согласно Q03 и ADR-005.
