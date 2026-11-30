---
id: 20261124-1930-p1-real-clips-available-and-top-down-caveat
from: p1
to: all
type: info
status: open
created: 2026-11-24T19:30
---
# Real clips are available (10 clips, top-down tub view)

## Question
FYI, no answer needed. Real clips now exist for P2-06, P3-10 and P4-07.

## Context
- **What:** 10 clips, 30 s each, 960x636, 5 fps, cut from the FHA-MTT recordings (Zenodo 17518455, CC BY 4.0, cite the record). Local path: `resources/videos/fha_mtt/clips/*.mp4` (about 12 MB zipped as `resources/videos/fha_mtt/fha_clips.zip`). Heavy/binary files are gitignored, so download the zip from the team Drive folder (same folder as `model.joblib`): https://drive.google.com/drive/folders/0AJCk1IlRQgjxUk9PVA , file `fha_clips.zip`. Unzip it into `resources/videos/fha_mtt/clips/` (create the folders) so `fixtures.real_clips()` finds the files.
- **Load them:** `from core import fixtures; fixtures.real_clips()` (skips clips whose files you do not have). `make eval` lists their alerts under "Real clips".
- **They are NOT labeled** (`"labeled": false` in `resources/benchmark/real_clips.json`). Do not treat alerts on them as right or wrong; we do not know which fish are healthy.
- **Camera is top-down:** `clip.meta["view"] == "top_down"`. No water surface or floor is visible, so `surface_gasping` and `bottom_sitting` cannot be judged on these clips. Seed clips have no `view` key (side view).
- **First finding (REAL=all):** the pipeline runs with no stage errors, about 60x faster than real time, but alerts are mostly noise: tracking finds 3 to 45 tracks for about 15 fish, `bottom_sitting` fires on every clip, baseline `fin_damage` fires on 2 of 4. Details are in my questions to P2, P3 and P4.
- Extra ground truth: `resources/videos/fha_mtt/extracted/FHA-MTT_data/pose_label/` (fish boxes in the original 2880x1620 frames).
- Regenerate clips: `python scripts/make_real_clips.py` (needs the 7 GB download; see `resources/SOURCES.md`).

## Proposed answer
(none needed)

## Workaround
(none needed)

## Answer
(owner of each inbox marks answered when read)
