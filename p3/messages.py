"""Rule-based, non-diagnostic alert messages owned by P3."""
from __future__ import annotations

from typing import Final


DISCLAIMER: Final = "This is a screening alert, not a diagnosis."

_TEMPLATES = {
    "surface_gasping": ("possible surface gasping", "Check oxygenation and aeration promptly"),
    "bottom_sitting": ("possible bottom sitting", "Check water parameters and observe the fish closely"),
    "lethargy": ("possible lethargy or unusually slow movement", "Check water parameters and feeding conditions"),
    "erratic_swimming": ("possible erratic swimming", "Check water parameters and remove likely sources of stress"),
    "isolation": ("possible isolation from the group", "Check for bullying, stressors, and changes in the tank"),
    "white_spots": ("possible white spots on the fish", "Consider quarantine and ask a veterinarian or aquarium shop for advice"),
    "fin_damage": ("possible fin damage", "Check water quality and consider quarantine while seeking aquarium advice"),
    "fungus_patch": ("possible fungus-like patch", "Check water quality, consider quarantine, and ask an aquarium shop for advice"),
}


def _timestamp(seconds: float) -> str:
    total = max(0, int(round(float(seconds))))
    return f"{total // 60:02d}:{total % 60:02d}"


def _subjects(track_ids: list[int]) -> str:
    if not track_ids:
        return "the fish group"
    if len(track_ids) == 1:
        return f"fish {track_ids[0]}"
    return "fish " + ", ".join(str(track_id) for track_id in track_ids[:-1]) + f" and {track_ids[-1]}"


def message_for(label: str, severity: str, track_ids: list[int], t_start: float, t_end: float, combined: bool = False) -> str:
    """Build a short, practical message without claiming a diagnosis."""
    del severity
    description, suggestion = _TEMPLATES.get(
        label,
        (f"possible {label.replace('_', ' ')}", "Check water parameters and observe the tank"),
    )
    time_range = f"{_timestamp(t_start)}-{_timestamp(t_end)}"
    message = f"There is {description} for {_subjects(track_ids)} during {time_range}. {suggestion}."
    if combined:
        message += " Possible behavior and visual signs overlap on the same fish; inspect both the fish and tank conditions."
    return message


def has_template(label: str) -> bool:
    """Return whether a label has an explicit P3 message template."""
    return label in _TEMPLATES
