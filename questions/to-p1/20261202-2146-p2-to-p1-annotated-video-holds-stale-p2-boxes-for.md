---
id: 20261202-2146-p2-to-p1-annotated-video-holds-stale-p2-boxes-for
from: p2
to: p1
type: question
status: open
created: 2026-12-02T21:46
---
# Annotated video holds stale P2 boxes for 1.5 seconds

## Question
Can the annotated-video renderer stop showing old P2 boxes for up to 1.5
seconds after their last track sample? Those boxes appear detached from fish
in the crowded Mixkit demo even when P2's current detections are on fish.

## Context
P2-06, `p1/render.py:_TrackIndex.at`, `mixkit_10051` at 10 fps. P2 processes
every second frame. With the latest P2 size filter and interpolation guard,
frame 50 has five current boxes, but
`p1.cli analyze real:mixkit_10051 --real perception` displays nine;
four are last boxes from older track samples. The renderer uses
`MAX_GAP_S = 1.5`, so after a fish moves away an old box can remain on rock
or empty water. At frame 100, it displays seven boxes versus four current P2
boxes. P2's actual false-object detections were reduced separately; this
remaining display issue belongs to P1's renderer.

## Proposed answer
Use a short display hold tied to the P2 sample interval (about 0.2 seconds
on this clip), or draw interpolated boxes only where a track has a valid
later sample. Do not display a last box for 1.5 seconds after the track ends.
Please preserve the useful hold for mock tracks if their frame cadence needs
it, and test the frame count and drawn boxes on sampled frames.

## Workaround
P2 filters tiny model proposals in large-fish scenes and supplies exact
per-frame `TrackSet` boxes. Teammates can inspect `data/p2/<clip_id>.json` or
the `p2.eval_tracking` screenshots to distinguish current P2 detections from
boxes retained only by the renderer.

## Answer
(owner fills this in, then sets status: answered | declined | superseded)
