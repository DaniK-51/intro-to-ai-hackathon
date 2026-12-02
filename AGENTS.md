# AGENTS.md

Контекст задачи, контракты модулей и дедлайны — в [distribution/00_TEAM_PLAN.md](distribution/00_TEAM_PLAN.md). Этот файл — только политика коммитов.

## Ветки и пуш

Изменения в `main` попадают только через PR: работаем в feature-ветке (`docs/…`, `feat/…`, `fix/…`), пушим её и открываем PR с описанием по шаблону Summary / Evidence / Merge Danger.

## Commits — Conventional Commits

Каждое сообщение коммита следует [Conventional Commits](https://www.conventionalcommits.org/). Текст сообщения — по-английски: типы и scope читают инструменты и люди вне команды.

### Формат

```
type(scope)!: imperative subject

body: why this change, wrapped at 72 chars

BREAKING CHANGE: what breaks for callers
```

### Header

- **type**: `feat` | `fix` | `docs` | `test` | `refactor` | `perf` | `build` | `ci` | `chore` | `revert`.
- **scope**: модуль из плана команды: `routing`, `allocation`, `optimization`, `simulation`, `solve`, `benchmarks`, `viz`, `repo`.
- **`!`** перед двоеточием ставим, когда изменение ломает контракт модуля (сигнатуры из таблицы «Контракты между модулями»).
- **subject**: повелительное наклонение, строчные, без точки в конце (Add, Fix, Update); весь header укладывается в 72 символа.

### Body

- Пустая строка после header, перенос строк на 72 символа.
- Объясняет **почему** и альтернативы; что именно изменилось видно из diff.

### Footer

- `BREAKING CHANGE: <описание>` — всегда при `!` или ломающем изменении контракта.
- `Refs: #<issue>`, `Closes #<issue>` — по необходимости.

### Правила

- Один коммит — одно логическое изменение; тесты и код своего изменения идут вместе.
- Перед коммитом прогоняй тесты затронутого модуля; фиксируй в сообщении известные ограничения подхода.
- Merge-коммиты и авто-генерация пусть создаёт GitLab; руками пишем только содержательные сообщения выше.

### Примеры

```
feat(simulation): deliver edge closure events at entry time

Van applies closures before entering an edge; an already-started
traversal finishes. Keeps the prefix driven so far.

fix(routing): include closed_edges in the path cache key

A cached path could survive a closure and be returned stale.

feat(solve)!: select candidates by distance, then makespan

BREAKING CHANGE: solve.py now picks (distance_km, makespan_minutes)
lexicographically instead of makespan first.
```
