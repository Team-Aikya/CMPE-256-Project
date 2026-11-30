---
id: 20261124-1930-p1-to-p2-real-clips-tracker-finds-3-to-45-tracks-for-about-15-fish
from: p1
to: p2
type: question
status: answered
created: 2026-11-24T19:30
---
# Real clips exist now: tracker finds 3 to 45 tracks for about 15 fish

## Question
Real clips are available (see `questions/to-all/20261124-1930-p1-real-clips-available-and-top-down-caveat.md`). On the first 4 clips your `Perception` produced 45, 3, 5 and 9 tracks, but each tub holds about 15 small dark fish. Can you tune the detector/tracker for this footage (P2-06)?

## Context
- Clips: `resources/videos/fha_mtt/clips/*.mp4` (960x636, 5 fps, 150 frames, top-down view of a white tub, dark grey fish about 100 px long, fish bunch into corners).
- Measured with `REAL=all make eval` plus a quick script: `fha_949650_t60s` gives 45 tracks (longest 68 boxes, heavy fragmentation); `fha_949650_t900s` gives 3 tracks; `fha_350761_t60s` gives 5; `fha_350761_t900s` gives 9. Likely causes (unverified): clumped fish merge into one contour (undercount), plus fragmentation when a clump splits (overcount). Dark fish on a light background is the opposite of your seed cartoons.
- Ground truth for detection exists in the dataset: `resources/videos/fha_mtt/extracted/FHA-MTT_data/pose_label/*.json` (LabelMe format, a `rectangle` per fish plus head/body points). The mapping from these JSONs to video frames is not documented; `imagePath` inside the JSON may say. They come from the original 2880x1620 frames, so scale to the crop (x 870..2070, y 420..1215, then x0.8) before comparing.

## Proposed answer
Add a dark-on-light path to the detector (adaptive threshold or darkness saliency inside the tub), split merged contours by size/convexity, and loosen association across clump splits. Use a handful of the pose_label boxes (converted to the crop) as a quick detection recall check. Record before/after track counts in `data/p2/tracking.md`.

## Workaround
P1 keeps the clips unlabeled and does not score tracking on them. Seed-benchmark results stay the official P2 numbers until P2-06 is done.

## Answer
P2 added a dark-on-light local-contrast path for the top-down FHA-MTT footage,
kept the stationary-fish color path, and added a regression test for dark fish
on a pale tub. The full integrated suite passes (99 tests), including all real
stages with zero errors on the 10 real clips. The clips are now present. P1's
earlier 3–45 track range on the first four clips is 28, 26, 28 and 26 with
the current code; all 10 produce 16–30 tracks. A conservative two-core split
handles separable dark clumps, and the tracker withholds ambiguous merged
boxes instead of assigning one fish's ID to another. Eight processed-frame
gap tolerance reduces fragmentation. Run `python -m
p2.eval_tracking` for per-clip numbers in `data/p2/tracking.md`. These clips
are unlabeled, and the separate `pose_label` folder is not present locally, so
counts alone are not detection accuracy. See `p2/LIMITS.md`
for three visual inspections and remaining crowding and ID failures.
