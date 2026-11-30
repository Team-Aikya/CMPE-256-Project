"""P3-owned severity policy for user-facing alerts."""
from __future__ import annotations

from core import labels as L


SEVERITY_BY_LABEL = {
    "surface_gasping": "critical",
    "bottom_sitting": "warning",
    "lethargy": "warning",
    "erratic_swimming": "warning",
    "isolation": "info",
    "white_spots": "warning",
    "fin_damage": "warning",
    "fungus_patch": "warning",
}


def severity_for(label: str) -> str:
    """Return the P3 severity for a known label, with a safe warning fallback."""
    return SEVERITY_BY_LABEL.get(label, "warning" if label in L.ALL_LABELS else "info")
