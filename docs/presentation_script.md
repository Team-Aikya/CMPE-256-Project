# AquaWatch: 5-minute presentation script

Four speakers, about 4:45 in total at a relaxed pace (roughly 130 words per minute, about 620 spoken words). Read it as written, or put it in
your own words. Lines in *italics* are on-screen cues, not spoken. Have the app open at http://localhost:8501 on
**Try a sample**, with `seed: ich_white_spots` selected.

| Part | Speaker | Time |
|---|---|---|
| 1. The problem and the pipeline | P1 | 0:00 to 0:40 |
| 2. Finding and tracking the fish | P2 | 0:40 to 1:20 |
| 3. Reading the behavior | P3 | 1:20 to 2:10 |
| 4. Spotting visible disease | P4 | 2:10 to 3:05 |
| 5. The recommender, demo and wrap-up | P1 | 3:05 to 4:45 |

---

## 1. The problem and the pipeline (P1, 0:40)

*Slide: title, then the pipeline diagram.*

Hi everyone, we're Team Aikya, and this is AquaWatch. Aquarium owners often lose fish to treatable illnesses like ich,
fin rot and fungus, because they notice too late. The early signs are there: fish move differently, and they show
visible marks.

AquaWatch takes a video of a tank and checks for both: five behavior signs, and three visible signs. It runs offline on
a laptop CPU. We built it as four stages that only talk through locked data contracts, so the four of us could work in
parallel. I own the interface and the recommender. P2, you're up.

## 2. Finding and tracking the fish (P2, 0:40)

*Slide: annotated video with boxes and track numbers.*

Thanks. My stage turns a raw video into tracks: one numbered box per fish, over time.

Detection is classical computer vision, not a neural network. We combine color, local contrast, and a slow background
model, so a resting fish doesn't vanish. To follow fish between frames we use the Hungarian algorithm over box overlap
and distance, and we fill short gaps by interpolation.

We process five frames a second, which makes the full pipeline run about five to twenty times faster than real time on
a laptop. The honest limit: on cluttered tanks it can still box rocks or reflections. P3, over to you.

## 3. Reading the behavior (P3, 0:50)

*Slide: the five behavior rules and a speed plot.*

Thanks. For every track I compute speed, time near the top or bottom, turning, and distance from the other fish. Five
rules turn those numbers into alerts: gasping at the surface, sitting on the bottom, lethargy, erratic darting, and
isolation. Every alert stores the numbers behind it.

Then fusion cleans up. It merges overlapping alerts, joins fragments when the tracker changes a fish's ID, and raises
an alert to critical when the same fish has a behavior problem and a visible sign together.

The key work was avoiding false alarms: on six healthy tank videos, behavior false alarms dropped from 399 to 1.
P4, your turn.

## 4. Spotting visible disease (P4, 0:55)

*Slide: crop of a fish with white spots, and the dataset funnel.*

Thanks. I crop each tracked fish and check three visible signs: white spots, fin damage and fungus. They're independent
checks, so one fish can show more than one.

The hard part was data. We collected 6,839 images from six public datasets, and removed duplicates and out-of-scope
classes, leaving 2,931 clean images. We split by source group, so the same fish never appears in both training and test.

Each crop becomes 790 hand-built color, texture, edge and shape features. Gradient-boosted trees won, reaching 86.7 percent
accuracy on 279 unseen fish, and 0.794 macro-F1, against 0.164 for our baseline. Permutation importance also showed that
our fungus examples came from one dataset, and we report that. P1, back to you.

## 5. The recommender, demo and wrap-up (P1, 1:40)

*Switch to the live app. Click Analyze sample on `seed: ich_white_spots`.*

Detection alone doesn't help an owner, so AquaWatch also recommends what to do. Here's the demo. The verdict says a
possible issue was found. The annotated video shows orange and red boxes where the alerts happen, and the card gives the
time range and plain advice.

*Scroll to "What you can do".*

Below that is the recommender. First come numbered steps. For white spots: start treatment right away, raise the
temperature slowly, and finish the full course. Then come products. Our catalog lists 15, and each one says how
strongly it helps each issue. An issue's weight is its alert severity times confidence, and a product's score adds those
up. We show at most six, with at most two per category, so you get variety.

Each product has a checked link and image, with Amazon and Chewy search as a fallback, and a clear disclaimer: this is a
screening aid, not veterinary advice.

To wrap up, our limits. We have no labeled sick real video yet, so real-world recall is unproven, and the tracker can be
fooled by reflections, as we saw on a phone video of bettas. Next steps are a trained fish detector and real sick-fish
footage. Thanks, we're happy to take questions.

---

## Notes for the team

- **Demo clip:** use a `seed:` sample. No real clip is known to show disease; the real clips show that healthy fish don't trigger false alarms.
- **If the live demo fails:** show `data/out/<clip>/annotated.mp4` from an earlier run, or screenshots in the slides.
- **Numbers** come from `docs/report/AquaWatch_Project_Report.pdf`. Re-check them against `make eval` if you change anything.
- **Cut for time:** drop the interpolation sentence in part 2 and the permutation-importance sentence in part 4.
