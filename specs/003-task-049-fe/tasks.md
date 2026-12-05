# Tasks: TASK-049-FE — клиентский каркас

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [contracts/status-ui.md](contracts/status-ui.md), [quickstart.md](quickstart.md).
**Source**: [TASK-049-FE](../../Lab-3/Задачи/TASK-049-FE.md), часть исходной [TASK-049](../../Lab-3/Задачи/TASK-049.md).
**Dependencies**: TASK-073 завершена; TASK-049-BE владеет API-контрактом; TASK-049-DOCKER использует готовую сборку клиента.
**Status**: план утверждён студентом; исполнение шагов начинается.

## Phase 1: Setup

- [x] T001 Зафиксировать явное подтверждение плана в `.ai-log/TASK-049-FE.md` до правок реализации; сверить `GET /api/health` с результатом TASK-049-BE перед интеграционной проверкой.
- [ ] T002 [US1] Создать `frontend/package.json`, `package-lock.json`, `.gitignore`, `.env.example`, `README.md`, `index.html`, `tsconfig.json`, `vite.config.ts`; `npm ci` и `npm run dev` воспроизводимы на чистом окружении.
- [ ] T003 [US1] Создать `frontend/src/main.tsx`, `App.tsx`, `styles.css`; открыть базовую страницу в браузере на 360 и 1280 px без горизонтальной прокрутки и предметных форм.

**Checkpoint US1**: критерии TASK-049-FE 1 и 5; сборка/проверка типов из критерия 2 доступны.

## Phase 2: состояние API

- [ ] T004 [US2] Добавить тест `frontend/src/tests/health.test.ts` на HTTP 200/503, network, HTTP 500 и неверный JSON по [контракту](contracts/status-ui.md); убедиться, что до реализации тест падает.
- [ ] T005 [US2] Создать `frontend/src/config.ts` и `api/health.ts`: same-origin `/api/health` по умолчанию, необязательный `VITE_API_BASE_URL`, проверка HTTP-кода и тела, безопасные типизированные состояния. Тест T004 проходит.
- [ ] T006 [US2] Добавить `frontend/src/tests/App.test.tsx` на загрузку, три сообщения отказа, повторную проверку и защиту от позднего ответа; убедиться, что до реализации тест падает.
- [ ] T007 [US2] Создать `components/HealthStatus.tsx`, обновить `App.tsx` и `styles.css`; тест T006 проходит, все состояния имеют текст и семантику для читателя экрана.

**Checkpoint US2**: критерии 3–4; API и БД показаны раздельно, ложного успеха при 503 нет.

## Phase 3: проверки и ревью

- [ ] T008 [US3] Добавить `frontend/src/tests/setup.ts` и npm scripts; зафиксировать в `README.md` команды установки, сборки, тестов, проверки типов и локальный proxy. Проверить 5 критериев по [quickstart](quickstart.md).
- [ ] T009 Запустить в порядке конституции `npm run build` → `npm test -- --run` → совместную проверку с BE → `npm run typecheck` → `policy-check`; записать фактические команды, версии и ограничения в `.ai-log/TASK-049-FE.md`.
- [ ] T010 Коммит с `TASK-049-FE`, независимый `code-review`, решения студента по замечаниям и повторные проверки.
- [ ] T011 После полного выполнения критериев 1–5 и итоговой приёмки студента слить `feature/TASK-049-FE` в `main`; исходную TASK-049 ещё не закрывать без Docker.

## Dependencies and Execution Order

T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009 → T010 → T011. Тесты T004/T006 пишутся до реализации соответствующего кода, а контракт проверяется до T005. Если BE не готова, T009 фиксирует совместную проверку как открытую и не заменяет её mock-тестом.

Параллельная подготовка BE и FE допускается, но реализация вызова статуса опирается на согласованный контракт. Docker идёт после клиентских команд сборки и серверных команд запуска. Каждый deliverable проходит отдельное ревью и приёмку.
