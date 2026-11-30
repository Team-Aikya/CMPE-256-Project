"""Dataset preparation for P4 visual disease classifier (P4-02).

Reads raw downloaded datasets under `resources/disease_images/**` (both classification
folder layouts and YOLO object-detection layouts with data.yaml / classes.txt),
crops detection boxes, filters unreadable or tiny (<64 px) images, deduplicates
exact and near-duplicate images across datasets via perceptual dHash so no image
leaks across splits, resizes long side to 224 px, and writes a deterministic
seeded 70/15/15 stratified split to `data/p4/{train,val,test}/<class>/*.jpg`.

Usage:
    python -m p4.data_prep
"""
from __future__ import annotations

import argparse
import hashlib
import os
import random
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

from p4.class_map import TARGET_CLASSES, map_class_name, normalize_name

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
SPLIT_SUBDIRS = {"train", "valid", "val", "test"}


@dataclass
class SampleRecord:
    source_id: str
    group_key: str
    target_class: str
    dhash: str
    sha1: str
    image: np.ndarray


def _base_stem(img_path: Path) -> str:
    """Strip Roboflow `.rf.<hex>` augmentation suffix so augmented copies share one group_key."""
    stem = img_path.stem
    m = re.match(r"^(.+?)\.rf\.[0-9a-f]+$", stem, re.IGNORECASE)
    return m.group(1) if m else stem


class _NearDupIndex:
    """Deterministic near-duplicate detector using 64-bit dHash with Hamming <= max_dist.

    Splits each 64-bit hash into 4x16-bit bands: by the pigeonhole principle, any two
    hashes with Hamming distance <= 3 share at least one identical 16-bit band.
    """

    def __init__(self, max_dist: int = 3) -> None:
        self.max_dist = max_dist
        self._bands: tuple[dict[int, list[int]], ...] = ({}, {}, {}, {})

    @staticmethod
    def _band_keys(h: int) -> tuple[int, int, int, int]:
        return (h & 0xFFFF, (h >> 16) & 0xFFFF, (h >> 32) & 0xFFFF, (h >> 48) & 0xFFFF)

    def seen_or_add(self, hashes: Iterable[int]) -> bool:
        """Check if any hash variant (e.g. original or horizontal flip) matches an existing entry."""
        h_list = list(hashes)
        for h in h_list:
            keys = self._band_keys(h)
            checked: set[int] = set()
            for band, key in zip(self._bands, keys):
                for cand in band.get(key, ()):
                    if cand in checked:
                        continue
                    checked.add(cand)
                    if (h ^ cand).bit_count() <= self.max_dist:
                        return True
        # Register only the canonical (first) hash once accepted
        h0 = h_list[0]
        for band, key in zip(self._bands, self._band_keys(h0)):
            band.setdefault(key, []).append(h0)
        return False


def _compute_dhash_int(img: np.ndarray, hash_size: int = 8) -> int:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    val = 0
    for bit in diff.flatten():
        val = (val << 1) | int(bool(bit))
    return val


def _parse_yolo_box(toks: list[str]) -> tuple[int, float, float, float, float] | None:
    """Parse either 5-token YOLO bbox (cls cx cy w h) or polygon/OBB (cls x1 y1 x2 y2 ...)."""
    if len(toks) < 5:
        return None
    try:
        cls_id = int(float(toks[0]))
        coords = [float(v) for v in toks[1:]]
    except ValueError:
        return None

    if len(coords) == 4:
        cx, cy, bw, bh = coords
        x1, y1 = cx - bw * 0.5, cy - bh * 0.5
        x2, y2 = cx + bw * 0.5, cy + bh * 0.5
    elif len(coords) >= 6 and len(coords) % 2 == 0:
        xs = coords[0::2]
        ys = coords[1::2]
        x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
    else:
        return None

    x1 = min(max(x1, 0.0), 1.0)
    y1 = min(max(y1, 0.0), 1.0)
    x2 = min(max(x2, 0.0), 1.0)
    y2 = min(max(y2, 0.0), 1.0)
    if x2 <= x1 or y2 <= y1:
        return None
    return cls_id, x1, y1, x2, y2


def _enclosing_fish_box(
    box: tuple[float, float, float, float],
    fish_boxes: list[tuple[float, float, float, float]],
) -> tuple[float, float, float, float] | None:
    """If a disease box (e.g. tail fin rot) sits inside a whole-fish box, return the enclosing fish box."""
    bx1, by1, bx2, by2 = box
    b_area = max((bx2 - bx1) * (by2 - by1), 1e-9)
    best: tuple[float, float, float, float] | None = None
    best_area = float("inf")
    for fx1, fy1, fx2, fy2 in fish_boxes:
        f_area = (fx2 - fx1) * (fy2 - fy1)
        if f_area <= b_area * 1.15:
            continue
        ix1, iy1 = max(bx1, fx1), max(by1, fy1)
        ix2, iy2 = min(bx2, fx2), min(by2, fy2)
        if ix2 <= ix1 or iy2 <= iy1:
            continue
        inter = (ix2 - ix1) * (iy2 - iy1)
        if inter / b_area >= 0.6 and f_area < best_area:
            best_area = f_area
            best = (fx1, fy1, fx2, fy2)
    return best


def _resize_long_side(img: np.ndarray, max_side: int = 224) -> np.ndarray:
    h, w = img.shape[:2]
    long_side = max(h, w)
    if long_side <= 0:
        return img
    scale = max_side / float(long_side)
    new_w = max(int(round(w * scale)), 1)
    new_h = max(int(round(h * scale)), 1)
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    return cv2.resize(img, (new_w, new_h), interpolation=interp)


def _parse_yolo_names(dataset_dir: Path) -> dict[int, str]:
    """Parse class id -> name from YOLO data.yaml or classes.txt without requiring PyYAML."""
    yaml_path = dataset_dir / "data.yaml"
    if yaml_path.is_file():
        text = yaml_path.read_text(encoding="utf-8", errors="ignore")
        # Format 1: names: ['a', 'b'] or names: ["a", "b"]
        m = re.search(r"names\s*:\s*\[([^\]]+)\]", text)
        if m:
            raw_items = [s.strip().strip("'\"") for s in m.group(1).split(",") if s.strip()]
            return {i: name for i, name in enumerate(raw_items)}
        # Format 2: YAML block list or mapping under names:
        lines = text.splitlines()
        in_names = False
        names: dict[int, str] = {}
        seq_idx = 0
        for line in lines:
            stripped = line.strip()
            if not in_names:
                if re.match(r"^names\s*:\s*$", stripped):
                    in_names = True
                continue
            if not stripped or stripped.startswith("#"):
                continue
            if not line.startswith((" ", "\t")) and not stripped.startswith("-"):
                break
            m_map = re.match(r"^(\d+)\s*:\s*(.+)$", stripped)
            if m_map:
                names[int(m_map.group(1))] = m_map.group(2).strip().strip("'\"")
            elif stripped.startswith("-"):
                names[seq_idx] = stripped[1:].strip().strip("'\"")
                seq_idx += 1
        if names:
            return names

    for fname in ("classes.txt", "_classes.txt"):
        txt_path = dataset_dir / fname
        if txt_path.is_file():
            lines = [ln.strip() for ln in txt_path.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
            return {i: name for i, name in enumerate(lines)}
    return {}


def _is_yolo_dataset(dataset_dir: Path) -> bool:
    if (dataset_dir / "data.yaml").is_file() or (dataset_dir / "classes.txt").is_file():
        # Confirm at least one labels folder exists
        for p in dataset_dir.rglob("labels"):
            if p.is_dir():
                return True
    return False


def _iter_yolo_crops(
    dataset_dir: Path, source_id: str, min_px: int, stats: dict[str, int]
) -> Iterable[tuple[str, str, np.ndarray]]:
    names = _parse_yolo_names(dataset_dir)
    if not names:
        return

    for img_path in sorted(dataset_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
            continue
        # Locate corresponding label file (.../images/<name>.jpg -> .../labels/<name>.txt)
        parts = list(img_path.parts)
        lbl_path: Path | None = None
        for idx in range(len(parts) - 2, -1, -1):
            if parts[idx].lower() == "images":
                cand = Path(*parts[:idx], "labels", *parts[idx + 1 :]).with_suffix(".txt")
                if cand.is_file():
                    lbl_path = cand
                    break
        if lbl_path is None:
            cand = img_path.with_suffix(".txt")
            if cand.is_file():
                lbl_path = cand
        if lbl_path is None:
            continue

        img = cv2.imread(str(img_path))
        if img is None or img.size == 0:
            stats["unreadable"] += 1
            continue
        h, w = img.shape[:2]

        fish_boxes: list[tuple[float, float, float, float]] = []
        disease_annots: list[tuple[str, tuple[float, float, float, float]]] = []

        for line in lbl_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            toks = line.strip().split()
            parsed = _parse_yolo_box(toks)
            if parsed is None:
                continue
            cls_id, x1, y1, x2, y2 = parsed
            raw_name = names.get(cls_id)
            if raw_name is None:
                stats["unmapped"] += 1
                continue
            if normalize_name(raw_name) == "fish":
                fish_boxes.append((x1, y1, x2, y2))
                continue
            target = map_class_name(raw_name, source_id=source_id)
            if target is None:
                stats["unmapped"] += 1
                continue
            disease_annots.append((target, (x1, y1, x2, y2)))

        group_key = f"{source_id}:{_base_stem(img_path)}"
        used_pairs: set[tuple[str, tuple[int, int, int, int]]] = set()
        for target, box in disease_annots:
            enclosing = _enclosing_fish_box(box, fish_boxes) if fish_boxes else None
            use_box = enclosing if enclosing is not None else box
            x1, y1, x2, y2 = use_box
            bw, bh = x2 - x1, y2 - y1
            pad = 0.05
            px1 = max(0, int((x1 - bw * pad) * w))
            py1 = max(0, int((y1 - bh * pad) * h))
            px2 = min(w, int((x2 + bw * pad) * w))
            py2 = min(h, int((y2 + bh * pad) * h))

            pair_key = (target, (px1, py1, px2, py2))
            if pair_key in used_pairs:
                continue
            used_pairs.add(pair_key)

            crop = img[py1:py2, px1:px2]
            if crop.shape[0] < min_px or crop.shape[1] < min_px:
                stats["too_small"] += 1
                continue
            yield target, group_key, crop


def _iter_folder_images(
    dataset_dir: Path, source_id: str, min_px: int, stats: dict[str, int]
) -> Iterable[tuple[str, str, np.ndarray]]:
    for img_path in sorted(dataset_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
            continue
        parent_name = img_path.parent.name
        if parent_name.lower() in SPLIT_SUBDIRS or img_path.parent == dataset_dir:
            stats["unmapped"] += 1
            continue
        target = map_class_name(parent_name, source_id=source_id)
        if target is None:
            stats["unmapped"] += 1
            continue

        img = cv2.imread(str(img_path))
        if img is None or img.size == 0:
            stats["unreadable"] += 1
            continue
        if img.shape[0] < min_px or img.shape[1] < min_px:
            stats["too_small"] += 1
            continue
        group_key = f"{source_id}:{_base_stem(img_path)}"
        yield target, group_key, img


def prepare_dataset(
    src_root: Path | str = Path("resources/disease_images"),
    out_root: Path | str = Path("data/p4"),
    seed: int = 42,
    max_side: int = 224,
    min_px: int = 64,
) -> dict[str, dict[str, int]]:
    src = Path(src_root)
    out = Path(out_root)

    if not src.exists() or not any(src.iterdir()):
        print(
            f"[p4.data_prep] Source folder '{src}' is missing or empty.\n"
            "Download candidate fish disease datasets following resources/SOURCES.md sections B & C "
            "into resources/disease_images/<dataset_id>/ and re-run `python -m p4.data_prep`."
        )
        return {}

    stats = {"unreadable": 0, "too_small": 0, "unmapped": 0, "duplicates": 0}
    dup_index = _NearDupIndex(max_dist=3)
    by_class: dict[str, list[SampleRecord]] = {c: [] for c in TARGET_CLASSES}

    dataset_dirs = sorted([p for p in src.iterdir() if p.is_dir()])
    if not dataset_dirs:
        dataset_dirs = [src]

    for ds_dir in dataset_dirs:
        source_id = ds_dir.name
        if _is_yolo_dataset(ds_dir):
            gen = _iter_yolo_crops(ds_dir, source_id, min_px, stats)
        else:
            gen = _iter_folder_images(ds_dir, source_id, min_px, stats)

        for target, group_key, img in gen:
            h_orig = _compute_dhash_int(img)
            h_flip = _compute_dhash_int(cv2.flip(img, 1))
            if dup_index.seen_or_add((h_orig, h_flip)):
                stats["duplicates"] += 1
                continue
            dhash = f"{h_orig:016x}"
            resized = _resize_long_side(img, max_side=max_side)
            sha1 = hashlib.sha1(resized.tobytes()).hexdigest()[:12]
            by_class[target].append(
                SampleRecord(
                    source_id=source_id,
                    group_key=group_key,
                    target_class=target,
                    dhash=dhash,
                    sha1=sha1,
                    image=resized,
                )
            )

    total_kept = sum(len(v) for v in by_class.values())
    if total_kept == 0:
        print(
            f"[p4.data_prep] No usable images found under '{src}' "
            f"(skipped: unreadable={stats['unreadable']}, too_small={stats['too_small']}, "
            f"unmapped={stats['unmapped']}, duplicates={stats['duplicates']})."
        )
        return {}

    # Clear previous split directories cleanly so re-runs are identical and deterministic
    for split_name in ("train", "val", "test"):
        split_dir = out / split_name
        if split_dir.exists():
            shutil.rmtree(split_dir)
        for cls in TARGET_CLASSES:
            (split_dir / cls).mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    counts: dict[str, dict[str, int]] = {
        split: {c: 0 for c in TARGET_CLASSES} for split in ("train", "val", "test")
    }

    # Group by source photo base stem so Roboflow augmented variants never leak across splits.
    # For val/test keep at most 1 copy per group so evaluation counts unique fish honestly.
    for cls in TARGET_CLASSES:
        grouped: dict[str, list[SampleRecord]] = {}
        for rec in sorted(by_class[cls], key=lambda r: (r.group_key, r.dhash, r.sha1)):
            grouped.setdefault(rec.group_key, []).append(rec)

        group_keys = sorted(grouped.keys())
        rng.shuffle(group_keys)
        n_groups = len(group_keys)
        n_train = int(round(n_groups * 0.70))
        n_val = int(round(n_groups * 0.15))
        if n_groups >= 3:
            n_val = max(1, n_val)
            n_test = max(1, n_groups - n_train - n_val)
            n_train = n_groups - n_val - n_test
        else:
            n_test = n_groups - n_train - n_val

        split_groups = [
            ("train", group_keys[:n_train]),
            ("val", group_keys[n_train : n_train + n_val]),
            ("test", group_keys[n_train + n_val :]),
        ]
        for split_name, keys in split_groups:
            for gkey in keys:
                items = grouped[gkey] if split_name == "train" else grouped[gkey][:1]
                for rec in items:
                    fname = f"{rec.source_id}_{rec.dhash}_{rec.sha1}.jpg"
                    dst = out / split_name / cls / fname
                    cv2.imwrite(str(dst), rec.image, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                    counts[split_name][cls] += 1

    _print_summary(counts, stats, out)
    return counts


def _print_summary(counts: dict[str, dict[str, int]], stats: dict[str, int], out: Path) -> None:
    print(f"\n[p4.data_prep] Wrote prepared dataset to {out}")
    print(f"{'class':<15} {'train':>7} {'val':>7} {'test':>7} {'total':>7}")
    print("-" * 47)
    totals = {"train": 0, "val": 0, "test": 0}
    for cls in TARGET_CLASSES:
        tr = counts["train"][cls]
        va = counts["val"][cls]
        te = counts["test"][cls]
        totals["train"] += tr
        totals["val"] += va
        totals["test"] += te
        print(f"{cls:<15} {tr:>7} {va:>7} {te:>7} {tr + va + te:>7}")
    print("-" * 47)
    grand = sum(totals.values())
    print(f"{'TOTAL':<15} {totals['train']:>7} {totals['val']:>7} {totals['test']:>7} {grand:>7}")
    print(
        f"Skipped: unreadable={stats['unreadable']}, too_small={stats['too_small']}, "
        f"unmapped={stats['unmapped']}, duplicates={stats['duplicates']}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare P4 visual disease classification dataset.")
    parser.add_argument("--src", default="resources/disease_images", help="Raw images root directory")
    parser.add_argument("--out", default="data/p4", help="Output split root directory")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic split seed")
    parser.add_argument("--max-side", type=int, default=224, help="Resize long side to this many pixels")
    parser.add_argument("--min-px", type=int, default=64, help="Drop images/crops smaller than this")
    args = parser.parse_args(argv)
    prepare_dataset(
        src_root=Path(args.src),
        out_root=Path(args.out),
        seed=args.seed,
        max_side=args.max_side,
        min_px=args.min_px,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

