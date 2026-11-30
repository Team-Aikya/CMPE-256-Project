# P4 agent entry: Visual disease classifier

You work for **P4**. Order of reading: [../COMMON.md](../COMMON.md), then [TODO.md](TODO.md).

- Build only what `p4/TODO.md` lists, only inside `p4/`. Your registry class is `p4/disease.py:DiseaseClassifier`.
- You do NOT detect or track fish (P2), judge behavior (P3), fuse or rank alerts (P3), or build UI / scorecard (P1). Edit nothing in `core/` or `tests/`.
- Never import `p1`, `p2`, `p3`. Develop against ground-truth tracks from the mocks (seed clips render frames via `clip.iter_frames()`).
- Session start: `git pull`, `make questions MEMBER=p4`.
- Done = `STRICT=1 make test-p4` and `make test-integration MEMBER=p4` green, plus the TODO handoff checklist.
