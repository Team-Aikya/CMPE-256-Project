"""LOCKED (owner: P1). Label vocabulary shared by every member.

Only ADDITIVE changes are allowed, and only via a SCHEMA-CHANGE question to P1.
"""

KINDS = ("behavior", "visual")

BEHAVIOR_LABELS = (
    "surface_gasping",   # fish hangs at the water surface (low oxygen / gill problems)
    "bottom_sitting",    # fish rests motionless on the bottom (stress / illness)
    "lethargy",          # abnormally slow movement in mid-water
    "erratic_swimming",  # darting / flashing / spinning (parasites, toxins)
    "isolation",         # one fish stays far from the group
)

VISUAL_LABELS = (
    "white_spots",   # ich: small white dots on body/fins
    "fin_damage",    # fin rot / torn or clamped fins
    "fungus_patch",  # cotton-like white/grey patch
)

ALL_LABELS = BEHAVIOR_LABELS + VISUAL_LABELS

SEVERITIES = ("info", "warning", "critical")  # ascending
SEVERITY_RANK = {s: i for i, s in enumerate(SEVERITIES)}

# Used ONLY by core mocks and as a documented default. The real policy is owned by P3 (AlertFusion).
DEFAULT_SEVERITY = {
    "surface_gasping": "critical",
    "bottom_sitting": "warning",
    "lethargy": "warning",
    "erratic_swimming": "warning",
    "isolation": "info",
    "white_spots": "warning",
    "fin_damage": "warning",
    "fungus_patch": "warning",
}

DESCRIPTIONS = {
    "surface_gasping": "Fish is staying at the water surface (possible low oxygen).",
    "bottom_sitting": "Fish is resting motionless on the bottom (possible stress or illness).",
    "lethargy": "Fish is moving much less than normal.",
    "erratic_swimming": "Fish is darting or swimming erratically.",
    "isolation": "Fish is staying away from the rest of the group.",
    "white_spots": "White spots on the body (possible ich).",
    "fin_damage": "Fins look torn or damaged (possible fin rot).",
    "fungus_patch": "Cotton-like patch on the body (possible fungus).",
}


def kind_of(label: str) -> str:
    if label in BEHAVIOR_LABELS:
        return "behavior"
    if label in VISUAL_LABELS:
        return "visual"
    raise KeyError(f"unknown label: {label}")
