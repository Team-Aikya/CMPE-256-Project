# Agent entry point (all tools: Codex, Cursor, Antigravity, Claude Code)

This repo is built by 4 people, each with their own coding agent and their own slice. Follow this exactly.

1. Read [COMMON.md](COMMON.md) completely. It is the single source of truth and contains the rules.
2. Find out which member you are working for (P1, P2, P3 or P4). **If it is not clear, ask the user: "Which member are you (P1-P4)?"** Do not guess and do not start work until you know.
3. Read `pN/AGENTS.md` and `pN/TODO.md` for that member.
4. Run the session start routine: `git pull`, then `make questions MEMBER=pN`.
5. Build ONLY what `pN/TODO.md` lists, only inside `pN/`. If confused, follow the conflict protocol in COMMON.md section 9.

Never edit `core/`, `tests/`, `scripts/` or another member's folder. Ask via `questions/` instead.

You MAY write to `resources/`, but only in a subfolder you own or a new one you create, never change files others added, and log datasets in `resources/SOURCES.md` section D (full rules: COMMON.md section 4, "Writing to `resources/`").
