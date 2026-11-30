"""Class name mapping from raw disease datasets to AquaWatch P4 classes (P4-02).

Target classes for training/eval under data/p4/{train,val,test}/<class>/:
    healthy, white_spots, fin_damage, fungus_patch

Map any source class to None to drop it (e.g., bacterial/viral aquaculture diseases
that are outside AquaWatch's visual vocabulary).
"""
from __future__ import annotations

import re

TARGET_CLASSES: tuple[str, ...] = ("healthy", "white_spots", "fin_damage", "fungus_patch")

# Default normalized-name -> target class mapping (None = explicitly drop).
CLASS_MAP: dict[str, str | None] = {
    # healthy
    "healthy": "healthy",
    "healthy fish": "healthy",
    "normal": "healthy",
    "normal fish": "healthy",
    "fresh fish": "healthy",
    # white_spots (ich)
    "white_spots": "white_spots",
    "white spots": "white_spots",
    "white_spot": "white_spots",
    "white spot": "white_spots",
    "whitespot": "white_spots",
    "white_dot": "white_spots",
    "white dot": "white_spots",
    "ich": "white_spots",
    "ick": "white_spots",
    "ichthyophthirius": "white_spots",
    # fin_damage (fin rot / tail rot / fin lesions)
    "fin_damage": "fin_damage",
    "fin damage": "fin_damage",
    "fin_rot": "fin_damage",
    "fin rot": "fin_damage",
    "finrot": "fin_damage",
    "fin lesions": "fin_damage",
    "fin_lesions": "fin_damage",
    "tail_rot": "fin_damage",
    "tail rot": "fin_damage",
    "fin and tail rot": "fin_damage",
    "bacterial fin rot": "fin_damage",
    # fungus_patch (saprolegnia / cottony fungal patch)
    "fungus_patch": "fungus_patch",
    "fungus patch": "fungus_patch",
    "fungus": "fungus_patch",
    "fungal": "fungus_patch",
    "fungal disease": "fungus_patch",
    "fungal diseases": "fungus_patch",
    "fungal diseases -saprolegniasis": "fungus_patch",
    "fungal diseases saprolegniasis": "fungus_patch",
    "saprolegnia": "fungus_patch",
    "saprolegniasis": "fungus_patch",
    "cotton": "fungus_patch",
    "cotton wool": "fungus_patch",
    # Explicitly dropped out-of-scope / generic classes (from resources/SOURCES.md)
    "fish": None,
    "aeromonas": None,
    "aeromoniasis": None,
    "tilv": None,
    "bacterial": None,
    "bacterial diseases": None,
    "bacterial gill disease": None,
    "bacterial red disease": None,
    "bacterial diseases - aeromoniasis": None,
    "gill disease": None,
    "rotten gills": None,
    "eus": None,
    "epizootic ulcerative syndrome": None,
    "parasitic": None,
    "parasitic diseases": None,
    "viral": None,
    "viral diseases white tail disease": None,
    "white tail disease": None,
    "white tail diseases": None,
    "ulcer": None,
    "dropsy": None,
    "popeye": None,
    "velvet": None,
}

# Per-dataset overrides: {source_folder_name: {normalized_raw_class: target_or_None}}.
# Visual inspection of ~20 samples per class showed that 'Fungal Diseases' boxes in
# rf_ornamental_fish_diseases are mostly zoomed macro patches or anchor worms (Lernaea),
# not whole-fish cottony fungus patches; drop them and use kaggle_south_asia + rf_fin_rot.
SOURCE_CLASS_OVERRIDES: dict[str, dict[str, str | None]] = {
    "rf_ornamental_fish_diseases": {
        "fungal diseases": None,
    },
}


def normalize_name(name: str) -> str:
    cleaned = re.sub(r"[_\-/]+", " ", name.strip().lower())
    return re.sub(r"\s+", " ", cleaned)


def map_class_name(raw_name: str, source_id: str | None = None) -> str | None:
    """Map a raw dataset class label to one of TARGET_CLASSES, or None to drop."""
    raw_low = raw_name.strip().lower()
    norm = normalize_name(raw_name)

    if source_id and source_id in SOURCE_CLASS_OVERRIDES:
        overrides = SOURCE_CLASS_OVERRIDES[source_id]
        if raw_low in overrides:
            return overrides[raw_low]
        if norm in overrides:
            return overrides[norm]

    if raw_low in CLASS_MAP:
        return CLASS_MAP[raw_low]
    if norm in CLASS_MAP:
        return CLASS_MAP[norm]

    # Conservative substring fallback for verbose Kaggle/Roboflow folder names
    if "saprolegnia" in norm or "fungal" in norm or "fungus" in norm:
        return "fungus_patch"
    if "fin rot" in norm or "tail rot" in norm or "fin damage" in norm:
        return "fin_damage"
    if "healthy" in norm:
        return "healthy"
    if norm == "ich" or "white spot" in norm or "white dot" in norm:
        return "white_spots"
    return None

