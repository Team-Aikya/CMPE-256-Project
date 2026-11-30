"""Cut short, cropped, normal-mp4 clips out of the long FHA-MTT recordings (owner: P1, task P1-02/P1-03).
  python scripts/make_real_clips.py [--offsets 60,900] [--seconds 30]
Why: the raw `.video` files are 2880x1620, ~90 min, with a broken frame count and a burned-in timestamp.
Output: resources/videos/fha_mtt/clips/*.mp4 (gitignored) + resources/benchmark/real_clips.json (committed).
Labels are NOT invented: every clip is written with "labeled": false until a human fills `expected`.
"""
import argparse
import glob
import json
import os
import sys

import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "resources", "videos", "fha_mtt", "extracted", "FHA-MTT_data", "video_data")
OUT = os.path.join(ROOT, "resources", "videos", "fha_mtt", "clips")
MANIFEST = os.path.join(ROOT, "resources", "benchmark", "real_clips.json")

# Tub interior in the 2880x1620 frame (excludes the room and the burned-in timestamp at the bottom-left).
X0, X1, Y0, Y1 = 870, 2070, 420, 1215
SCALE = 0.8          # 1200x795 -> 960x636
SRC_FPS, OUT_FPS = 25, 5


def cut(video_path, offsets, seconds):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print("cannot open", video_path)
        return []
    vid = os.path.basename(video_path).split(".")[0]
    made = []
    pos = 0
    step = SRC_FPS // OUT_FPS
    size = (int((X1 - X0) * SCALE), int((Y1 - Y0) * SCALE))
    for off in sorted(offsets):
        start = off * SRC_FPS
        while pos < start:  # skip forward (raw stream: no reliable seeking)
            if not cap.grab():
                cap.release()
                return made
            pos += 1
        name = f"fha_{vid[-6:]}_t{off}s.mp4"
        path = os.path.join(OUT, name)
        w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), OUT_FPS, size)
        n_out, want = 0, seconds * OUT_FPS
        for i in range(seconds * SRC_FPS):
            ok, fr = cap.read()
            if not ok:
                break
            pos += 1
            if i % step == 0:
                w.write(cv2.resize(fr[Y0:Y1, X0:X1], size, interpolation=cv2.INTER_AREA))
                n_out += 1
        w.release()
        if n_out < 0.8 * want:  # stream ended early: discard partial clip
            os.remove(path)
            break
        made.append((name, vid, off, n_out))
        print(f"  wrote {name} ({n_out} frames)")
    cap.release()
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offsets", default="60,900", help="start seconds inside each recording, comma separated")
    ap.add_argument("--seconds", type=int, default=30)
    a = ap.parse_args()
    offsets = [int(x) for x in a.offsets.split(",") if x]
    videos = sorted(glob.glob(os.path.join(SRC, "*.video")))
    if not videos:
        sys.exit("No FHA-MTT videos found. Run: python scripts/fetch_resources.py fetch fha_mtt && ... extract fha_mtt")
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    old = {}
    if os.path.exists(MANIFEST):  # keep human-written labels when re-running
        old = {c["clip_id"]: c for c in json.load(open(MANIFEST)).get("clips", [])}
    keep = [c for c in old.values() if not c["clip_id"].startswith("fha_")]  # e.g. Mixkit entries
    clips = []
    for v in videos:
        print(os.path.basename(v))
        for name, vid, off, n_out in cut(v, offsets, a.seconds):
            cid = name[:-4]
            entry = old.get(cid) or {
                "clip_id": cid,
                "path": os.path.relpath(os.path.join(OUT, name), ROOT),
                "description": f"FHA-MTT recording {vid}, {off}s to {off + a.seconds}s, top-down tub view, cropped",
                "view": "top_down",
                "labeled": False,
                "expected": None,
                "notes": "Top-down view: surface_gasping / bottom_sitting cannot be judged. Unlabeled until a human fills expected.",
            }
            clips.append(entry)
    clips += keep
    json.dump({"schema_version": "1.0", "source": "fha_mtt", "clips": clips}, open(MANIFEST, "w"), indent=1)
    print(f"wrote {len(clips)} clips -> {OUT}\nmanifest -> {MANIFEST}")


if __name__ == "__main__":
    main()
