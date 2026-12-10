"""Build the presentation deck.   python scripts/make_deck.py  ->  docs/presentation/AquaWatch_Deck.pptx
Numbers that were measured in this repo are read from data/ablations.json and data/p3/autotune.json; classifier numbers come from
docs/metrics/recorded_metrics.json (recorded by P4). Figures come from docs/metrics/figures/ (run `make metrics` first).
Speaker notes hold the script for each slide. Needs python-pptx and Pillow.
"""
from __future__ import annotations

import json
import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "metrics", "figures")
OUT = os.path.join(ROOT, "docs", "presentation", "AquaWatch_Deck.pptx")
INK, MUTED, ACC, SOFT, WHITE = RGBColor(0x1B, 0x2A, 0x3A), RGBColor(0x5B, 0x6B, 0x7B), RGBColor(0x1F, 0x6F, 0x8B), RGBColor(0xEE, 0xF4, 0xF7), RGBColor(255, 255, 255)
RED, GREEN, ORANGE = RGBColor(0xC0, 0x39, 0x2B), RGBColor(0x3A, 0x9D, 0x5D), RGBColor(0xDD, 0x8A, 0x2C)


def load(path):
    p = os.path.join(ROOT, path)
    return json.load(open(p)) if os.path.isfile(p) else None


ABL, AUTO, REC = load("data/ablations.json"), load("data/p3/autotune.json"), load("docs/metrics/recorded_metrics.json")


def row(group, name):
    for r in (ABL or {}).get("rows", []):
        if r["group"] == group and r["name"] == name:
            return r
    return None


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = prs.slide_width, prs.slide_height


def text(slide, x, y, w, h, s, size=18, bold=False, color=INK, align=None, font="Calibri"):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    lines = s if isinstance(s, list) else [s]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run()
        r.text = ln
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(size), bold, color, font
        if align:
            p.alignment = align
    return tb


def bullets(slide, x, y, w, h, items, size=18, gap=8):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        head, _, tail = it.partition("::")
        r = p.add_run()
        r.text = "• " + (head if tail else it)
        r.font.size, r.font.color.rgb, r.font.name, r.font.bold = Pt(size), INK, "Calibri", bool(tail)
        if tail:
            r2 = p.add_run()
            r2.text = tail
            r2.font.size, r2.font.color.rgb, r2.font.name = Pt(size), INK, "Calibri"
        p.space_after = Pt(gap)
    return tb


def new(title, subtitle=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, Inches(1.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACC
    bar.line.fill.background()
    text(s, Inches(0.5), Inches(0.18), Inches(12.3), Inches(0.7), title, 30, True, WHITE)
    if subtitle:
        text(s, Inches(0.5), Inches(1.15), Inches(12.3), Inches(0.5), subtitle, 16, False, MUTED)
    text(s, Inches(0.5), Inches(7.05), Inches(8), Inches(0.3), "AquaWatch • Team Aikya • CMPE 256", 10, False, MUTED)
    s.notes_slide.notes_text_frame.text = notes
    return s


def picture(slide, name, x, y, w, h):
    p = os.path.join(FIG, name)
    if not os.path.isfile(p):
        text(slide, x, y, w, Inches(0.5), f"[figure {name} not generated: run make metrics]", 12, False, RED)
        return
    iw, ih = Image.open(p).size
    sc = min(w / iw, h / ih)
    pw, ph = int(iw * sc), int(ih * sc)
    slide.shapes.add_picture(p, x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)


def card(slide, x, y, w, h, head, body, color=ACC, size=14):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    box.adjustments[0] = 0.06
    box.fill.solid()
    box.fill.fore_color.rgb = SOFT
    box.line.color.rgb = color
    text(slide, x + Inches(0.15), y + Inches(0.08), w - Inches(0.3), Inches(0.4), head, size + 2, True, color)
    text(slide, x + Inches(0.15), y + Inches(0.5), w - Inches(0.3), h - Inches(0.55), body, size, False, INK)


def table(slide, x, y, w, rows, colw=None, size=12, rowh=0.36):
    t = slide.shapes.add_table(len(rows), len(rows[0]), x, y, w, Inches(rowh * len(rows))).table
    for c in range(len(rows[0])):
        if colw:
            t.columns[c].width = int(w * colw[c])
    for r, rw in enumerate(rows):
        for c, v in enumerate(rw):
            cell = t.cell(r, c)
            cell.text = str(v)
            para = cell.text_frame.paragraphs[0]
            para.font.size, para.font.name = Pt(size), "Calibri"
            para.font.bold = r == 0
            para.font.color.rgb = WHITE if r == 0 else INK
            cell.fill.solid()
            cell.fill.fore_color.rgb = ACC if r == 0 else (SOFT if r % 2 else WHITE)


# ---------------------------------------------------------------- slides
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
bg.fill.solid()
bg.fill.fore_color.rgb = ACC
bg.line.fill.background()
text(s, Inches(0.8), Inches(2.0), Inches(11.5), Inches(1.2), "AquaWatch", 60, True, WHITE)
text(s, Inches(0.8), Inches(3.2), Inches(11.5), Inches(1.2), "Screening aquarium fish health from video, with explainable alerts and product recommendations", 26, False, WHITE)
text(s, Inches(0.8), Inches(5.2), Inches(11.5), Inches(1.0), ["Team Aikya • CMPE 256 • San José State University", "[Author 1] • [Author 2] • [Author 3] • [Author 4]"], 18, False, WHITE)
s.notes_slide.notes_text_frame.text = "Introduce the team and the project in one sentence: we take an aquarium video, find sick-looking fish, and tell the owner what to do."

s = new("The problem", "Treatable fish illness is noticed too late",
        "Owners lose fish to ich, fin rot and fungus because they notice only after it spreads. The early signs exist: fish move differently and show visible marks. A camera can watch all day.")
card(s, Inches(0.5), Inches(1.9), Inches(4.0), Inches(2.6), "Behavior changes", "Gasping at the surface, resting on the bottom, sluggish or darting swimming, hiding from the group.")
card(s, Inches(4.7), Inches(1.9), Inches(4.0), Inches(2.6), "Visible signs", "White speckles (ich), torn or frayed fins (fin rot), cotton-like patches (fungus).", ORANGE)
card(s, Inches(8.9), Inches(1.9), Inches(3.9), Inches(2.6), "Our constraints", "CPU only, offline, no API keys or LLM. Every alert explainable. Small, weakly labeled data.", GREEN)
text(s, Inches(0.5), Inches(4.9), Inches(12.3), Inches(1.5), ["Question: given a recorded tank video, can an ordinary laptop flag the fish that need attention, say when and why, and tell the owner what to do?",
                                                           "A screening aid, not veterinary advice."], 20)

s = new("What AquaWatch does", "Input, pipeline and output",
        "P1 introduces the pipeline. Four stages connected by typed contracts. Video in, ranked alerts and advice out.")
steps = [("Video", "mp4 / mov / avi / mkv"), ("Perception", "detect + track fish"), ("Behavior + Disease", "5 motion rules, 3 visible signs"), ("Fusion", "merge, rank, escalate"), ("Recommender", "steps + products")]
for i, (h, b) in enumerate(steps):
    x = Inches(0.5 + i * 2.5)
    box = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, x, Inches(2.0), Inches(2.4), Inches(1.3))
    box.fill.solid()
    box.fill.fore_color.rgb = ACC if i % 2 == 0 else RGBColor(0x2B, 0x6C, 0xB0)
    box.line.fill.background()
    text(s, x + Inches(0.35), Inches(2.15), Inches(1.9), Inches(1.0), h, 15, True, WHITE)
    text(s, x, Inches(3.4), Inches(2.4), Inches(0.9), b, 13, False, MUTED, PP_ALIGN.CENTER)
bullets(s, Inches(0.5), Inches(4.6), Inches(12.3), Inches(2.3), [
    "Output:: ranked alerts with timestamps, confidence and the numbers behind them; annotated video; close-up snapshots; recommendations",
    "Interfaces:: Streamlit app, command line, REST API; one Docker image",
    "Labels:: 5 behavior (gasping, bottom-sitting, lethargy, erratic swimming, isolation) + 3 visible (white spots, fin damage, fungus)"], 17)

s = new("Methodology: CRISP-DM", "Six phases, with evaluation sending us back to earlier ones",
        "We followed CRISP-DM. Each phase has an artifact in the repo, listed in docs/methodology/CRISP-DM.md.")
phases = [("1 Business", "goal, constraints, success criteria"), ("2 Data", "sources, licenses, inspection"), ("3 Preparation", "dedupe, group split, clips"),
          ("4 Modeling", "tracker, rules, classifier, ablations"), ("5 Evaluation", "metrics, scorecard, failures"), ("6 Deployment", "app, API, Docker, CI")]
for i, (h, b) in enumerate(phases):
    card(s, Inches(0.4 + (i % 3) * 4.2), Inches(1.9 + (i // 3) * 2.2), Inches(4.0), Inches(2.0), h, b, ACC if i < 5 else GREEN, 15)
text(s, Inches(0.5), Inches(6.35), Inches(12.3), Inches(0.6), "Iteration example: 399 behavior and 28 visual false alarms on healthy clips sent us back from evaluation to modeling (gates and guards).", 15, False, MUTED)

s = new("Data", "Videos to test the pipeline, images to train the classifier",
        "Three video sources and six image datasets. FHA-MTT clips are unlabeled, Mixkit clips are healthy, seed clips are synthetic with exact labels.")
table(s, Inches(0.5), Inches(1.8), Inches(6.1), [["Video source", "Clips", "Labels"], ["Synthetic seed", "10", "exact"], ["FHA-MTT (CC BY 4.0)", "10", "none per clip"], ["Mixkit stock", "6", "healthy, by eye"]], [0.5, 0.15, 0.35], 14, 0.5)
table(s, Inches(6.9), Inches(1.8), Inches(5.9), [["Image data", "Value"], ["Public datasets", "6"], ["Raw images", "6,839"], ["Duplicates removed", "413"], ["Out-of-scope annotations dropped", "3,874"], ["Clean, leak-free crops", "2,931"]], [0.65, 0.35], 14, 0.45)
bullets(s, Inches(0.5), Inches(4.6), Inches(12.3), Inches(2.3), [
    "Gap:: no public aquarium video is labeled with the behaviors we detect, so behavior is tested on synthetic clips and on healthy footage",
    "Imbalance:: 74% of images are healthy; white spots has only 136 training images",
    "Visual inspection:: about 20 images per class per source caught mislabeled anchor worms filed under fungal disease"], 16)

s = new("Data engineering: no leakage", "Split by source group, not by image",
        "Roboflow exports contain augmented copies of one photo. We group copies, de-duplicate with a flip-aware perceptual hash, and keep one image per fish in validation and test.")
picture(s, "04_dataset_splits.png", Inches(0.4), Inches(1.7), Inches(8.0), Inches(5.2))
bullets(s, Inches(8.6), Inches(1.9), Inches(4.4), Inches(4.8), [
    "64-bit dHash against image and mirror image", "Roboflow copies grouped before splitting", "70/15/15, seed 42", "Val and test: one image per unique fish", "Train: 2,373 images (4,746 with flips)"], 16)

s = new("Methods: perception and behavior", "Classical, explainable, CPU only",
        "P2 and P3. Detection with color, contrast and a slow background model. Hungarian matching for tracking. Five rules on speed, zone, turning and neighbor distance.")
card(s, Inches(0.5), Inches(1.8), Inches(6.0), Inches(2.4), "Perception (P2)", "HSV saliency + local contrast + slow MOG2 background model. Hungarian assignment on overlap and distance, constant-velocity prediction, gap interpolation. 5 fps, 640 px.")
card(s, Inches(6.8), Inches(1.8), Inches(6.0), Inches(2.4), "Behavior rules (P3)", "Median / p90 speed, time near top or bottom, turning per step, neighbor distance. Five rules with calibrated thresholds; depth rules off for top-down clips.", ORANGE)
bullets(s, Inches(0.5), Inches(4.5), Inches(12.3), Inches(2.4), [
    "Fusion:: merge overlapping alerts, join tracker fragments, escalate to critical when behavior and visible signs agree on one fish",
    "Why rules:: no labeled sick-fish video exists to train on; thresholds are tuned by cross-validated search"], 17)

s = new("Methods: disease classifier", "790 hand-built features, three boosted-tree classifiers",
        "P4. Each fish crop becomes a 790-value vector. Three independent binary classifiers, so one fish can show several signs.")
table(s, Inches(0.5), Inches(1.8), Inches(7.2), [["Feature block", "Values"], ["Aspect and size", "3"], ["HSV + Lab histograms", "76"], ["Center vs border colour", "60"], ["Top-hat / opening", "24"], ["Edges (Sobel, Laplacian, Canny)", "16"], ["LBP texture", "32"], ["HOG 64x64 + 3 baseline scores", "579"]], [0.75, 0.25], 13, 0.42)
bullets(s, Inches(8.0), Inches(1.8), Inches(5.0), Inches(5.0), [
    "Model:: HistGradientBoosting, one binary model per sign",
    "Output:: sigmoid probability; per-label logit bias tuned on validation",
    "Size:: 2.5 MB, about 15 ms per crop",
    "Real-clip guards:: skip crops under 48 px, stricter confidence floors"], 16)

s = new("Why these parameters", "Loss, activation, normalization, augmentation",
        "This is the rationale table from the app's Model & metrics tab. Every choice maps to a property of the data: imbalance, symmetry, small size.")
table(s, Inches(0.4), Inches(1.5), Inches(12.5), [
    ["Choice", "What we use", "Why"],
    ["Loss", "Binary log-loss per label, balanced class weights", "Calibrated probabilities; stops 'predict healthy' on 74% healthy data"],
    ["Activation", "Sigmoid per label, no hidden layers", "A fish can show several signs; trees have no hidden activations"],
    ["Normalization", "128x128 crops, normalized histograms, HOG L2-Hys, scaling for linear/SVM, boxes in 0..1", "Comparable across fish size, camera and resolution"],
    ["Augmentation", "Horizontal flip, train only (2,373 to 4,746)", "Mirrored fish is valid; up/down is not; colour is the signal"],
    ["Boosting", "200 iterations, depth 6, lr 0.06, L2 1.0", "Shallow trees, small steps: little data per class"],
    ["Split", "70/15/15 by source group", "Prevents leakage from augmented copies"]], [0.14, 0.43, 0.43], 12, 0.62)

s = new("Alternatives we compared", "Three model families, then cross-validation without augmentation",
        "Boosted trees won on validation. Cross-validation without augmentation shows why: with about 446 training fish per fold every model loses minority-class recall.")
picture(s, "02_model_selection.png", Inches(0.4), Inches(1.6), Inches(8.6), Inches(5.3))
bullets(s, Inches(9.2), Inches(1.9), Inches(3.9), Inches(4.8), [
    "Validation macro-F1:: HGB 0.770, SVM 0.655, LogReg 0.551",
    "5-fold CV macro-F1:: about 0.43 to 0.50 without augmentation",
    "Flip augmentation, boosting and bias calibration:: 0.794 held-out"], 15)

s = new("Results: held-out classifier", "279 unseen fish (numbers recorded by P4)",
        "Macro-F1 0.794 and top-1 0.867 against 0.164 and 0.161 for the untrained baseline. White spots has only 14 test fish, so its number is uncertain.")
picture(s, "01_per_class_prf.png", Inches(0.4), Inches(1.6), Inches(8.0), Inches(5.3))
bullets(s, Inches(8.6), Inches(1.9), Inches(4.4), Inches(4.8), [
    "Macro-F1:: 0.794 (baseline 0.164)", "Top-1 accuracy:: 0.867 (baseline 0.161)", "Weakest:: white spots (14 fish), fin damage (37)",
    "Confusion matrix, ROC, PR:: produced by make retrain; not run here"], 16)

s = new("Interpretability: a shortcut found", "Permutation importance",
        "Shuffling the three aspect-and-size values drops fungus F1 by 0.51. All fungus images come from one dataset, so the model partly learned framing. The 0.944 fungus F1 probably overstates real performance.")
picture(s, "03_permutation_importance.png", Inches(0.4), Inches(1.6), Inches(7.6), Inches(5.3))
bullets(s, Inches(8.2), Inches(1.9), Inches(4.8), Inches(4.8), [
    "White spots:: colour histograms (0.47) and centre-vs-border colour (0.39)", "Fin damage:: colour and edge features",
    "Fungus:: aspect and size (0.51) is a dataset shortcut", "Action:: report it; collect multi-source fungus images"], 16)

g = row("duration", "8")
s = new("Ablation: stages and the track-length gate", "Measured in this repository on 10 seed + 16 real clips",
        "Making the behavior stage real adds false alarms on healthy clips. A minimum track length of 8 seconds cut them from 17.3 to 3.2 per minute without hurting the seed clips.")
picture(s, "06_stage_ablation.png", Inches(0.3), Inches(1.5), Inches(6.6), Inches(2.6))
picture(s, "07_duration_tradeoff.png", Inches(7.0), Inches(1.5), Inches(6.0), Inches(3.8))
bullets(s, Inches(0.5), Inches(4.4), Inches(6.4), Inches(2.5), [
    "Real disease stage:: 0 false alarms on healthy clips",
    "Real behavior stage:: 3 of 6 healthy clips still alert",
    "Gate 0 s to 8 s:: false alarms 17.31 to 3.15 per min (-82%)",
    "Gate 12 s:: seed F1 falls to 0.571"], 15)

v = {r["name"]: r for r in (ABL or {}).get("rows", []) if r["group"] == "view"}
s = new("Ablation: view awareness and disease guards", "Domain rules that pay for themselves",
        "From above, surface and bottom cannot be seen. View-aware rules removed 15 surface and bottom alerts on the top-down clips (23 alerts without them, 13 with). For disease, a 48 pixel crop floor removed the false visual alerts on real clips.")
picture(s, "10_view_awareness.png", Inches(0.3), Inches(1.5), Inches(5.0), Inches(3.4))
picture(s, "09_p4_guards.png", Inches(5.5), Inches(1.5), Inches(7.5), Inches(3.4))
bullets(s, Inches(0.5), Inches(5.1), Inches(12.3), Inches(1.9), [
    "View-aware vs blind:: 13 vs 23 alerts on the 10 top-down clips",
    "Disease guards:: visual alerts on real clips fall from 4 (no floor) to 0 at 48 px and 7 when the top-down fin gate is off"], 16)

s = new("Tuning the behavior rules", "5-fold CV grouped by clip, random search, parallel speed-up",
        "Shipped thresholds score 0.939 F1; tuned thresholds score 1.0 on the synthetic data. We did not adopt them because a perfect score on synthetic clips is not evidence for real tanks.")
picture(s, "11_p3_autotune.png", Inches(0.3), Inches(1.5), Inches(12.7), Inches(4.2))
bullets(s, Inches(0.5), Inches(5.8), Inches(12.3), Inches(1.2), [
    "Median speed is the most important feature (F1 drop 0.40); 2,000 candidates ran 4.2x faster on 9 cores"], 16)

s = new("The recommender", "From alerts to first steps and products",
        "P1. Content-based: each of 15 products says how strongly it helps each label. Issue weight is severity times confidence. At most 6 products, 2 per category. Verified product pages and images, search links as fallback. Not veterinary advice.")
card(s, Inches(0.5), Inches(1.8), Inches(4.0), Inches(2.4), "1. Score", "Issue weight = severity x confidence.\nProduct score = sum of weight x strength.")
card(s, Inches(4.7), Inches(1.8), Inches(4.0), Inches(2.4), "2. Diversify", "At most 6 products, at most 2 per category, specific treatments first.", ORANGE)
card(s, Inches(8.9), Inches(1.8), Inches(3.9), Inches(2.4), "3. Present", "Numbered first steps, product card with image, product page, Amazon and Chewy search.", GREEN)
bullets(s, Inches(0.5), Inches(4.6), Inches(12.3), Inches(2.3), [
    "Checked by unit tests:: ranking, caps, healthy gives nothing, link format, catalog validity",
    "Not evaluated:: no user study, so no claim that the advice helps owners",
    "Disclaimer shown with every recommendation"], 17)

s = new("Deployment and pipeline", "One image, two services, automated checks",
        "Docker image for UI and API, verified for amd64. Cloud Run deployment worked and was taken down; GitHub Actions run the tests and evaluation.")
card(s, Inches(0.5), Inches(1.8), Inches(4.0), Inches(2.5), "Package", "One Docker image; SERVICE=ui or api; honors $PORT. FastAPI /analyze, /recommend, /feedback.")
card(s, Inches(4.7), Inches(1.8), Inches(4.0), Inches(2.5), "Cloud", "Deployed to Cloud Run (1 instance, 2 GiB) and verified, then taken down. Redeploy steps in the repo.", ORANGE)
card(s, Inches(8.9), Inches(1.8), Inches(3.9), Inches(2.5), "Pipeline", "GitHub Actions: tests on every push; weekly train-evaluate-publish workflow with TensorBoard logs.", GREEN)
bullets(s, Inches(0.5), Inches(4.7), Inches(12.3), Inches(2.2), [
    "Speed:: 4.7x to 22x faster than real time on a laptop CPU",
    "TensorBoard:: make tensorboard shows metrics, sweeps and all figures",
    "Retrain:: make retrain rebuilds splits, retrains, evaluates and redraws curves (needs the datasets)"], 16)

s = new("What does not work", "Failure modes we found and kept",
        "Be direct about limits. Reflections and bubbles are tracked as fish. Recall on real sick fish is unknown because no labeled footage exists.")
bullets(s, Inches(0.5), Inches(1.8), Inches(12.3), Inches(5.0), [
    "Handheld phone video through glass:: 79 tracks for 2 fish and 7 false fin-damage alerts (bubbles and a reflection)",
    "One lionfish counted as 61 fish:: the verdict is right but the count is wrong",
    "Look-alike species:: stripes and spines can resemble white spots or fin damage",
    "Erratic swimming missed on a seed clip:: tracker splits the fish; fragments turn 1.1 rad/step, below 1.5. Fixing it needs gate <= 4 s and turn 1.0, which raises healthy false alarms 21 to 28 times",
    "Recall on real sick fish:: unknown, no labeled sick footage exists",
    "Fungus score:: partly a dataset shortcut"], 19, 12)

s = new("Conclusion and future work", None,
        "Summarize: a reproducible CPU-only pipeline, honest metrics, ablations that show what matters, and a clear list of what is missing.")
bullets(s, Inches(0.5), Inches(1.5), Inches(6.0), Inches(5.3), [
    "Classifier:: 0.794 macro-F1 vs 0.164 baseline",
    "Gate:: -82% false alarms on healthy clips",
    "View rules:: 15 impossible depth alerts removed",
    "Fast:: 4.7x to 22x real time on a CPU",
    "Honest:: limits and a dataset shortcut reported"], 19, 12)
text(s, Inches(6.9), Inches(1.5), Inches(6.0), Inches(0.5), "Next", 22, True, ACC)
bullets(s, Inches(6.9), Inches(2.1), Inches(6.0), Inches(4.6), [
    "Label real side-view footage of sick fish",
    "Fine-tuned fish detector behind the same interface",
    "Multi-source fungus images",
    "Active learning from thumbs-up / thumbs-down feedback",
    "Recompute classifier curves with make retrain"], 18, 10)

s = new("Demo and questions", "Live app: Try a sample > seed: ich_white_spots",
        "Switch to the live app. Show the verdict, the annotated video, the finding card and the What you can do section. Then open the Model & metrics tab.")
bullets(s, Inches(0.5), Inches(1.9), Inches(12.3), Inches(4.5), [
    "1. Try a sample > seed: ich_white_spots > Analyze sample",
    "2. Annotated video, finding card, What you can do (steps and products)",
    "3. Model & metrics tab: inputs and outputs, why each parameter, figures",
    "4. A real healthy clip (real: mixkit_10274): no problems found",
    "Repo: README, paper, methodology, metrics, deploy handoff"], 22, 14)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("wrote", os.path.relpath(OUT, ROOT), f"({len(prs.slides)} slides)")
