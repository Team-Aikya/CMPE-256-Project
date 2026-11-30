"""Plain-language text helpers for the UI (owner: P1). No streamlit import, so they are unit-testable."""

SEV_TEXT = {"critical": ("🔴", "Needs attention soon"), "warning": ("🟠", "Worth a closer look"),
            "info": ("🔵", "For your information")}


def pretty(label: str) -> str:
    return label.replace("_", " ").capitalize()


def clock(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def verdict(report):
    """(level, headline) where level is 'error' | 'warning' | 'success'."""
    if not report.alerts:
        return "success", "No problems detected. Your fish look fine in this video."
    n = len(report.alerts)
    worst = max(report.alerts, key=lambda a: ("info", "warning", "critical").index(a.severity)).severity
    word = f"{n} possible issue{'s' if n != 1 else ''} found"
    return ("error" if worst == "critical" else "warning"), word


def alert_cards(report):
    """Plain-language rows for the alert list, most severe first (report.alerts is already ranked)."""
    rows = []
    for a in report.alerts:
        icon, tag = SEV_TEXT.get(a.severity, ("", a.severity))
        fish = f" (fish {', '.join(map(str, a.track_ids))})" if a.track_ids else ""
        rows.append({"severity": a.severity, "icon": icon, "title": pretty(a.label) + fish, "tag": tag,
                     "when": f"{clock(a.t_start)} to {clock(a.t_end)}", "message": a.message,
                     "confidence": round(a.confidence, 2)})
    return rows


def alert_rows(report):  # technical table
    return [{"severity": a.severity, "label": a.label, "start_s": round(a.t_start, 1), "end_s": round(a.t_end, 1),
             "confidence": round(a.confidence, 2), "fish": ", ".join(map(str, a.track_ids)), "message": a.message}
            for a in report.alerts]
