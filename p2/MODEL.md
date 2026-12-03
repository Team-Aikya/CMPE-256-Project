# Optional fish model for crowded side-view tanks

After `make setup`, run this once from the repository root while online:

```sh
.venv/bin/python -m p2.prepare_world_weights
```

To compare the next larger checkpoint locally, run
`.venv/bin/python -m p2.prepare_world_weights --size m`. It writes
`p2/weights/fish_world_m.onnx` without replacing the default `s` model.

This downloads the public `yolov8s-worldv2.pt` checkpoint, sets its single
open-vocabulary class to `fish`, exports an OpenCV-compatible ONNX model to
`p2/weights/fish_world.onnx`, and deletes the temporary build environment.
The resulting file is about 48 MB and is gitignored. Runtime inference needs
only the normal project dependencies; the builder installs its pinned export
dependencies in an isolated temporary environment. Rerun with `--force` to
rebuild. Check `TrackSet.meta["detector"]` or `data/p2/tracking.md` to confirm
`world_fish_onnx` on crowded side-view clips.

The model is selected only for side-view clips with many classical proposals
and no stable temporal-background option. Other clips use the classical or
temporal detector. A missing or unreadable ONNX file falls back to classical
detection, which is less reliable on the busy Mixkit tanks. For reproducible
Mixkit results, every teammate needs the model file or must run the builder.
In crowded scenes where confident boxes show that fish are large, P2 drops
tiny model proposals relative to the median fish box size. This suppresses
small rock/reflection boxes on `mixkit_10051`. Small-fish scenes do not use
that size filter. A clearly large, high-confidence fish can survive a short
four-detection track when crowding interrupts it; weak short clutter is still
discarded. It is still possible to miss fish or swap their IDs.
In those crowded scenes P2 also avoids interpolating boxes when two
observations are more than 0.12 apart in normalized image coordinates;
the observed boxes remain available to downstream stages.

Source: [Ultralytics YOLO-World documentation](https://docs.ultralytics.com/models/yolo-world/)
and the [official YOLO-World research repository](https://github.com/AILab-CVC/YOLO-World).
The checkpoint is obtained by the pinned Ultralytics package from its public
release assets. The research implementation is GPL-3.0; Ultralytics' package
uses AGPL-3.0. The model is not committed or redistributed by this repository.
Review those upstream terms before distributing an exported model or a
product that uses it. This is a prototype research dependency, and its fish
boxes have not been scored on labeled Mixkit or FHA frames.

## Local `s` versus `m` comparison (2026-12-02)

Both fish-prompted ONNX exports ran on the same 8 GB Apple M2 laptop at
640-pixel input, with the same P2 tracker and thresholds. The `m` file is
107 MB versus 48 MB for `s`. The combined sequential run peaked at about
466 MB resident memory with no swap, so `m` fits on this laptop. Local
per-frame comparison images and serialized tracks are in
`data/p2/size-benchmark/` (gitignored). The model was temporarily selected
by setting `p2.config.WORLD_MODEL_FILE` in the benchmark process; the
project default was not changed.

- `mixkit_10051` (100 processed frames): `s` took 10.1 s and produced 26
  track IDs; `m` took 26.0 s and produced 39. The larger model boxed more
  visible fish in checked frames, but also made more short tracks (13 under
  10 boxes versus 7), a sign of extra churn rather than proven ID accuracy.
- `mixkit_14490` (95 frames): `s` took 9.5 s with 6 IDs; `m` took 25.7 s
  with 12 IDs. Checked fish boxes were similar, while `m` additionally
  boxed a plant leaf in frame 100.
- `mixkit_4021` (77 frames): `s` took 7.7 s with 19 IDs; `m` took 20.7 s
  with 18 IDs. `m` found some fish missed by `s`, but it also boxed more
  background specks and plant areas in checked frames.

Across those three clips, `s` processed 272 sampled frames in 27.4 s
(about 9.9 frames/s); `m` took 72.3 s (about 3.8 frames/s), below P2's
5 frames/s CPU target. **Keep `s` as the default** for the current
pipeline. The extra detections from `m` do not justify its added false
boxes, track churn, and CPU cost here. A `REAL=all` pipeline check with `m`
still produced no alerts or errors on these three healthy clips, as did
the existing `s` run; that result does not measure fish-box correctness.
These real clips have no fish boxes
or identity labels, so track counts and visual checks are proxies, not
precision, recall, IDF1, or a universal model ranking. Reconsider after
fish-level labels and separate calibration of `m` thresholds are available.

The `s` versus `m` numbers above were measured before the 2026-12-03
crowded-scene tracker tuning. The default remains `s`; do not compare those
historical track counts with current runs without rerunning both sizes.
