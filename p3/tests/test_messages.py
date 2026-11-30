from core import labels as L
from p3.messages import DISCLAIMER, has_template, message_for


def test_every_shared_label_has_a_message_template() -> None:
    for label in L.ALL_LABELS:
        message = message_for(label, "warning", [3], 1.0, 65.0)
        assert has_template(label)
        assert message
        assert "00:01-01:05" in message
        assert "possible" in message.lower()


def test_message_has_disclaimer_constant_and_group_subject() -> None:
    message = message_for("isolation", "info", [], 0.0, 2.0)

    assert DISCLAIMER == "This is a screening alert, not a diagnosis."
    assert "fish group" in message
    assert message.count(".") >= 2


def test_combined_message_adds_behavior_visual_note() -> None:
    message = message_for("white_spots", "critical", [4], 0.0, 2.0, combined=True)

    assert "behavior and visual" in message
