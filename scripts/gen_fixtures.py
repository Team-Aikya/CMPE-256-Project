"""Regenerate tests/fixtures/seed_clips.json (owner: P1). Run: make fixtures"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import synth  # noqa: E402
from core.fixtures import SEED_PATH  # noqa: E402


def spec(cid, seed, fish, desc):
    return {"description": desc, "spec": {"clip_id": cid, "seed": seed, "fps": 5, "duration_s": 12,
                                          "width": 480, "height": 360, "fish": fish}}


def group(n=4, start=1):
    return [{"id": i, "move": "normal"} for i in range(start, start + n)]


CLIPS = [
    spec("normal_baseline", 1, group(5), "5 healthy fish, nothing abnormal (false-alarm check)"),
    spec("surface_gasping", 2, group(4) + [{"id": 5, "move": "surface"}], "one fish hangs at the surface"),
    spec("bottom_sitting", 3, group(4) + [{"id": 5, "move": "bottom"}], "one fish sits motionless on the bottom"),
    spec("lethargy", 4, group(4) + [{"id": 5, "move": "lethargic"}], "one fish barely moves in mid-water"),
    spec("erratic_swimming", 5, group(4) + [{"id": 5, "move": "erratic"}], "one fish darts around erratically"),
    spec("isolation", 6, group(4) + [{"id": 5, "move": "isolated"}], "one fish stays far from the group"),
    spec("ich_white_spots", 7, [{"id": 1, "move": "normal"}, {"id": 2, "move": "normal"},
                                {"id": 3, "move": "normal", "visual": ["white_spots"]}, {"id": 4, "move": "normal"}],
         "one fish covered in white spots"),
    spec("fin_damage", 8, [{"id": 1, "move": "normal"}, {"id": 2, "move": "normal", "visual": ["fin_damage"]},
                           {"id": 3, "move": "normal"}, {"id": 4, "move": "normal"}], "one fish with a torn tail"),
    spec("fungus_patch", 9, [{"id": 1, "move": "normal"}, {"id": 2, "move": "normal"}, {"id": 3, "move": "normal"},
                             {"id": 4, "move": "normal", "visual": ["fungus_patch"]}], "one fish with a cotton patch"),
    spec("mixed_sick_fish", 10, group(3) + [{"id": 4, "move": "lethargic", "visual": ["white_spots"]}],
         "one fish both lethargic and spotted (behavior + visual on the same track)"),
]


def main():
    out = []
    for c in CLIPS:
        out.append({"description": c["description"], "spec": c["spec"], "expected": synth.expected_from_spec(c["spec"])})
    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump({"schema_version": "1.0", "clips": out}, f, indent=1)
        f.write("\n")
    print(f"wrote {len(out)} clips -> {SEED_PATH}")


if __name__ == "__main__":
    main()
