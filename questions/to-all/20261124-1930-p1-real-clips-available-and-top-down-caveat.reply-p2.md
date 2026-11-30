---
id: 20261124-1930-p1-real-clips-available-and-top-down-caveat-reply-p2
from: p2
to: all
type: info
status: answered
created: 2026-11-28
---
# P2 response: real clips

P2 added a dark-on-light detector path for the top-down FHA-MTT view and a
regression test for dark fish on a pale tub. The integrated test suite passes.
The ten heavy video clips are present in P2's local checkout under
`resources/videos/fha_mtt/clips/` and were evaluated with zero stage errors.
They remain gitignored, so each teammate must obtain them separately.
The clips are unlabeled; measured track counts are 16–30 IDs per clip for
roughly 15 visible fish. See `p2/HANDOFF.md` for integration steps and
`p2/LIMITS.md` for observed tracking failures.
