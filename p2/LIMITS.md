# P2 perception limitations

The perception stage uses offline classical detectors and an optional fish-only
ONNX model for crowded side-view footage. The default combines
HSV color saliency with a constrained slow-learning MOG2 fallback and a contour
filter. A stable-camera side-view branch uses sampled temporal background
subtraction when static decoration overwhelms the default.
It splits a large concave dark contour only when two separate dark cores are
visible; fully overlapping fish can still remain in one box.
The optional model is pretrained on other data, not calibrated against labeled
fish boxes from these Mixkit or FHA clips. Neither path is production-grade.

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
- The seed benchmark records 8 ID switches across 10 clips (mean 0.8),
  within the P2-04 target of at most 2 per clip. All ten seed clips
  have a track count within one of ground truth. Splitting touching orange
  contours and rebalancing tracker association restored the seed
  `erratic_swimming` alert under `REAL=perception,behavior,fusion` and
  `REAL=all` (seed F1 1.0). The erratic fish still has some ID switches;
  its longest correctly associated track is long enough for P3's gate.
- Six healthy side-view Mixkit clips were checked. The local median-background
  branch activates only for stable cameras with crowded classical proposals.
  On `mixkit_10274`, it changes the full-clip output from 73 fragmented track
  IDs to 2. At frame 50, both boxes cover visible lionfish rather than rocks
  or fin pieces (`data/p2/mixkit_10274_current_frame50.jpg`). A synthetic
  decorated tank with no fish returns no tracks, while the same tank with one
  moving fish returns one track. This branch can miss a fish that stays in
  the same place throughout the reference period, since it becomes part of
  the median background.
- The fish-only YOLO-Worldv2 ONNX model, built with `python -m
  p2.prepare_world_weights`, handles crowded side-view scenes when the
  temporal branch is not suitable. It changes full-clip track IDs on
  `mixkit_10051` from 105 to 29 and `mixkit_14490` from 126 to 6. On
  frame 50, 10051 has seven boxes mostly on fish instead of dozens on
  rocks and wood; some visible fish are still missed or only partly boxed.
  On 14490, four boxes are on small fish instead of plants. See
  `data/p2/mixkit_10051_current_frame50.jpg` and
  `data/p2/mixkit_14490_current_frame50.jpg`. Track fragmentation remains
  especially on 10051; 29 IDs must not be interpreted as 29 fish. The
  model-backed run has no alerts on all six healthy Mixkit clips, but this
  is a false-alarm check, not evidence of detection recall. The local ONNX
  file is gitignored; a clean clone must run the documented builder, or
  it falls back to classical detection, which leaves 14490 falsely alarming.
  Crowded scenes use a 0.10 confidence cutoff for better fish coverage;
  less crowded scenes use 0.12 to suppress a stationary false box that
  otherwise raises a `lethargy` alert on 4021. Camera alignment plus
  temporal differencing and two other public fish
  detectors were tried; they missed fish, so they were rejected.
- A closer manual check of `mixkit_10051` had found boxes on reflection and
  rock at frame 0. The new size filter activates only when confident model
  boxes show that fish in the crowded scene are large; it rejects proposals
  smaller than 12% of their median area. A clearly large fish track may also
  survive with four strong detections instead of five, which restores a
  second real fish box at frame 0 without reviving the small rock boxes.
  The two surviving first-frame boxes cover fish. The tracker now keeps
  strong, large model boxes that overlap two predicted fish positions;
  that restores two fish boxes at frame 50 and the large foreground fish
  box at frame 100. Weak or small ambiguous proposals still get suppressed.
  See `data/p2/mixkit_10051_current_frame0.jpg` and the frame-50 and
  frame-100 images.
  Some real fish still lack lasting tracks or complete boxes, and identity
  switches remain possible. P2 now skips interpolated boxes across large
  jumps between observations in this crowded mode, since those boxes can
  appear to float through the background. At frame 50 P2 has seven current boxes, but the P1
  annotated video displays ten because its renderer can hold three older
  boxes for up to 1.5 seconds. A lingering box is a display/track-gap effect;
  any box on rock or reflection is a P2 false detection. Zero health alerts
  do not establish accurate fish identities or complete fish coverage.
- `mixkit_4021` uses the ONNX model too: 19 track IDs instead of 25 with
  classical detection. Frame 50 shows boxes around two large fish and a
  partial fish at the right edge; one small bottom-left plant area is still
  falsely boxed. This short false box did not produce a full-pipeline alert.
  See `data/p2/mixkit_4021_current_frame50.jpg`.
- Mixkit has no fish-box or ID labels, so real detector precision and
  identity accuracy cannot be scored. The FHA `pose_label` folder is
  unavailable locally. Additional labeled images would be required to
  measure and improve real tracking accuracy reliably.
- The ten FHA-MTT clips are unlabeled in the local benchmark. The separate FHA-MTT `pose_label` folder
  is not present in this checkout, and its source-frame to crop mapping has
  not been verified. We measured robustness and visual examples, not real-video
  detection recall, ID accuracy, or disease/behavior accuracy.

P3 and P4 can consume the `TrackSet` through `REAL=perception` and the shared
pipeline. Per-clip outputs are generated in `data/p2/<clip_id>.json` by
`python -m p2.eval_tracking`; those files and screenshots are gitignored and
must be regenerated locally. P3 should not evaluate surface or bottom
behavior in the top-down FHA view. P4 should treat merged/partial boxes as
weak crops and inspect snapshots before interpreting visual findings.

