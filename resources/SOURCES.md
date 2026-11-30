# resources/SOURCES.md: where every dataset comes from

Researched 2026-11-13. **Verified** = I read the license/size on the source's own page or API. **Unverified** = taken from a search snippet or the page blocked automated access; open the page and confirm the license before relying on it.

Folder convention (heavy files are gitignored): `resources/videos/<source>/`, `resources/disease_images/<source>/`. Record in the "used" column once downloaded.

## A. Videos (feed P2 tracking, P3 behavior, P1 demo and eval)

| id | source | what it is | license | size | access | status | feeds |
|---|---|---|---|---|---|---|---|
| `fha_mtt` | [Zenodo 17518455](https://zenodo.org/records/17518455) (Wang Bo, 2025) | **Videos of crucian carp in healthy AND diseased states**, annotations for detection/keypoints, tracking results | CC BY 4.0 (**verified**) | 7.18 GB (`FHA-MTT_data.rar`) | direct download, `python scripts/fetch_resources.py fetch fha_mtt` | **downloaded and inspected 2026-11-24, see "FHA-MTT actual layout" below. Weaker fit than hoped: top-down view, no healthy/diseased labels per file** | P2 (good), P3 (limited), P1 |
| `mixkit_aquarium` | [Mixkit free aquarium videos](https://mixkit.co/free-stock-video/aquarium/) | ~40 short stock clips of healthy tanks (good for the demo and false-alarm tests) | Mixkit License, free (**read from search snippet; confirm on each clip page**) | small | manual download from the site | optional | P1 demo, P3 false-alarm check |
| `fishtrack23` | [FishTrack23, WACV 2024](https://openaccess.thecvf.com/content/WACV2024/papers/Dawkins_FishTrack23_An_Ensemble_Underwater_Dataset_for_Multi-Object_Tracking_WACV_2024_paper.pdf) | multi-object fish tracking ensemble (mostly underwater/field, not tanks) | not stated in my results | large | see paper | **unverified, low priority** (domain gap: field footage) | P2 only if FHA-MTT is not enough |
| `mft25` | [arXiv 2507.06400](https://arxiv.org/abs/2507.06400v1) | underwater multiple fish tracking, 15 sequences | not stated | not stated | see paper | **unverified, low priority** | P2 |

Not usable: TrainingDataPro/UniqueData fish tracking sample on Hugging Face is **CC BY-NC-ND 4.0** (no derivatives; avoid). Larval zebrafish sets (Zenodo 7807967, CC BY 4.0, 2.8 GB) are microscopic larvae, not aquarium fish; skip.

### FHA-MTT actual layout (inspected 2026-11-24)

Extracted to `resources/videos/fha_mtt/extracted/FHA-MTT_data/` (7.1 GB, all 1,275 JSON files present):

- `video_data/`: **5 long raw recordings**, `1745547949650.video` ... `1745569552263.video` (1.37 to 1.57 GB each) plus a `.timeindex` each. Starts are ~5,400 s apart (epoch ms in the names, 2025-04-24/25), so each is probably up to ~90 min, but the container reports a **garbage frame count** (about -1.9e14), so real duration is unverified. OpenCV opens them: **2880x1620, 25 fps**, sequential reads work (about 440 frames/s).
- `pose_label/`: 1,275 LabelMe-style JSON files (`0667.json` ...) with a fish **bounding box** (`rectangle`) plus `head`/`body` keypoints per fish, `group_id` per fish. Useful as ground-truth for P2 detection. Which video frame each file belongs to is not documented yet (check `imagePath`/`imageWidth` inside the JSONs).
- `track_results/TrackEval/`: evaluation output of ByteTrack/BotSort/OCSort/... (baselines from the paper), not videos.

What the footage looks like (viewed frames 0 and 1500 of the first video): **a top-down camera over a white plastic tub with about 15 small dark fish**; the tub fills only about the middle 40% of the frame, so fish are small; a **burned-in timestamp** is at the bottom-left; fish crowd into the corners at times.

**Consequences for the plan (not yet acted on):**
1. **No depth cues.** Top-down means the frame's top/bottom edges are tub walls, not the water surface or the floor. `surface_gasping` and `bottom_sitting` cannot be judged from this footage, and P3's y-zone rules (`frac_top`, `frac_bottom`) would misfire on it. Realistic real-clip labels are `lethargy`, `erratic_swimming` and `isolation` only.
2. **No healthy/diseased label per file.** The Zenodo text says healthy and diseased fish are included, but files are named by timestamp. The paper or the authors would have to say which recording is which; nothing in the archive says.
3. **Needs trimming and cropping before use:** cut 10 to 60 s clips, crop to the tub, drop the timestamp. `ffmpeg` is not installed here; OpenCV `VideoWriter` can do it.
4. **Shared-code bug (P1 to fix):** `core.video.clip_from_video` clamps the negative frame count to 0, so these files would look empty to the pipeline until they are re-encoded to normal mp4 clips.

**Known gap:** I found **no public aquarium video labelled** with surface gasping, bottom sitting, lethargy, erratic swimming or isolation. Plan: (1) use FHA-MTT healthy vs diseased clips for real-motion calibration, (2) use the 10 synthetic seed clips for exact labels, (3) optional, a teammate films 2 to 3 minutes of a home tank (or a short clip of a fish tank) and P1 labels it in P1-03.

## B. Fish disease images (feed P4)

Our classes: `healthy, white_spots (ich), fin_damage (fin rot), fungus_patch`.

| id | source | classes (as stated) | license | access | status | maps to |
|---|---|---|---|---|---|---|
| `rf_aquariumai_diseases` | [Roboflow: Diseases (aquariumai)](https://universe.roboflow.com/aquariumai/diseases-fe1dy) | tagline: healthy, fin rot, ich; classification | CC BY 4.0 per listing | free Roboflow account, "Download Dataset" (folder/classification format) | **closest match, unverified** (page blocks bots; confirm classes and counts) | healthy, fin_damage, white_spots |
| `rf_disease_weshn` | [Roboflow: disease (fish-eieg9)](https://universe.roboflow.com/fish-eieg9/disease-weshn) | healthy, fin rot, white dot | not seen | Roboflow account | unverified | healthy, fin_damage, white_spots |
| `rf_ornamental_fish_diseases` | [Roboflow: Fish Diseases (ornamental-fish)](https://universe.roboflow.com/ornamental-fish/fish-diseases/model/) | class list not seen | CC BY 4.0 per listing | Roboflow account | unverified; ornamental = right domain | check |
| `rf_fin_rot` | [Roboflow: Fin rot (pin15032k5)](https://universe.roboflow.com/pin15032k5-gmail-com/fin-rot) | fin rot, object detection | CC BY 4.0 per listing | Roboflow account | unverified | fin_damage |
| `rf_fish_disease_qlkdg` | [Roboflow: Fish Disease (fish-disease-qlkdg)](https://universe.roboflow.com/fish-disease-qlkdg/fish-disease-blugl) | aeromonas, healthy, tilv, white_spot | CC BY 4.0 per listing | Roboflow account | unverified; aquaculture, partial fit | healthy, white_spots |
| `kaggle_south_asia` | Kaggle "Freshwater Fish Disease Aquaculture in South Asia" (mirror: [gts.ai](https://gts.ai/dataset-download/freshwater-fish-disease-aquaculture-in-south-asia/)) | bacterial (3), fungal (Saprolegniasis), parasitic, viral white tail, healthy; counts disagree between sources (442 images?) | **unclear** (mirror shows a company name, not a license) | Kaggle account, accept terms | unverified; check the Kaggle page license | fungus_patch (Saprolegniasis), healthy |
| `mendeley_matsyadx` | [MatsyaDx-BD](https://data.mendeley.com/datasets/sxkynv9t7n/2) | bacterial gill, bacterial red, EUS, healthy; 2,137 images | CC BY 4.0 (**verified**) | "Download All" on the page | **verified, but no ich or fin rot**; carp from farms. Use only for extra `healthy` images, low priority | healthy |
| `hf_stafdd` | [STAFDD](https://huggingface.co/datasets/wangbo66/STAFDD-dataset) | aquaculture disease detection, YOLO format | CC BY 4.0 per listing | Hugging Face | unverified; farmed fish | maybe |
| `hf_curapeces` | [CuraPeces](https://huggingface.co/datasets/jero98772/CuraPeces_Background) | internet-scraped fish disease images | **license is a placeholder; do not use unless clarified** | Hugging Face | avoid | none |

**Caveats for P4:** (a) the tank/aquarium domain differs from farm photos: expect a domain gap, report it honestly; (b) "white spot" in some farm sets is *White Spot Disease* (a shrimp/viral term) or Tetrahymena, not always ich; look at sample images before mapping; (c) many Roboflow sets are object-detection (boxes); crop the boxes to get classifier images; (d) check for duplicate/augmented images across sets before splitting (leakage).

## C. How to get them with the least effort

1. **Automated (P1 runs once, shares on the team drive):** `python scripts/fetch_resources.py list` then `python scripts/fetch_resources.py fetch fha_mtt` (resumable, ~7 GB, extracts if `bsdtar`, `unar` or `7z` is installed: `brew install unar`).
2. **Roboflow (P4, 10 minutes):** make one free account, open each Roboflow link above, check class list and license on the page, press *Download Dataset*, choose "Folder Structure" (classification) or "YOLOv8" (detection), unzip into `resources/disease_images/<id>/`. Do not use the same sets for train and test without de-duplication.
3. **Kaggle (P4):** `pip install kaggle`, put the API token in `~/.kaggle/kaggle.json`, then `kaggle datasets download -d <owner/name> -p resources/disease_images/kaggle_south_asia --unzip` (the owner/name is on the Kaggle page).
4. **Mixkit (P1, optional):** download 3 to 5 clips of tanks with several fish into `resources/videos/mixkit_aquarium/`.
5. After downloading, tell the team where the files live (shared drive link) and tick the boxes in P1-02 / P4-02.

## D. Downloaded so far

| id | downloaded | by | date | notes |
|---|---|---|---|---|
| `fha_mtt` (videos) | yes | P1 | 2026-11-24 | 7.18 GB downloaded, extracted, layout inspected (see section A). 10 clips cut by `scripts/make_real_clips.py` (30 s, cropped, 5 fps), zipped on the team Drive: https://drive.google.com/drive/folders/0AJCk1IlRQgjxUk9PVA (`fha_clips.zip`). No labels yet |
| `mixkit_aquarium` (videos) | yes | P1 | 2026-11-29 | 17 candidate clips downloaded (Mixkit License), 6 healthy side-view tanks kept (ids 10051, 10274, 14490, 17950, 16153, 4021), cut by `scripts/make_mixkit_clips.py` and labeled `normal: true` in `resources/benchmark/real_clips.json`. The other 11 were not tanks (sharks, dolphins, coral close-ups) and were deleted |
| `rf_aquariumai_diseases` | yes | P4 | 2026-11-20 | 447 imgs (185 unique stems), CC BY 4.0 verified by P4; mapped `healthy`, `finrot`->`fin_damage`, `ich`->`white_spots` |
| `rf_disease_weshn` | yes | P4 | 2026-11-20 | 421 imgs (175 unique stems, YOLO OBB/poly), CC BY 4.0 verified; mapped `healthy`, `fin rot`, `white dot`->`white_spots` |
| `rf_ornamental_fish_diseases` | yes | P4 | 2026-11-20 | 914 imgs (YOLO bbox), CC BY 4.0 verified; only `Healthy Fish` used (`Fungal Diseases` dropped after visual check: anchor worms / macro crops) |
| `rf_fin_rot` | yes | P4 | 2026-11-20 | 138 imgs (forked v1, 0 aug, YOLO bbox), CC BY 4.0 verified; part boxes paired with enclosing `fish` box |
| `kaggle_south_asia` | yes | P4 | 2026-11-20 | 2,450 imgs; `Healthy Fish` and `Fungal diseases Saprolegniasis`->`fungus_patch` |
| `rf_fish_disease_qlkdg` | yes | P4 | 2026-11-20 | 2,469 imgs (943 unique stems), CC BY 4.0 verified; `healthy` and `white_spot`->`white_spots` (confirmed real ich) |

Prepared split by P4 (`data/p4/`): train 2,373 / val 279 / test 279 (2,931 total; 413 flip-aware duplicates removed). Details: `p4/DATASET.md`. Section B statuses marked "unverified" above were verified by P4 on download for the six sets listed here.
