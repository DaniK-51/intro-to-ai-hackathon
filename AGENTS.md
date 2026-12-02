# Repository collaboration

The task, module contracts and deadlines are in the [team plan](distribution/00_TEAM_PLAN.md). This file defines commit policy.

## Branches and pushes

Changes land in `main` through a PR. Work on a feature branch (`docs/…`, `feat/…`, `fix/…`), push it, and open a PR with **Summary**, **Evidence**, and **Merge Danger** sections.

## Conventional Commits

Use [Conventional Commits](https://www.conventionalcommits.org/) and write commit messages in English.

```text
type(scope)!: imperative subject

body: why this change, wrapped at 72 chars

BREAKING CHANGE: what breaks for callers
```

- Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, and `revert`.
- Scopes: `routing`, `allocation`, `optimization`, `simulation`, `solve`, `benchmarks`, `viz`, and `repo`.
- Place `!` before the colon for a breaking contract change. Start the subject with a lowercase imperative verb, omit a terminal period, and fit the entire header within 72 characters.
- After the header, separate the body with one blank line. Wrap it at 72 characters. Explain the reason and alternatives.
- Include a `BREAKING CHANGE:` footer for any breaking contract or `!`. Use `Refs:` or `Closes:` for issue references as appropriate.
- Make one logical change per commit, including corresponding tests. Run affected tests before committing and record known limitations. Let the hosting platform generate merge commits.

```text
feat(simulation): deliver edge closure events at entry time

Van applies closures before entering an edge; an already-started
traversal finishes. Keeps the prefix driven so far.

fix(routing): include closed_edges in the path cache key

A cached path could survive a closure and be returned stale.

feat(solve)!: select candidates by distance, then makespan

BREAKING CHANGE: solve.py now picks (distance_km, makespan_minutes)
lexicographically instead of makespan first.
```
