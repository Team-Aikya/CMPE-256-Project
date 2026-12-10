# AquaWatch: CPU-Only Screening of Aquarium Fish Health from Video, with Interpretable Alerts and Product Recommendations

**Team Aikya** (CMPE 256, San José State University): [Author 1], [Author 2], [Author 3], [Author 4]
*Replace the bracketed names before submission. Code, data notes and the deck are in the same repository.*

## Abstract

Aquarium fish often die of treatable illnesses because owners notice the early signs too late. Those signs show up in two ways:
fish change how they move, and some show visible marks such as white spots, torn fins or cotton-like patches. We built AquaWatch,
an end-to-end system that takes a video of a tank and reports eight early-warning signs, five from behavior and three from
appearance, each with a timestamp, a confidence, and the numbers behind it. It then recommends first steps and products. The
system runs offline on a laptop CPU with no GPU, no API keys and no language model. It has four stages: classical detection with
Hungarian multi-object tracking, five calibrated motion rules, a boosted-tree classifier on 790 hand-built features computed from
fish crops, and a fusion step that merges, ranks and escalates alerts. We cleaned 6,839 images from six public datasets down to
2,931 leak-free images using flip-aware perceptual hashing and group splits. On 279 held-out fish the classifier reaches 0.794
macro-F1 and 86.7% accuracy, against 0.164 and 16.1% for an untrained baseline. We ran ablations over stages, thresholds and
guards on 10 synthetic and 16 real clips. A track-length gate cut false alarms on healthy footage from 17.3 to 3.2 per minute, and
view-aware rules removed 15 surface and bottom alerts that a top-down camera cannot observe (23 alerts on the top-down clips without them, 13 with). The system runs 4.7 to 22 times faster
than real time. We also report what does not work: real-video recall on sick fish is unvalidated because no labeled footage
exists, and handheld footage through glass produced false alarms. The app, API, Docker image and evaluation pipeline are in the
repository.

## 1 Introduction

Keeping an aquarium healthy is hard to do by eye. Common diseases such as ich (white spot disease), fin rot and fungal infection
spread quickly through a tank, and low oxygen or poor water quality can do the same. An owner who checks the tank briefly each day
may see a sick fish only after the problem has spread. Yet the early signs are observable. A fish short of oxygen hangs near the
surface, a stressed fish rests on the bottom or swims sluggishly, and an infected fish develops visible lesions. A camera can watch
for these signs all day.

We ask a practical question: given a recorded video of a home or shop aquarium, can a program running on an ordinary laptop flag the
fish that need attention, say when and why, and tell the owner what to do next? We set three constraints that shape every choice in
the paper. First, the system must run on a CPU with no cloud services, so that anyone can reproduce it. Second, every alert must be
explainable, with the numbers behind it, and carry a clear statement that it is a screening aid, not veterinary advice. Third, the
data are small and weakly labeled, because, to our knowledge, no public video dataset labels fish with the behaviors we care about.

**Overview of our approach.** AquaWatch is a pipeline of four stages connected by typed data contracts. Perception detects and
tracks each fish. A behavior stage turns each track into motion features and applies five rules. A disease stage crops each fish and
classifies it for three visible signs with a boosted-tree model. A fusion stage merges the findings into ranked alerts, and a
recommender maps the alerts to first steps and products. A Streamlit app, a command-line tool and a REST API expose it.

**Overview of the results.** On held-out disease images the classifier reaches 0.794 macro-F1 (baseline 0.164). On real healthy
footage, calibration of the behavior and disease stages cut false alarms sharply, but behavior false alarms are not solved: three of
six healthy clips still raise an alert. Because no labeled sick-fish video exists, we cannot claim recall on real sick fish. We report
this openly and show the failure cases. The system is 4.7 to 22 times faster than real time on a laptop.

**Contributions.** (1) A complete, reproducible, CPU-only pipeline from video to ranked alerts to product advice. (2) A leak-aware data
engineering process over six inconsistent public datasets. (3) A set of ablations on a mixed benchmark of synthetic and real clips that
shows how each design choice trades recall against false alarms. (4) An honest account of limits, including a dataset shortcut found by
permutation importance. (5) Deployment tooling: app, API, container and an evaluation pipeline.

## 2 Related Work

**Tracking.** Tracking-by-detection pairs detections with existing tracks by solving an assignment problem. SORT [1] does this at
real-time speed with a motion model and the Hungarian method [3], and ByteTrack [2] also uses low-confidence detections to recover
occluded objects. We use the same assignment idea with a classical detector, so we have no learned confidence scores to exploit and
accept some identity switches in crowded tanks. idTracker [4] keeps the identity of unmarked animals over long periods using appearance
fingerprints; we only need short, locally consistent tracks to compute behavior features.

**Fish behavior in aquaculture.** Surveys of computer vision in aquaculture [5, 6] cover fish detection, tracking and behavior analysis, with deep
detectors and trackers trained on large labeled sets as the main tools. A study of abnormal behavior of large yellow croaker in
recirculating systems [7] shows the kind of monitoring we aim at.
Our approach differs in being CPU-only and rule-based: background modeling and morphology find the fish, and trajectories become hand-built
features that feed explicit rules. This costs accuracy on cluttered scenes but needs no behavior labels, which we do not have.

**Fish disease from images.** Recent reviews and datasets [8, 9, 10] focus on image classification or detection with convolutional networks on
curated photos, such as a four-class dataset from Bangladeshi farms [9] or a computer-vision study of Saprolegnia in salmonids [10]. Bonnichsen et al. [11]
instead monitor early indicators of ich infection in rainbow trout in real time, which is closer to our behavior-first view. Our labels come from
heterogeneous image sets and we screen for three visible signs rather than diagnose a named disease.

**Boosted trees and hand-crafted features.** Gradient boosting [15] and its efficient implementations [13, 14] are strong baselines for tabular
data, and scikit-learn [12] offers a histogram-based variant that follows the LightGBM design. We apply it to a fixed vector built from color,
texture, edge and shape descriptors: histograms of oriented gradients [16], local binary patterns [17] and morphological filters, together with
Gaussian-mixture background subtraction [18] in the detector. We choose this over a neural network because the training set is small and the model
must run in milliseconds on a CPU.

**Data engineering and interpretability.** Perceptual hashing is a cheap way to find near-duplicate images [19], and train-test leakage is a well
documented cause of inflated results [20]; we de-duplicate across sources and split by source group. For interpretation we use permutation
importance, which measures how much performance drops when a feature is shuffled [21, 22].

**Methodology and recommendation.** We follow CRISP-DM [23] (see Section 4.8); CRISP-ML(Q) [24] extends it with quality assurance for ML. Our
recommender is content-based [25]: items (products) carry descriptions of what they help, and are ranked against the detected issues, with no user
history. The FHA-MTT dataset [26] supplies our real top-down fish videos.

## 3 Data

AquaWatch uses two kinds of data: videos to test the full pipeline and images to train the disease classifier.

### 3.1 Video

| Source | Clips | View | Labels | Use |
|---|---|---|---|---|
| Synthetic seed clips (`core/synth.py`) | 10 | side | exact (we generate them) | plumbing and rule tests, scorecard |
| FHA-MTT [26], CC BY 4.0 | 10 (cut from 5 videos, 30 s) | top-down, crucian carp | none per clip | behavior and tracking on real fish |
| Mixkit stock footage | 6 (20 s) | side | healthy, labeled by eye by us | false-alarm checks |

FHA-MTT describes healthy and diseased fish, but its files carry no label saying which is which. We therefore treat those 10 clips as
unlabeled and list the alerts raised on them without scoring them. The six Mixkit clips are stock footage of calm, healthy-looking tanks. We
labeled them `normal` by looking at them; this was not checked by a veterinarian. Clips were downscaled and cut to keep the repository
small. No public aquarium video labeled with gasping, bottom-sitting, lethargy, erratic swimming or isolation exists to our knowledge, so
behavior is tested on the synthetic clips and on the absence of alerts on healthy footage.

### 3.2 Disease images

| Source | Raw images | Classes we map | Notes |
|---|---:|---|---|
| rf_aquariumai_diseases | 447 | healthy, fin_damage, white_spots | real aquarium bettas |
| rf_disease_weshn | 421 | healthy, fin_damage, white_spots | polygon labels converted to boxes |
| rf_ornamental_fish_diseases | 914 | healthy | fungal class dropped after inspection |
| rf_fin_rot | 138 | fin_damage, white_spots, fungus_patch | part boxes expanded to the whole fish |
| kaggle_south_asia | 2,450 | healthy, fungus_patch | only clean source of fungal fish |
| rf_fish_disease_qlkdg | 2,469 | healthy, white_spots | confirmed as fish ich, not shrimp disease |

In total 6,839 raw images come from six public datasets (most CC BY 4.0). We looked at about 20 images per class per source before
mapping classes. That inspection found anchor worms and skin close-ups filed under "fungal diseases", and we dropped that class.

**Preprocessing and filtering.** We converted YOLO boxes and polygon labels to tight crops with 5% padding; crops smaller than 64 px
were removed (13); annotations of out-of-scope classes were dropped (3,874); and 413 exact and near duplicates were removed using a 64-bit
difference hash compared against both an image and its mirror image. Many Roboflow images are augmented copies of one photo, so we grouped
all copies of a source image before splitting. The result is 2,931 clean crops split 70/15/15 with a fixed seed. Validation and test keep one
image per unique fish.

| Class | Train | Validation | Test |
|---|---:|---:|---:|
| healthy | 1,782 | 193 | 193 |
| white_spots | 136 | 13 | 14 |
| fin_damage | 287 | 38 | 37 |
| fungus_patch | 168 | 35 | 35 |
| **Total** | **2,373** | **279** | **279** |

![Images per split and class, and the class imbalance in training data.](../metrics/figures/04_dataset_splits.png)

**Known problems with the data.** The data are imbalanced (74% healthy). Every fungus image comes from one dataset, so a model can learn that
dataset's framing instead of the disease; Section 5.1 shows this happened to some degree. Many images are out-of-water or farm photos, so
a domain gap to home-aquarium video is expected. Finally, each image has one label, while a real fish can show several signs.

## 4 Methods

### 4.1 Architecture

The four stages talk only through typed data classes (`Clip`, `TrackSet`, `Finding`, `Alert`, `Report`) with coordinates scaled to 0..1 and
times in seconds. No stage imports another. A registry switches each stage between a deterministic mock and the real implementation, which let
four people build in parallel and also makes the ablations in Section 5 possible. A stage that fails returns an empty result instead of raising,
so the app never crashes on a bad clip.

### 4.2 Perception (detection and tracking)

Frames are sampled at 5 per second and shrunk to 640 px on the long side. Detection combines three cues: color saliency in HSV, a local contrast
detector for dark fish on light backgrounds (top-down tubs), and a slow-learning background model so a resting fish does not vanish [18]. Large
dark blobs are split only when two separate dark cores exist. Tracking matches boxes frame to frame with the Hungarian algorithm [3] on a cost
of overlap plus centre distance, with a constant-velocity prediction. Short gaps are filled by interpolation at reduced confidence.

### 4.3 Behavior features and rules

For every track of at least 8 s we compute median and 90th-percentile speed, the fraction of time in the top and bottom of the tank, the mean
turning angle per step, and, for the group, the mean distance to the nearest fish. Five rules map these to labels: *surface_gasping* (near the top
and slow), *bottom_sitting* (near the floor and still), *lethargy* (slow in absolute terms or relative to the group), *erratic_swimming* (fast
bursts and sharp turns) and *isolation* (far from the others when at least three fish are tracked). A margin above the threshold is mapped to a confidence
in (0, 1). The depth rules are disabled for top-down clips, where depth is not visible.

### 4.4 Disease classifier

Each tracked fish is cropped with 10% padding (at most 20 tracks and 10 crops per track). A 790-value vector is computed per crop:

| Block | Values | What it captures |
|---|---:|---|
| aspect ratio and size | 3 | body shape |
| HSV and Lab histograms | 76 | colour, pale patches, inflammation |
| centre vs border colour statistics | 60 | fish body vs water |
| morphological top-hat and opening | 24 | pinhead speckles vs cotton-like patches |
| Sobel, Laplacian, Canny edges | 16 | frayed vs smooth fins |
| local binary patterns | 32 | micro-texture |
| 64x64 HOG plus 3 baseline scores | 579 | contour shape |

Three independent binary classifiers (one per visible sign) output sigmoid probabilities, so one fish can show more than one sign. We compared
logistic regression, a calibrated RBF support-vector machine and a histogram-based gradient-boosted tree model (HistGradientBoosting), picked
the best on the validation split, and then shifted each label's logit by a bias tuned on validation so that 0.5 is a good threshold. Per fish we
aggregate the crops: a finding needs enough valid crops, a high enough share of positive ones and a mean probability above a floor. On real
clips these floors are stricter and crops under 48 px are skipped, because the model was trained on close-up photos.

### 4.5 Fusion, escalation and recommendation

Fusion merges overlapping alerts with the same label, joins fragments when the tracker changes a fish's ID, and raises both alerts to critical
when the same fish has a behavior problem and a visible sign at the same time. Alerts are ranked by severity, then confidence. The recommender is
content-based: each catalog product states how strongly it treats each of the eight labels (0 to 1), each issue's weight is its alert severity times
confidence, and a product's score is the sum of weight times strength. At most 6 products are shown, at most 2 per category, with first steps
per issue, a verified product page and image, and Amazon and Chewy search links as a fallback.

### 4.6 Design choices and why

| Choice | What we use | Why |
|---|---|---|
| Loss function | binary log-loss per label, class weights "balanced" | gives probabilities we can threshold and display; balanced weights stop the model from predicting "healthy" for everything (74% of the data) |
| Output activation | sigmoid per label; no hidden layers | a fish can show several signs, so no softmax; tree ensembles have no hidden activations |
| Normalization | crops resized to 128x128; histograms normalized; HOG with L2-Hys blocks; standard scaling for the linear and SVM models; boxes in 0..1 | makes features comparable across fish size, camera and resolution |
| Augmentation | horizontal flip of training images only (2,373 to 4,746) | a mirrored fish is still a fish; up/down is not symmetric (surface vs floor); colour is the signal, so no colour jitter; none on validation or test |
| Boosting settings | 200 iterations, depth 6, learning rate 0.06, L2 1.0, 255 bins | small steps, shallow trees and regularization limit overfitting with 136 to 287 training images per sign |
| Split | 70/15/15 by source group, one image per fish in val/test | prevents leakage from augmented copies |
| Why not a CNN | hand-built features and boosted trees | small data, CPU-only, a 2.5 MB model at about 15 ms per crop, and explainable features |
| Why rules for behavior | thresholds, tuned by cross-validated search | no labeled sick-fish video exists to train on |

### 4.7 Inputs, outputs and metrics

**Input:** a video file (mp4, mov, avi, mkv), or a built-in sample. **Output:** a ranked report (label, severity, confidence, time window, message,
numeric evidence), an annotated video with colour-coded boxes and a timeline, close-up snapshots, and product recommendations. **Metrics:**
per-class precision, recall and F1, and macro-F1 (the main score, since it weights rare classes equally); top-1 accuracy (reported but not
trusted alone on imbalanced data); false alarms per minute of healthy video; and the real-time factor.

### 4.8 Methodology

We followed CRISP-DM [23]: business understanding, data understanding, data preparation, modeling, evaluation, deployment, with evaluation
sending us back to earlier phases several times (for example, healthy-clip false alarms led to the gates in Sections 4.3 and 4.4). Each phase and the
file that shows it are listed in `docs/methodology/CRISP-DM.md`.

## 5 Experiments and Results

Two kinds of numbers appear below and we keep them apart. **Recorded** numbers for the disease classifier were produced by one team member on
the machine that holds the datasets and are copied from our earlier report; the datasets and training script are described in `docs/RETRAIN.md`,
but the training images are not in the repository and we did not recompute them here. **Measured** numbers (ablations, tuning, speed) were produced
by code in the repository (`scripts/run_ablations.py`, `make autotune`, `make eval`) and can be rerun.

### 5.1 Disease classifier (recorded)

![Per-class precision, recall and F1 on the 279 held-out fish, next to the untrained baseline.](../metrics/figures/01_per_class_prf.png)

| Class | Support | Precision | Recall | F1 | Baseline F1 |
|---|---:|---:|---:|---:|---:|
| healthy | 193 | 0.915 | 0.896 | 0.906 | 0.205 |
| white_spots | 14 | 0.643 | 0.643 | 0.643 | 0.059 |
| fin_damage | 37 | 0.643 | 0.730 | 0.683 | 0.000 |
| fungus_patch | 35 | 0.919 | 0.971 | 0.944 | 0.390 |
| **Macro-F1 (4 classes)** | 279 | | | **0.794** | 0.164 |

Top-1 accuracy is 0.867 against 0.161 for the baseline. The weak classes are white spots (14 test fish) and fin damage (37), as expected from
their small training counts; with 14 test fish, one more or fewer correct fish changes white-spot recall by seven points, so these two numbers
are uncertain.

**Model selection.** On the validation split the boosted trees scored 0.770 macro-F1 over the three visible signs, against 0.655 for the
RBF-SVM and 0.551 for logistic regression. A separate 5-fold cross-validation without augmentation, on 558 unique fish, gave top-1 accuracy of
0.728 ± 0.028 (logistic regression), 0.753 ± 0.018 (SVM) and 0.769 ± 0.023 (random forest), but macro-F1 of only 0.50, 0.43 and 0.47.
With about 21 white-spot fish per fold, every model lost minority-class recall; flip augmentation, boosting and the validation bias calibration
together raised held-out macro-F1 to 0.794.

![Left: three model families on the validation split. Right: 5-fold cross-validation without augmentation.](../metrics/figures/02_model_selection.png)

**Interpretability.** Shuffling one feature group at a time and measuring the F1 drop shows that white spots rely on colour histograms (drop
0.47) and centre-vs-border colour (0.39), and fin damage relies on colour and edge features. It also exposed a problem: shuffling the three
aspect-and-size values dropped fungus F1 by 0.51. All fungus images come from one dataset with consistent framing, so the model partly learned
framing, not disease. The 0.944 fungus F1 therefore probably overstates how well it works on new photos.

![Permutation importance: F1 drop when a feature group is shuffled.](../metrics/figures/03_permutation_importance.png)

The confusion matrix, ROC, precision-recall and calibration curves need the test predictions; `make retrain` produces them
(`scripts/p4_curves.py` and `scripts/make_metric_figures.py` draw them), and they are not shown because we could not run it here.

### 5.2 Ablation: which stages are real (measured)

We switched each stage between its mock and real version and ran the whole pipeline on the 10 seed clips and 16 real clips.

![Seed micro-F1, false alarms per minute on the 6 healthy clips, and speed for each stage configuration.](../metrics/figures/06_stage_ablation.png)

| Configuration | Seed micro-F1 | Healthy clips with no alert | False alarms / min (healthy) | Alerts on 10 FHA clips |
|---|---:|---:|---:|---:|
| all mocks | 1.000 | 6 / 6 | 0.00 | 0 |
| perception real | 1.000 | 6 / 6 | 0.00 | 0 |
| perception + behavior real | 0.947 | 3 / 6 | 3.15 | 13 |
| perception + disease real | 1.000 | 6 / 6 | 0.00 | 0 |
| all real | 0.947 | 3 / 6 | 3.15 | 13 |

Mock stages read the expected answer from the clip, so a seed F1 of 1.000 with mocks only confirms the plumbing. The useful comparison is that
the real disease stage adds no false alarms on healthy clips, while the real behavior stage does (3 false-alarm clips of 6) and costs one seed
label.

### 5.3 Tuning the track-length gate and the confidence threshold (measured)

Tracks shorter than `MIN_TRACK_DURATION_S` are ignored, because the tracker fragments real fish into short pieces that look abnormal.

![Seed F1 and false alarms per minute as the minimum track length changes.](../metrics/figures/07_duration_tradeoff.png)

| Minimum track length (s) | 0 | 2 | 4 | 6 | **8 (shipped)** | 12 |
|---|---:|---:|---:|---:|---:|---:|
| False alarms / min, healthy | 17.31 | 17.31 | 11.01 | 5.77 | **3.15** | 1.57 |
| Healthy clips with no alert | 1 / 6 | 1 / 6 | 2 / 6 | 3 / 6 | **3 / 6** | 4 / 6 |
| Seed micro-F1 | 0.947 | 0.947 | 0.947 | 0.947 | **0.947** | 0.571 |

Going from no gate to 8 s cuts false alarms by 82% with no loss on the seed clips; at 12 s, seed F1 collapses to 0.571 because genuine short
tracks are dropped. The shipped 8 s sits at the knee of the curve. The alert confidence threshold behaves similarly:

![Seed precision and recall and false alarms per minute as the alert confidence threshold changes.](../metrics/figures/08_confidence_threshold.png)

| ALERT_MIN_CONF | 0.2 | 0.35 (shipped) | 0.5 | 0.65 | 0.8 |
|---|---:|---:|---:|---:|---:|
| False alarms / min, healthy | 3.15 | 3.15 | 3.15 | 1.57 | 1.57 |
| Seed micro-F1 | 0.947 | 0.947 | 0.947 | 0.750 | 0.571 |
| Alerts on 10 FHA clips | 13 | 13 | 13 | 3 | 0 |

Between 0.2 and 0.5 nothing changes, so the shipped value is not fragile. Above 0.5 recall on the seed clips falls faster than false alarms.

### 5.4 Ablation: view awareness (measured)

![Depth alerts (surface and bottom) on the 10 top-down clips with and without view-aware rules.](../metrics/figures/10_view_awareness.png)

With view-aware rules the 10 top-down FHA clips raise 13 alerts and none of them is a surface or bottom alert. With view-blind rules they raise 23
alerts, 15 of which are surface-gasping or bottom-sitting alerts, which cannot be observed from above (the total grows by 10, not 15, because some
other alerts are replaced). This is the clearest example in the project of a domain rule paying for itself.

### 5.5 Ablation: disease guards on real clips (measured)

The disease stage has guards for real clips: a minimum crop size, a stricter confidence floor, and a rule that skips fin damage on top-down clips,
because fins are seen edge-on from above. We varied them one at a time, with all stages real. "False alarms per minute" counts every alert on the 6
healthy clips, visual ones included, which is why the crop floor changes it.

![Visual alerts on the 16 real clips (none known to show disease) under different guard settings.](../metrics/figures/09_p4_guards.png)

| Setting | Visual alerts, 16 real clips | Healthy clips with no alert | False alarms / min (healthy) | Alerts on 10 FHA clips |
|---|---:|---:|---:|---:|
| min crop 0 px | 4 | 2 / 6 | 13.64 | 13 |
| min crop 16 px | 4 | 2 / 6 | 12.59 | 13 |
| min crop 32 px | 3 | 2 / 6 | 5.77 | 13 |
| **min crop 48 px (shipped)** | **0** | **3 / 6** | **3.15** | **13** |
| min crop 64 px | 1 | 3 / 6 | 3.15 | 14 |
| top-down fin gate off | 7 | 3 / 6 | 3.15 | 20 |
| baseline fallback allowed on real video | 0 | 3 / 6 | 3.15 | 13 |
| all guards off | 14 | 2 / 6 | 17.83 | 23 |

With every guard off, the trained model raises 14 visual alerts on footage with no known disease. The 48 px floor removes all four crop-size-related
alerts, and the top-down fin gate removes seven more on the FHA clips. The result is not monotonic: at 64 px one alert returns, so the floor interacts
with the other thresholds, and we did not investigate it further. The "baseline fallback" row shows no change because the trained weights are loaded
in this run; that guard only matters when the weights file is missing, so this ablation does not test it. Because no real clip is known to show
disease, these ablations measure false alarms only; they say nothing about recall on real sick fish.

### 5.6 Why is erratic swimming missed? (measured)

One of the 10 seed clips, `erratic_swimming`, is missed when all stages are real, which is why real-stage seed F1 is 0.947 and not 1.0. Our
earlier report blamed the 8 s track gate, because the tracker splits the fast fish into pieces of 5.2 s and 5.8 s. The sweep in Section 5.3
contradicts that: with the gate off, the alert is still missed. Looking at the fragments, their mean turn per step is 1.11 and 1.15 radians, below
the 1.5 radian threshold of the erratic rule. The earlier report attributes the miss to the 8 s gate. Our sweep refines that: the gate alone is not the cause. We varied the gate and the turn
threshold together:

| Track gate (s) | Turn threshold (rad/step) | Seed micro-F1 | Healthy clips with no alert | False alarms / min (healthy) |
|---|---:|---:|---:|---:|
| **8 (shipped)** | **1.5 (shipped)** | **0.947** | **3 / 6** | **3.15** |
| 0 | 1.5 | 0.947 | 1 / 6 | 17.31 |
| 8 | 1.2 | 0.947 | 2 / 6 | 11.01 |
| 8 | 1.0 | 0.947 | 2 / 6 | 19.93 |
| 4 | 1.0 | 1.000 | 2 / 6 | 65.56 |
| 0 | 1.0 | 1.000 | 1 / 6 | 88.11 |

The alert comes back only when both the gate is 4 s or shorter and the turn threshold is lowered to 1.0, and then false alarms on healthy clips grow
by a factor of 21 to 28. So the miss is a real trade-off caused by tracker fragmentation, not a threshold we can simply relax. The fix has to come from a
better tracker that keeps one track for a fast fish, which is the first item of future work.

### 5.7 Tuning the behavior thresholds with cross-validation (measured)

The behavior rules have eight thresholds. We tuned them by random search (300 candidates) with 5-fold cross-validation grouped by clip, on 50
samples made from the 10 seed clips by adding box jitter and random box drops. Copies of a clip never appear in both training and test folds.

![Left: permutation importance of the behavior features. Middle: 5-fold cross-validation of shipped vs tuned thresholds. Right: parallel speed-up.](../metrics/figures/11_p3_autotune.png)

The shipped thresholds reach 0.939 ± 0.097 F1 (precision 1.00, recall 0.90); thresholds tuned on the training folds reach 1.00 on every fold.
We did **not** adopt the tuned values. The data are synthetic and the tuner can fit their particular speeds; an F1 of exactly 1.0 on such data
is not evidence of better behavior on real tanks. Median speed is the most important feature (F1 drop 0.40), then 90th-percentile speed (0.23),
neighbour distance (0.17), and the fraction of time at the bottom (0.15) and top (0.14). Evaluating 2,000 candidates on 9 cores took 0.72 s
against 3.05 s on one core, a 4.2 times speed-up.

### 5.8 Speed and deployment

Our earlier report measured 4.7 to 22 times faster than real time on a laptop CPU with all four stages real. In our ablation runs the full pipeline
processed the 16 real clips at 15.5 times real time (perception alone: 39.9 times; the disease stage is the slowest addition). A single
Docker image runs both the app and the API. We built it for amd64, ran both services on custom ports, analyzed a sample clip through the API, and
deployed the app to Google Cloud Run (one instance, 2 GiB), where it served the real clips and the trained model. The deployment was taken down
afterwards to avoid cost, and the cloud account's free trial has since ended, so the live site is not up as we write this; the steps to redeploy are in
the repository. We did not measure cloud latency or load. GitHub Actions workflows run the tests and the evaluation pipeline, but we have not yet
run them on GitHub.

### 5.9 Failure cases

- **Handheld phone video through glass.** On a 22 s clip of what look like two betta fish, with a strong phone-and-hand reflection in the glass, the tracker produced 79
  tracks for two fish and the system raised seven fin-damage alerts. The two snapshots we inspected showed bubbles at the waterline and the
  reflection, not fish. These are false alarms from the detector.
- **Single fish counted many times.** On a clip of one lionfish the app reports 61 tracked fish, though the verdict (no problems) is right.
- **Look-alike species.** Striped or spiny fish can resemble white spots or fin damage; the project report found this on a lionfish clip.
- **Recall on real sick fish is unknown.** No labeled sick footage exists, so our claims about real video are limited to false alarms on healthy
  footage and to the plumbing on synthetic clips.

### 5.10 Recommender

We checked the recommender with unit tests: that ranking follows severity and confidence, that at most two products of one category appear, that
a healthy report gives no products, that every link is well formed, and that the catalog is valid. We did not run a user study, so we make no claim
about whether the advice helps owners. Every product page and image was opened to confirm it loads, but products and prices change.

## 6 Conclusion

We built and evaluated AquaWatch, a CPU-only pipeline that turns an aquarium video into ranked, explainable alerts and product advice. The
disease classifier clearly beats a no-training baseline (0.794 vs 0.164 macro-F1) on held-out images, and the ablations show which engineering
choices matter on real footage: a track-length gate cut healthy-clip false alarms by 82%, and view-aware rules removed 15 depth alerts that
cannot be observed from above. Permutation importance also showed that our best fungus result partly rests on a dataset shortcut.

We learned that the weakest link is not the classifier but the detector and tracker, which follow reflections and bubbles, and that without
labeled sick-fish video the honest claim is limited to "few false alarms on healthy footage". **Future work:** collect Creative Commons side-view
footage of genuinely sick fish and label it; replace the classical detector with a small fine-tuned fish detector behind the same interface; train
on multi-source fungus images; use the stored thumbs-up and thumbs-down feedback for active learning; and recompute the classifier curves in this
repository by running `make retrain` where the datasets exist.

## References

1. Bewley, A., Ge, Z., Ott, L., Ramos, F., Upcroft, B. 2016. Simple Online and Realtime Tracking. IEEE ICIP, 3464-3468. https://arxiv.org/abs/1602.00763
2. Zhang, Y., Sun, P., Jiang, Y., Yu, D., Weng, F., Yuan, Z., Luo, P., Liu, W., Wang, X. 2022. ByteTrack: Multi-Object Tracking by Associating Every Detection Box. ECCV 2022. https://arxiv.org/abs/2110.06864
3. Kuhn, H. W. 1955. The Hungarian Method for the Assignment Problem. Naval Research Logistics Quarterly 2(1-2), 83-97. https://doi.org/10.1002/nav.3800020109
4. Perez-Escudero, A., Vicente-Page, J., Hinz, R. C., Arganda, S., de Polavieja, G. G. 2014. idTracker: tracking individuals in a group by automatic identification of unmarked animals. Nature Methods 11, 743-748. https://doi.org/10.1038/nmeth.2994
5. Yang, L., Liu, Y., Yu, H., Fang, X., Song, L., Li, D., Chen, Y. 2021. Computer Vision Models in Intelligent Aquaculture with Emphasis on Fish Detection and Behavior Analysis: A Review. Archives of Computational Methods in Engineering 28(4), 2785-2816. https://doi.org/10.1007/s11831-020-09486-2
6. Cui, M., Liu, X., Liu, H., Zhao, J., Li, D., Wang, W. 2025. Fish Tracking, Counting, and Behaviour Analysis in Digital Aquaculture: A Comprehensive Survey. Reviews in Aquaculture 17(1), e13001. https://arxiv.org/abs/2406.17800
7. Wang, Z., et al. 2023. Abnormal Behavior Monitoring Method of Larimichthys crocea in Recirculating Aquaculture System Based on Computer Vision. Sensors 23(5), 2835. https://doi.org/10.3390/s23052835
8. Li, D., Li, X., Wang, Q., Hao, Y. 2022. Advanced Techniques for the Intelligent Diagnosis of Fish Diseases: A Review. Animals 12(21), 2938. https://doi.org/10.3390/ani12212938
9. Salam, M. A., Khan, R., Shamrat, F. M. J. M., Akter, F., Ali, M. A. 2026. MatsyaDx-BD: An image dataset of freshwater fish diseases from aquaculture farms in Bangladesh (v2). Mendeley Data. https://doi.org/10.17632/sxkynv9t7n.2
10. Olsen, A. S., Rosin, P. L., Jones, C. B., Cable, J., Perkins, S. E. 2025. Computer vision for infectious disease surveillance; Saprolegnia spp. in salmonids. Ecological Informatics, 103567. https://doi.org/10.1016/j.ecoinf.2025.103567
11. Bonnichsen, R., Nielsen, G. G. B., Dam, J. S., Schroder-Petersen, D., Buchmann, K. 2025. AI-Driven Realtime Monitoring of Early Indicators for Ichthyophthirius multifiliis Infection of Rainbow Trout. Journal of Fish Diseases 48(1), e14027. https://doi.org/10.1111/jfd.14027
12. Pedregosa, F., et al. 2011. Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research 12. https://arxiv.org/abs/1201.0490
13. Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., Liu, T.-Y. 2017. LightGBM: A Highly Efficient Gradient Boosting Decision Tree. NeurIPS 30. https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html
14. Chen, T., Guestrin, C. 2016. XGBoost: A Scalable Tree Boosting System. KDD 2016. https://arxiv.org/abs/1603.02754
15. Friedman, J. H. 2001. Greedy Function Approximation: A Gradient Boosting Machine. Annals of Statistics 29(5), 1189-1232. https://doi.org/10.1214/aos/1013203451
16. Dalal, N., Triggs, B. 2005. Histograms of Oriented Gradients for Human Detection. CVPR 2005. https://doi.org/10.1109/CVPR.2005.177
17. Ojala, T., Pietikainen, M., Maenpaa, T. 2002. Multiresolution gray-scale and rotation invariant texture classification with local binary patterns. IEEE TPAMI 24(7), 971-987. https://doi.org/10.1109/TPAMI.2002.1017623
18. Zivkovic, Z. 2004. Improved adaptive Gaussian mixture model for background subtraction. ICPR 2004, vol. 2, 28-31. https://doi.org/10.1109/ICPR.2004.1333992
19. Mahmud, M. F., Nusrat, Z., Pan, W. D. 2026. Comparative Evaluation of Perceptual Hashing and Deep Embedding Methods for Robust and Efficient Image Deduplication. Electronics 15(7), 1493. https://doi.org/10.3390/electronics15071493
20. Kapoor, S., Narayanan, A. 2023. Leakage and the reproducibility crisis in machine-learning-based science. Patterns 4(9), 100804. https://doi.org/10.1016/j.patter.2023.100804
21. Breiman, L. 2001. Random Forests. Machine Learning 45(1), 5-32. https://doi.org/10.1023/A:1010933404324
22. Fisher, A., Rudin, C., Dominici, F. 2019. All Models are Wrong, but Many are Useful: Learning a Variable's Importance by Studying an Entire Class of Prediction Models Simultaneously. JMLR 20(177), 1-81. https://www.jmlr.org/papers/v20/18-760.html
23. Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., Wirth, R. 2000. CRISP-DM 1.0: Step-by-step data mining guide. CRISP-DM Consortium.
24. Studer, S., Bui, T. B., Drescher, C., Hanuschkin, A., Winkler, L., Peters, S., Muller, K.-R. 2021. Towards CRISP-ML(Q): A Machine Learning Process Model with Quality Assurance Methodology. Machine Learning and Knowledge Extraction 3(2), 392-413. https://doi.org/10.3390/make3020020
25. Lops, P., de Gemmis, M., Semeraro, G. 2011. Content-based Recommender Systems: State of the Art and Trends. In: Recommender Systems Handbook, Springer, 73-105. https://doi.org/10.1007/978-0-387-85820-3_3
26. Wang, B. 2025. FHA-MTT_data: videos, annotations and multi-object tracking results of crucian carp in healthy and diseased states. Zenodo, record 17518455 (CC BY 4.0). https://doi.org/10.5281/zenodo.17518455

*Reference notes: [7] shows a truncated author list on the publisher page. The statement that permutation of a variable's values to measure importance originates in [21] rests on general knowledge and should be checked against the paper; [22] studies a related but different quantity (model class reliance). Entries [10] and [11] were confirmed from records, not full text.*
