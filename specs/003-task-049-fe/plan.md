# Implementation Plan: TASK-049-FE — клиентский каркас

**Branch**: `feature/TASK-049-FE` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)
**Input**: [TASK-049-FE](../../Lab-3/Задачи/TASK-049-FE.md), исходная [TASK-049](../../Lab-3/Задачи/TASK-049.md), [impact.md](impact.md).
**Status**: план утверждён студентом; реализация начинается после фиксации решения в журнале.

## Summary

Создать минимальный клиент React/TypeScript/Vite, который на компьютере и телефоне показывает фактическую доступность API и тестовой MySQL по контракту сервера TASK-049-BE. Клиент конфигурирует адрес API вне исходного кода и служит каркасом будущих экранов; предметные функции не входят.

## Technical Context

**Language/Version**: TypeScript 7.0.2, Node.js 24.22.2.
**Primary Dependencies**: React/React DOM 19.3.1, Vite 8.4.1, `@vitejs/plugin-react` 6.3.1; Testing Library React 16.3.3, Vitest 5.1.2, jsdom 31.0.1. Версии и источники — [research.md](research.md) и [стек](../../.specify/memory/stack.md); lockfile фиксирует транзитивные пакеты.
**Storage**: нет; браузер не обращается к MySQL и не хранит медицинские данные.
**Testing**: `npm ci`, `npm run build`, `npm test -- --run`, `npm run typecheck`; ручная проверка viewport 360/1280 px.
**Target Platform**: современные настольные и мобильные браузеры; локальный Vite dev server и будущий контейнер TASK-049-DOCKER.
**Project Type**: браузерный клиент одного серверного приложения.
**Performance Goals**: количественные показатели для каркаса не заданы; статус обновляется по запросу пользователя, без фонового частого опроса.
**Constraints**: не добавлять регистрацию, вход, медицинские данные, офлайн-кэш или роли; не помещать реквизиты БД в браузер; локальный HTTP не закрывает TASK-055.
**Scale/Scope**: одна базовая страница и безопасный API-клиент. Бизнес-экраны — будущие задачи.

## Constitution Check

| Принцип | Решение | Состояние |
|---|---|---|
| I. Студент владеет результатом | Код только после явного подтверждения этого плана; материалы прежних ЛР неизменны | Подготовлено |
| II. Прослеживаемость | Spec/plan/tasks/журнал ссылаются на TASK-049-FE и исходную TASK-049; BE — владелец статуса, Docker — потребитель сборки | Подготовлено |
| III. Анализ до кода | [impact.md](impact.md) включает компоненты, интерфейсы, файлы, проверки, ADR и риски | Выполнено |
| IV. Проверки | Сборка → unit → применимые интеграционные → статический анализ → `policy-check`; результаты записать в журнал | Запланировано |
| V. Ревью и приёмка | Коммит `TASK-049-FE`, независимое ревью и решение студента до слияния | Запланировано |

Противоречий с конституцией нет. Сверить контракт BE после слияния её ветки до реализации вызова статуса. Docker-план согласует same-origin proxy `/api/` на `backend:8000`.

## Project Structure

### Documentation

```text
specs/003-task-049-fe/
  spec.md, impact.md, research.md, plan.md, tasks.md,
  contracts/status-ui.md, quickstart.md, checklists/requirements.md
.ai-log/TASK-049-FE.md
```

### Source Code после подтверждения

```text
frontend/
  package.json, package-lock.json, .gitignore, .env.example, README.md
  index.html, vite.config.ts, tsconfig.json
  src/
    main.tsx, App.tsx, styles.css, config.ts
    api/health.ts
    components/HealthStatus.tsx
    tests/setup.ts, tests/App.test.tsx, tests/health.test.ts
```

`config.ts` читает только `VITE_API_BASE_URL` (необязательный origin без реквизитов), `api/health.ts` владеет запросом и проверкой ответа. `HealthStatus.tsx` отображает типизированное состояние, `App.tsx` управляет загрузкой и повторным запросом. `vite.config.ts` проксирует `/api` на `API_PROXY_TARGET` либо `http://127.0.0.1:8000` в локальной разработке. В Compose другой контейнер проксирует тот же путь, поэтому клиентская сборка не зависит от внутреннего имени backend.

## Interface and State

Вход: `GET /api/health` по [контракту](contracts/status-ui.md). `fetchHealth(signal?: AbortSignal): Promise<HealthState>` возвращает только `healthy`, `database_unavailable`, `server_unavailable`, `invalid_response` с безопасным текстом. HTTP 503 не превращается в `healthy` из-за поля `api=ok`. Неверный JSON или поля не отображаются как успех. При повторном запросе предыдущий `AbortController` отменяется, состояние становится `loading`; поздний ответ игнорируется. Значение URL API не выводится на странице.

Рендеринг использует семантические заголовки, текст статуса и кнопку «Повторить проверку». Цвет — дополнительный сигнал; статус доступен текстом/`role="status"` или `role="alert"`. CSS mobile-first без горизонтальной прокрутки на 360 px, с удобной шириной карточки на 1280 px.

## Implementation Order

1. Студент подтверждает план; решение записывается в `.ai-log/TASK-049-FE.md` до изменения `frontend/`.
2. Создать `package.json` с точными версиями, `package-lock.json`, Vite/TS-конфигурацию, базовую страницу и README. Проверить `npm ci`, `npm run dev`, `npm run build`.
3. Добавить API-конфигурацию и `fetchHealth` с unit-тестами 200, 503, network/500/malformed; тесты сначала падают на отсутствии реализации, затем проходят.
4. Добавить `HealthStatus` и `App` с загрузкой, повторами и защитой от старого ответа; проверить компоненты тестами.
5. Проверить реальные ответы BE, viewport 360/1280 и отсутствие секретов; выполнить проверки в порядке конституции, `policy-check`, журнал и коммит.
6. Провести независимое ревью, принять/отклонить замечания по решению студента, перепроверить исправления. Слияние только после итоговой приёмки.

## Validation

Сценарии и команды — [quickstart.md](quickstart.md). Пока BE не слита, mock-тесты проверяют контракт, но совместная работа с настоящим сервером остаётся непроверенной. Если Node/npm или браузер недоступны, соответствующий критерий не закрывается фиктивной отметкой. Объём исходной TASK-049 остаётся открытым до FE, BE и Docker вместе.

## Complexity Tracking

Дополнительных сервисов, маршрутизатора страниц и состояния предметных данных нет. Отступлений от конституции нет.
