# P4 Real-Clip Evaluation & Limitations (`p4/LIMITS.md`)

Evaluated with `REAL=perception,disease python scripts/eval.py` and `REAL=all python scripts/eval.py` across all **16 real clips** in `resources/benchmark/real_clips.json`:
- **10 FHA-MTT top-down clips** (`fha_*`, 960×636, 5 fps, 30 s, overhead white tub, unlabeled).
- **6 Mixkit healthy side-view clips** (`mixkit_*`, 640×360, 5 fps, 20 s, labeled `normal: true` for false-alarm checking).

---

## 1. Before vs. After Tuning (`p4/config.py`, `p4/disease.py`)

| Configuration | FHA-MTT visual findings (10 clips) | Mixkit visual findings (6 healthy clips) | Clean Mixkit clips | Seed F1 (`REAL=perception,disease`) |
|---|---:|---:|---:|---:|
| **Before tuning — with `model.joblib`** | 108 (`fin_damage` only) | 28 (`fin_damage` only) | 2 / 6 | 1.000 |
| **Before tuning — no weights (`baseline`)** | 18 (`fin_damage` only) | 27 (`white_spots` + `fin_damage`) | 3 / 6 | 1.000 |
| **After tuning — with `model.joblib`** | **0** | **0** | **6 / 6** | **1.000** |
| **After tuning — no weights (fresh checkout)** | **0** | **0** | **6 / 6** | **1.000** |

### Config Changes Made in `p4/config.py`
1. `REAL_MIN_CROP_PX = 48` (kept `MIN_CROP_PX = 16` for synthetic 480×360 seed cartoons): Our training pipeline (`p4/data_prep.py`) drops images under 64 px because ich dots and frayed fins cannot be resolved on tiny thumbnails. Every Mixkit false alarm came from 18–39 px P2 background clutter boxes; requiring `min(H, W) >= 48` skips clutter while still classifying real side-view fish (e.g. `mixkit_4021` piranha `t9` at `141×101 px`, `mixkit_16153`/`17950` lionfish).
2. `REAL_MIN_VALID_CROPS = 3`, `REAL_MIN_FRAC_POSITIVE = 0.5`, `REAL_FINDING_MIN_CONF = 0.65`: Requires consistent multi-frame evidence on real clips instead of 1–2 noisy frames.
3. `SKIP_FIN_DAMAGE_TOP_DOWN = True`: When `clip.meta["view"] == "top_down"`, caudal and dorsal fins are viewed edge-on (1–2 px thin) and fin rot is physically unobservable (analogous to P3 skipping `surface_gasping`/`bottom_sitting` on top-down clips).
4. `ALLOW_BASELINE_ON_REAL_VIDEO = False`: `BaselineClassifier` achieves 1.0 F1 on synthetic seed cartoons (`synth:*`) but only 0.164 Macro-F1 on real photos (`data/p4/classifier.md`). When `model.joblib` is absent on real footage, returning `[]` avoids noisy false alarms while preserving full offline test/CI compatibility.

---

## 2. Concrete Observed Failure Cases (Before Tuning, Verified in `data/snapshots/`)

| # | Clip ID | Track & Timestamp | Crop Size (`W×H`) | What Fired | What Was Actually in the Snapshot (Root Cause) |
|---|---|---|---:|---|---|
| 1 | `fha_949650_t60s` | `t1`, `0.0–29.8s` | `98×60 px` | `fin_damage` (`0.83`, model) | Overhead dorsal view of a dark crucian carp with a bright overhead light reflection near the head and a second fish entering the bottom edge. Fins are edge-on and invisible. |
| 2 | `fha_152227_t900s` | `t1`, `1.4–12.8s` | `62×170 px` | `fin_damage` (`0.75`, model) | Two overlapping top-down carp merged into one tall vertical P2 bounding box (`62×170`). Multi-fish clumps distort HOG/edge geometry. |
| 3 | `fha_350761_t60s` | `t1`, `0.0–29.8s` | `89×18 px` | `fin_damage` (`0.74`, model) | Very thin (`18 px` tall) horizontal dorsal silhouette with a bright white specular reflection ring on the head; too low-resolution to judge fin integrity. |
| 4 | `fha_751958_t900s` | `t1`, `0.0–15.6s` | `106×28 px` | `fin_damage` (`0.91`, model) | Low-contrast dark grey fish (`28 px` tall) next to choppy water-surface ripples at the right edge of the crop. |
| 5 | `mixkit_10051` | `t5`, `0.8–5.8s` | `20×48 px` | `fin_damage` (`0.94`, model) / `white_spots` (`0.98`, baseline) | Upstream P2 background clutter box on a blurry curved rock / tank wall edge — no fish present. |
| 6 | `mixkit_10274` | `t12`, `0.0–4.4s` | `45×32 px` | `fin_damage` (`0.90`, model) / `white_spots` (`0.71`, baseline) | Close-up crop of a healthy **lionfish**'s naturally striped, spiny pectoral fins. White fin stripes mimic `white_spots` and separated spiny rays mimic torn fins (`fin_damage`). |
| 7 | `mixkit_14490` | `t15`, `1.2–10.0s` | `33×27 px` | `fin_damage` (`0.82`, model) / `white_spots` (`0.77`, baseline) | Upstream P2 background clutter box on sunlit green aquarium plant leaves — no fish present. Specular light dots on leaves trigger `white_spots` and ragged leaf silhouettes trigger `fin_damage`. |
| 8 | `mixkit_4021` | `t7`, `1.6–11.8s` | `32×18 px` | `fin_damage` (`0.61`, model) | Tiny (`18 px` tall) blurry green water/foliage background patch from P2. By contrast, the real piranha track (`t9`, `141×101 px`) stayed clean (`1/10` positive, 0 alerts). |

---

## 3. Systemic Limitations (Honest Assessment)

- **Resolution & small/distant fish:** Raising `REAL_MIN_CROP_PX = 48` removes tiny P2 clutter false alarms, but means genuinely small or distant aquarium fish (e.g. guppies/neon tetras occupying `< 48 px` in 360p–720p video) will be skipped rather than classified. Visual signs like 1–2 mm ich spots physically require close-up or HD video (`>= 1080p` or close framing).
- **Camera viewpoint & fish orientation (top-down / turned away):** Training images are almost exclusively **side-profile close-ups**. Overhead (`top_down`) cameras hide dorsal/caudal fin shapes, and fish swimming directly toward or away from a side-view camera foreshorten their body and hide flanks/fins.
- **Lighting, glare & specular reflections:** Overhead aquarium LEDs, air bubbles, and metallic/iridescent fish scales create bright low-saturation speckles that look identical to `white_spots` under classical HSV thresholds (why `BaselineClassifier` gets only `0.164` Macro-F1 on real photos and is disabled on real videos).
- **Water color, tinted lighting & background clutter:** Heavy blue reef lighting (e.g. `mixkit_17950`, `mixkit_16153`), green-tinted planted tanks, and upstream P2 boxes on rocks/plants shift color histograms and inject non-fish crops into the classifier.
- **Look-alike species & markings:** Naturally spotted, marbled, or spiny fish (lionfish rays in `mixkit_10274`, Dalmatian mollies, pearl danios, crown-tail bettas) can mimic `white_spots` or `fin_damage` because the classifier has no species prior.
- **Training domain gap & no positive real-video benchmark:** Public training datasets (`kaggle_south_asia`, `rf_fish_disease_qlkdg`, part of `rf_fin_rot`) include out-of-water aquaculture photos rather than swimming tank footage, and `fungus_patch` comes from a single source (`kaggle_south_asia`). None of the 16 real video clips have ground-truth visual disease labels, so real-video **recall** on diseased fish remains unmeasured; held-out test recall (`0.643` `white_spots`, `0.730` `fin_damage`, `0.971` `fungus_patch` on `data/p4/test`, `data/p4/classifier.md`) is our honest quantitative benchmark.

