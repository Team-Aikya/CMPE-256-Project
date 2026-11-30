# P2 perception limitations

The current detector is an offline classical baseline. It combines HSV color
saliency with a constrained slow-learning MOG2 fallback and a contour filter.
It splits a large concave dark contour only when two separate dark cores are
visible; fully overlapping fish can still remain in one box.
It is not a trained fish detector and should not be treated as production-grade.

Known risks to check on real clips:

- Fish whose color is close to the water/background can be missed.
- Strong reflections, glare, bubbles, plants, or decorations can create false
  detections.
- Fish that overlap without separable dark cores can be merged into one contour
  and may receive one ID. Bright patches or shadows can also make an apparent
  second core, so split boxes are lower confidence.
- Very small, distant, or heavily occluded fish may be filtered by area.
- Abrupt camera motion or lighting changes can temporarily disturb MOG2.
- Long occlusions can end a track and cause a new ID after the gap limit.
  Ambiguous merged boxes are withheld from both tracks; positions inside the
  short gap are interpolated at reduced confidence and may be inaccurate.
- The seed cartoons are much cleaner than real aquarium footage; seed scores do
  not represent real-world accuracy.
- FHA-MTT top-down clips have been checked. On `fha_949650_t60s` at 0 s, the
  upper-right cluster now separates into two boxes, but another overlap there
  and fish along the walls still lack reliable boxes. Screenshots:
  `data/p2/fha_949650_t60s_checked.jpg` (earlier unsplit result) and
  `data/p2/fha_949650_t60s_current.jpg` (current result).
- On `fha_949650_t900s` at 0 s, the upper-right cluster merges several fish
  and several fish along both tub walls lack boxes. Screenshot:
  `data/p2/fha_949650_t900s_current.jpg`.
- On `fha_350761_t60s` at 0 s, several crowded fish at lower left get
  overlapping boxes and one at upper right is missed. Screenshot:
  `data/p2/fha_350761_t60s_current.jpg`.
- Full-clip track counts range from 16 to 30 for roughly 15 visible fish;
  these include ID fragmentation and cannot be interpreted as fish counts.
- The seed benchmark records 11 ID switches across 10 clips (mean 1.1),
  within the P2-04 target of at most 2 per clip. All ten seed clips
  have a track count within one of ground truth.
- The ten real clips are unlabeled. The separate FHA-MTT `pose_label` folder
  is not present in this checkout, and its source-frame to crop mapping has
  not been verified. We measured robustness and visual examples, not real-video
  detection recall, ID accuracy, or disease/behavior accuracy.

P3 and P4 can consume the `TrackSet` through `REAL=perception` and the shared
pipeline. Per-clip outputs are generated in `data/p2/<clip_id>.json` by
`python -m p2.eval_tracking`; those files and screenshots are gitignored and
must be regenerated locally. P3 should not evaluate surface or bottom
behavior in this top-down view. P4 should treat merged/partial boxes as weak
crops and inspect snapshots before interpreting visual findings.

