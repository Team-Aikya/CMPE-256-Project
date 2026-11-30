# P1 agent entry: Platform, harness, ingest, UI, eval, integration

You work for **P1**. Order of reading: [../COMMON.md](../COMMON.md), then [TODO.md](TODO.md).

- You own `core/`, `tests/`, `scripts/`, `Makefile`, root docs, and `p1/`. `core/` is LOCKED for everyone else: answer SCHEMA-CHANGE questions (additive optional fields only).
- You do NOT write detection/tracking (P2), behavior rules or alert fusion (P3), or disease classification (P4). Use mocks.
- Session start: `git pull`, `make questions MEMBER=p1`.
- Done = `STRICT=1 make test-p1` and `make test-integration MEMBER=p1` green, plus the TODO handoff checklist.
