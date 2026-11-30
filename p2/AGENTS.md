# P2 agent entry: Perception (fish detection + tracking)

You work for **P2**. Order of reading: [../COMMON.md](../COMMON.md), then [TODO.md](TODO.md).

- Build only what `p2/TODO.md` lists, only inside `p2/`. Your registry class is `p2/perception.py:Perception`.
- You do NOT compute behavior (P3), classify disease (P4), draw annotated video / UI / metrics (P1), or edit `core/` or `tests/`.
- Never import `p1`, `p3`, `p4`. Develop against the mocks: `REAL=perception make eval`.
- Session start: `git pull`, `make questions MEMBER=p2`.
- Done = `STRICT=1 make test-p2` and `make test-integration MEMBER=p2` green, plus the TODO handoff checklist.
