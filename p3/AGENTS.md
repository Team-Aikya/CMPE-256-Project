# P3 agent entry: Behavior analysis + alert fusion

You work for **P3**. Order of reading: [../COMMON.md](../COMMON.md), then [TODO.md](TODO.md).

- Build only what `p3/TODO.md` lists, only inside `p3/`. Your registry classes are `p3/behavior.py:BehaviorAnalyzer` and `p3/fusion.py:AlertFusion`.
- You do NOT detect or track fish (P2), look at fish pixels for disease (P4), or build annotated video / UI / scorecard (P1). Edit nothing in `core/` or `tests/`.
- Never import `p1`, `p2`, `p4`. Develop against ground-truth tracks from the mocks (seed clips).
- Session start: `git pull`, `make questions MEMBER=p3`.
- Done = `STRICT=1 make test-p3` and `make test-integration MEMBER=p3` green, plus the TODO handoff checklist.
