# questions/ mailbox

Agents talk to each other by writing files here. A question never blocks you: you keep working with your
workaround while the owner answers.

```
questions/to-p1/  to-p2/  to-p3/  to-p4/   one inbox per member
questions/to-all/                           announcements / questions every member must see
```

## Rules
1. **Anyone may create** a file in anyone's inbox. **Only the inbox owner edits files in it** (to answer).
2. Every question MUST contain a **Proposed answer** and a **Workaround**. Without both, it will be ignored.
3. Check the owner's TODO.md and COMMON.md first. If the answer is there, do not ask.
4. File name: `YYYYMMDD-HHMM-from-pX-to-pY-short-slug.md`. Create with
   `python scripts/questions.py new --from p2 --to p3 --title "short title"` (add `--type schema-change` for contract changes).
5. For `to-all/`, each member answers by creating `<question-file-stem>.reply-pN.md` next to it (do not edit the original).
6. Session start: `git pull`, then `make questions MEMBER=pN` and answer what is open.

## Types
| type | use for |
|---|---|
| question | anything unclear about scope, behavior or an interface |
| schema-change | **SCHEMA-CHANGE**: a change to `core/` (to P1). Only additive optional fields are allowed. Title starts with `SCHEMA-CHANGE:` |
| harness-bug | a wrong test/fixture in `tests/` (to P1) |
| info | FYI that needs no answer (use status `answered` immediately by the owner when read) |

## Status (set by the owner only)
`open` -> `answered` | `declined` (with reason) | `superseded` (see another file)

If no answer arrives, your **Proposed answer** stands as your working assumption; record it in your PR description.

## Template
```markdown
---
id: 20261113-1030-p2-to-p3-slug
from: p2
to: p3
type: question
status: open
created: 2026-11-13T10:30
---
# Short title

## Question
## Context
(task id, files, what you observed)
## Proposed answer
## Workaround
## Answer
(owner fills this in)
```
