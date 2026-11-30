"""Unit tests for the P1 deliverables: renderer, CLI/runner, UI smoke test (all with mocks)."""
import json
import os

import cv2
import numpy as np
import pytest

from core import fixtures
from core.schemas import Alert, Box, FishTrack, Report, TrackSet
from p1 import cli, render, runner

ROOT = runner.ROOT


def _alert(sev, tids, t0=0.0, t1=5.0):
    return Alert(label="surface_gasping", severity=sev, confidence=0.9, t_start=t0, t_end=t1,
                 track_ids=tids, message="msg")


def _tracks():
    box = lambda t: Box(frame_idx=int(t * 5), t=t, x1=0.2, y1=0.2, x2=0.6, y2=0.6)
    return TrackSet(clip_id="c", tracks=[FishTrack(1, [box(0.0), box(1.0), box(2.0)]),
                                         FishTrack(2, [Box(0, 0.0, 0.7, 0.7, 0.9, 0.9)])])


def test_critical_track_box_is_reddish_and_others_green():
    alerts = [_alert("critical", [1])]
    frame = np.full((200, 300, 3), 128, np.uint8)
    img = render.draw_frame(frame, 1.0, render._TrackIndex(_tracks()), alerts, 5.0)
    b, g, r = (int(v) for v in img[60, 60])  # inside the left edge of track 1's box (x=0.2*300, y=0.3*200)
    assert r > 150 and g < 100 and b < 100, (b, g, r)
    b, g, r = (int(v) for v in img[140, 210])  # left edge of track 2's box
    assert g > r and g > b
    assert render.track_color(1, 9.0, alerts) == render.GREEN  # alert not active at t=9
    assert render.track_color(1, 1.0, [_alert("warning", [1])]) == render.ORANGE


def test_render_mixed_sick_fish_frame_count(tmp_path):
    clip = next(c for c in fixtures.seed_clips() if c.clip_id == "mixed_sick_fish")
    report, tracks = runner.analyze(clip, real=set())
    out = render.render_annotated(clip, tracks, report, str(tmp_path / "o.mp4"))
    assert out and os.path.isfile(out)
    cap = cv2.VideoCapture(out)
    n = 0
    while cap.read()[0]:
        n += 1
    assert n == clip.n_frames


def test_render_empty_clip_returns_empty_string(tmp_path):
    assert render.render_annotated(fixtures.empty_clip(), TrackSet("empty"), Report("empty"), str(tmp_path / "x.mp4")) == ""
    assert not (tmp_path / "x.mp4").exists()


def test_cli_analyze_seed_writes_outputs(tmp_path, capsys):
    out = tmp_path / "o"
    assert cli.main(["analyze", "seed:mixed_sick_fish", "--out", str(out), "--real", ""]) == 0
    assert (out / "annotated.mp4").is_file()
    rep = Report.from_dict(json.load(open(out / "report.json")))
    assert rep.clip_id == "mixed_sick_fish" and rep.alerts and rep.errors == []
    assert "lethargy" in capsys.readouterr().out


def test_cli_bad_inputs(capsys):
    assert cli.main(["analyze", "seed:nope"]) == 2
    assert cli.main(["analyze", "/no/such/file.mp4"]) == 2
    assert cli.main(["list"]) == 0 and "seed:normal_baseline" in capsys.readouterr().out


def test_real_available_reports_every_stage():
    assert set(runner.real_available()) == {"perception", "behavior", "disease", "fusion"}


def test_ui_smoke_with_mocks():
    at_mod = pytest.importorskip("streamlit.testing.v1")
    os.environ["AQUAWATCH_OFFLINE"] = "1"
    at = at_mod.AppTest.from_file(os.path.join(ROOT, "p1", "app.py"), default_timeout=60).run()
    assert not at.exception
    at.toggle(key="use_mock").set_value(True).run()
    at.selectbox(key="sample").set_value("seed: mixed_sick_fish").run()
    at.button(key="analyze_sample").click().run()
    assert not at.exception
    assert any("possible issue" in m.value for m in at.markdown)
    assert any("What you can do" in m.value for m in at.markdown)


def test_ui_helpers_plain_language():
    from p1 import ui_text
    assert ui_text.pretty("surface_gasping") == "Surface gasping" and ui_text.clock(75) == "1:15"
    assert ui_text.verdict(Report("c"))[0] == "success"
    rep = Report("c", alerts=[_alert("critical", [2]), _alert("info", [])])
    assert ui_text.verdict(rep) == ("error", "2 possible issues found")
    cards = ui_text.alert_cards(rep)
    assert cards[0]["title"] == "Surface gasping (fish 2)" and cards[0]["tag"] == "Needs attention soon"


def test_cli_writes_recommendations(tmp_path, capsys):
    out = tmp_path / "o"
    assert cli.main(["analyze", "seed:ich_white_spots", "--out", str(out), "--real", ""]) == 0
    rec = json.load(open(out / "recommendations.json"))
    assert rec["issues"] == ["white_spots"] and rec["products"][0]["links"]["Search Amazon"].startswith("https://")
    assert "Suggested products" in capsys.readouterr().out
