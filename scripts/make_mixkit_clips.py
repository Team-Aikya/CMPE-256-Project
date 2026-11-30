"""Cut short, downscaled healthy side-view clips from the Mixkit stock tanks (owner: P1, task P1-03).
  python scripts/make_mixkit_clips.py
Input: resources/videos/mixkit_aquarium/<id>.mp4 (gitignored; Mixkit License, see resources/SOURCES.md).
Output: resources/videos/mixkit_aquarium/clips/mixkit_<id>.mp4 + entries appended to resources/benchmark/real_clips.json.
Labels: stock footage of calm, healthy-looking fish, so `normal: true`. This was checked by eye on contact sheets, not by a vet.
"""
import json
import os

import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "resources", "videos", "mixkit_aquarium")
OUT = os.path.join(SRC, "clips")
MANIFEST = os.path.join(ROOT, "resources", "benchmark", "real_clips.json")
OUT_FPS, WIDTH, SECONDS = 10, 640, 20

# id -> description (every one is a side view of a healthy-looking tank)
CLIPS = {
    "10051": "mixed community of large fish with rocks, many fish, busy",
    "10274": "single lionfish drifting in a dark tank",
    "14490": "planted tank with small guppy-like fish",
    "17950": "single lionfish in blue light",
    "16153": "lionfish close up in blue light",
    "4021": "piranhas and other fish in a planted tank",
}


def cut(vid):
    cap = cv2.VideoCapture(os.path.join(SRC, f"{vid}.mp4"))
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(fps / OUT_FPS))
    w, h = int(cap.get(3)), int(cap.get(4))
    size = (WIDTH, int(h * WIDTH / w) // 2 * 2)
    path = os.path.join(OUT, f"mixkit_{vid}.mp4")
    wr = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), OUT_FPS, size)
    n = 0
    i = 0
    while n < SECONDS * OUT_FPS:
        ok, fr = cap.read()
        if not ok:
            break
        if i % step == 0:
            wr.write(cv2.resize(fr, size, interpolation=cv2.INTER_AREA))
            n += 1
        i += 1
    wr.release()
    cap.release()
    return path if n else None


def main():
    os.makedirs(OUT, exist_ok=True)
    data = json.load(open(MANIFEST))
    old = {c["clip_id"]: c for c in data["clips"]}
    for vid, desc in CLIPS.items():
        cid = f"mixkit_{vid}"
        path = cut(vid)
        if not path:
            print("skip", vid)
            continue
        old.setdefault(cid, {  # keep an existing entry (and any human edits) as is
            "clip_id": cid,
            "path": os.path.relpath(path, ROOT),
            "description": f"Mixkit stock clip {vid}: {desc}. Side view, first {SECONDS}s, downscaled.",
            "view": "side",
            "labeled": True,
            "expected": {"alert_labels": [], "normal": True, "windows": []},
            "notes": "Healthy-looking tank footage (checked by eye). Use for false-alarm checks only.",
        })
        print("wrote", cid)
    data["clips"] = list(old.values())
    data["source"] ="fha_mtt+mixkit_aquarium"
    json.dump(data, open(MANIFEST, "w"), indent=1)


if __name__ == "__main__":
    main()
