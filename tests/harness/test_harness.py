"""`make test-harness`: self-test of schemas, fixtures, synth, mocks, registry, pipeline, mailbox and docs."""
import json
import os
import re
import subprocess
import sys

import pytest

from core import fixtures, labels, synth
from core import schemas as S
from core.orchestrator import Pipeline
from core.registry import MEMBER_STAGES, OWNER, REAL_PATHS, STAGES, Registry, RegistryMissing, load_class, parse_real
from tests.contract_checks import check_stage

ROOT = fixtures.ROOT


# ---- schemas
def test_roundtrip_and_additive_unknown_keys():
    f = S.Finding(kind="behavior", label="lethargy", confidence=0.5, t_start=0, t_end=1, track_id=3)
    d = f.to_dict()
    d["some_future_field"] = 1  # older code must ignore additive fields
    assert S.Finding.from_dict(d) == f
    r = S.Report(clip_id="c", alerts=[S.Alert("lethargy", "warning", 0.5, 0, 1, [3])], findings=[f], n_tracks=1)
    assert S.Report.from_dict(json.loads(json.dumps(r.to_dict()))) == r
    ts = synth.make_tracks(fixtures.load_seed()[0]["spec"])
    assert S.TrackSet.from_dict(json.loads(json.dumps(ts.to_dict()))) == ts


def test_validators_catch_bad_data():
    bad = S.TrackSet("c", [S.FishTrack(1, [S.Box(0, 0, 0.5, 0.5, 0.4, 0.6)])])  # inverted box
    assert S.validate_trackset(bad)
    assert S.validate_findings([S.Finding("visual", "lethargy", 0.5, 0, 1)])  # label/kind mismatch
    assert S.validate_findings([S.Finding("behavior", "lethargy", 1.5, 0, 1)])  # confidence
    out_of_order = S.Report("c", alerts=[S.Alert("lethargy", "info", 0.9, 0, 1), S.Alert("lethargy", "critical", 0.1, 0, 1)])
    assert S.validate_report(out_of_order)


def test_labels_consistent():
    assert set(labels.DEFAULT_SEVERITY) == set(labels.DESCRIPTIONS) == set(labels.ALL_LABELS)
    assert not set(labels.BEHAVIOR_LABELS) & set(labels.VISUAL_LABELS)


# ---- fixtures + synth
def test_seed_fixtures():
    seeds = fixtures.load_seed()
    assert len(seeds) >= 10
    ids = [c["spec"]["clip_id"] for c in seeds]
    assert len(set(ids)) == len(ids)
    assert any(c["expected"]["normal"] for c in seeds)
    for c in seeds:
        assert c["expected"] == synth.expected_from_spec(c["spec"]), "seed_clips.json is stale: run `make fixtures`"
    covered = {l for c in seeds for l in c["expected"]["alert_labels"]}
    assert covered == set(labels.ALL_LABELS), "every label needs at least one seed clip"


def test_synth_is_deterministic_and_valid():
    for clip in fixtures.seed_clips():
        a, b = synth.make_tracks(clip.meta["spec"]), synth.make_tracks(clip.meta["spec"])
        assert a == b
        assert not S.validate_trackset(a, clip)
        assert len(a.tracks) == len(clip.meta["spec"]["fish"])


def test_render_frames_shape_and_count():
    clip = fixtures.seed_clips()[0]
    frames = list(clip.iter_frames(stride=10))
    assert len(frames) == 6
    idx, t, img = frames[0]
    assert img.shape == (clip.height, clip.width, 3) and idx == 0 and t == 0.0


def test_degenerate_clips_yield_no_frames():
    assert list(fixtures.empty_clip().iter_frames()) == []
    assert list(fixtures.missing_file_clip().iter_frames()) == []


# ---- mocks, registry, pipeline
@pytest.mark.parametrize("stage", STAGES)
def test_mocks_satisfy_contract(stage):
    check_stage(stage, Registry(real=set()).get(stage))


def test_registry_modes_and_parse():
    assert Registry(real=set()).modes() == {s: "mock" for s in STAGES}
    assert parse_real("p3") == {"behavior", "fusion"}
    assert parse_real("all") == set(STAGES)
    with pytest.raises(ValueError):
        parse_real("nonsense")
    assert set(OWNER) == set(STAGES) == set(REAL_PATHS)
    assert sorted(s for v in MEMBER_STAGES.values() for s in v) == sorted(STAGES), "every stage has exactly one member"


def test_registry_reports_missing_real_class():
    with pytest.raises(RegistryMissing):
        load_class("p9_does_not_exist.mod:Cls", "perception", real=True)


def test_all_mock_pipeline_reproduces_expected_alerts():
    p = Pipeline(Registry(real=set()))
    for clip in fixtures.seed_clips():
        r = p.analyze(clip)
        assert r.errors == []
        assert sorted({a.label for a in r.alerts}) == clip.meta["expected"]["alert_labels"]
        assert not S.validate_report(r, clip)


def test_pipeline_survives_a_crashing_stage():
    class Boom:
        def run(self, *a):
            raise RuntimeError("boom")
    reg = Registry(real=set())
    reg._inst["behavior"] = Boom()
    r = Pipeline(reg).analyze(fixtures.seed_clips()[1])
    assert any("behavior" in e for e in r.errors)
    assert not S.validate_report(r)


# ---- questions mailbox
def test_questions_script_lists_open_questions(tmp_path):
    inbox = tmp_path / "questions" / "to-p2"
    inbox.mkdir(parents=True)
    (tmp_path / "questions" / "to-all").mkdir()
    (inbox / "20260101-0000-p1-to-p2-x.md").write_text(
        "---\nid: x\nfrom: p1\nto: p2\ntype: question\nstatus: open\n---\n# Title X\n")
    (inbox / "20260101-0001-p1-to-p2-y.md").write_text(
        "---\nid: y\nfrom: p1\nto: p2\ntype: question\nstatus: answered\n---\n# Title Y\n")
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "questions.py"), "p2", "--root", str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 0 and "Title X" in out.stdout and "Title Y" not in out.stdout


# ---- docs guard
@pytest.mark.parametrize("member", ["p1", "p2", "p3", "p4"])
def test_member_docs_exist_and_follow_format(member):
    for name in ("AGENTS.md", "TODO.md", "requirements.txt"):
        assert os.path.isfile(os.path.join(ROOT, member, name)), f"{member}/{name} missing"
    todo = open(os.path.join(ROOT, member, "TODO.md"), encoding="utf-8").read()
    for heading in ("## Role", "## Inputs", "## Outputs", "## Tasks", "## DO NOT build", "## Handoff checklist",
                    "## Cross-references"):
        assert heading in todo, f"{member}/TODO.md missing section {heading!r}"
    n = member[1]
    assert re.search(rf"- \[[ x]\] \*\*P{n}-01\*\*", todo), f"{member}/TODO.md has no P{n}-01 checkbox task"


def test_root_entry_files_exist():
    for p in ("COMMON.md", "AGENTS.md", "CLAUDE.md", ".cursor/rules/common.mdc", "questions/README.md",
              "Makefile", ".gitignore", "resources/README.md"):
        assert os.path.exists(os.path.join(ROOT, p)), p
    for d in ("to-p1", "to-p2", "to-p3", "to-p4", "to-all"):
        assert os.path.isdir(os.path.join(ROOT, "questions", d))
