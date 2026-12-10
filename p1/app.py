"""AquaWatch UI (owner: P1, task P1-06). Run: streamlit run p1/app.py
Customer-facing page: upload a video, get a plain verdict, the annotated video, what to do, and products that help.
Everything technical (stages, raw findings, timings) is under "Settings" and "Technical details".
All logic lives in p1.runner / p1.ui_text / recommender (testable); this file only lays out the page."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # so `core`/`p1` import under streamlit

import streamlit as st  # noqa: E402

from core.registry import STAGES  # noqa: E402
from p1 import feedback, runner  # noqa: E402
from p1 import model_info
from p1.ui_text import alert_cards, alert_rows, clock, pretty, verdict  # noqa: E402
from recommender import recommend  # noqa: E402
from recommender.images import get_image  # noqa: E402

STAGE_HELP = {"perception": "Finds and follows each fish", "behavior": "Checks how fish move",
              "disease": "Looks for visible signs of illness", "fusion": "Combines evidence into alerts"}
CAT_ICON = {"medication": "💊", "test_kit": "🧪", "water_care": "💧", "equipment": "🔧", "supplement": "🧂"}
CAT_NAME = {"medication": "Medication", "test_kit": "Test kit", "water_care": "Water care",
            "equipment": "Equipment", "supplement": "Supplement"}
MAX_CARDS = 4
LEVEL_COLOR = {"success": "#2e9e6b", "warning": "#e8912d", "error": "#d64545"}

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1180px;}
.hero {padding: 1.6rem 1.8rem; border-radius: 18px; margin-bottom: 1.2rem;
  background: linear-gradient(120deg, #0f4c75 0%, #1b7aa8 55%, #3bb4c1 100%); color: #fff;}
.hero h1 {margin: 0; font-size: 2.1rem; letter-spacing: -0.5px; color: #fff;}
.hero p {margin: .35rem 0 0; font-size: 1.05rem; opacity: .92;}
.verdict {border-radius: 16px; padding: 1.1rem 1.4rem; margin: .4rem 0 1rem; color: #fff;
  display: flex; align-items: center; gap: .9rem; font-size: 1.25rem; font-weight: 600;}
.verdict .sub {font-size: .95rem; font-weight: 400; opacity: .92;}
.pill {display: inline-block; padding: .12rem .6rem; border-radius: 999px; font-size: .78rem; font-weight: 600;
  background: rgba(127,127,127,.18); margin: 0 .3rem .3rem 0;}
.pill.cat {background: rgba(27,122,168,.18); color: #1b7aa8;}
.sev {display: inline-block; padding: .1rem .55rem; border-radius: 999px; font-size: .75rem; font-weight: 700; color: #fff;}
.sev.critical {background: #d64545;} .sev.warning {background: #e8912d;} .sev.info {background: #3b82c4;}
.finding-title {font-size: 1.05rem; font-weight: 650; margin: .1rem 0 .15rem;}
.muted {opacity: .72; font-size: .88rem;}
.ph {height: 150px; display: flex; align-items: center; justify-content: center; font-size: 3rem;
  border-radius: 12px; background: rgba(127,127,127,.12);}
.pname {font-weight: 650; font-size: 1rem; margin: .5rem 0 .1rem; line-height: 1.25;}
.step {display:flex; gap:.7rem; margin:.45rem 0;} .step b {min-width: 1.6rem; height:1.6rem; border-radius:50%;
  background:#1b7aa8; color:#fff; display:flex; align-items:center; justify-content:center; font-size:.85rem;}
</style>
"""


def run_analysis(spec: str, real: set):
    clip = runner.resolve_clip(spec)
    report, tracks = runner.analyze(clip, real)
    out = os.path.join(tempfile.mkdtemp(prefix="aquawatch_out_"), clip.clip_id)
    paths = runner.write_outputs(clip, tracks, report, out)
    return {"clip": clip, "report": report, "paths": paths, "out": out}


@st.cache_data(show_spinner=False)
def _image(product_id: str, image_url: str):
    from recommender.engine import Product
    return get_image(Product(id=product_id, name="", brand="", category="", description="", treats={}, image_url=image_url))


def show_verdict(report, clip):
    level, headline = verdict(report)
    icon = {"success": "✅", "warning": "⚠️", "error": "🚨"}[level]
    sub = (f"{report.n_tracks} fish tracked · {clip.duration:.0f} s of video"
           if report.n_tracks else f"{clip.duration:.0f} s of video analysed")
    st.markdown(f'<div class="verdict" style="background:{LEVEL_COLOR[level]}"><span style="font-size:1.8rem">{icon}</span>'
                f'<div>{headline}<div class="sub">{sub}</div></div></div>', unsafe_allow_html=True)
    if report.errors:
        st.warning("Part of the analysis could not run, so this result may be incomplete.")


def feedback_buttons(report, i):
    """Active-learning loop: ask the user whether this alert is right; answers feed p3.feedback re-tuning."""
    key = f"fb_{report.clip_id}_{i}"
    done = st.session_state.setdefault("feedback_done", {})
    if key in done:
        st.caption(f"Thanks, you marked this as {'right' if done[key] else 'wrong'}.")
        return
    st.caption("Is this right?")
    b1, b2, _ = st.columns([1, 1, 2])
    for col, correct, text in ((b1, True, "👍 Yes"), (b2, False, "👎 No")):
        if col.button(text, key=f"{key}_{correct}"):
            try:
                feedback.record(report, i, correct, source="ui")
                done[key] = correct
            except OSError as e:
                st.warning(f"Could not save feedback: {e}")
            st.rerun()


def show_findings(report):
    cards = alert_cards(report)
    if not cards:
        st.markdown("#### Findings")
        st.success("Nothing abnormal was detected.")
        return
    st.markdown("#### Findings")
    for i, c in enumerate(cards[:MAX_CARDS]):
        with st.container(border=True):
            st.markdown(f'<span class="sev {c["severity"]}">{c["tag"]}</span>'
                        f'<div class="finding-title">{c["icon"]} {c["title"]}</div>'
                        f'<div class="muted">{c["when"]}</div>', unsafe_allow_html=True)
            if c["message"]:
                st.caption(c["message"])
            feedback_buttons(report, i)
    if len(cards) > MAX_CARDS:
        with st.expander(f"Show {len(cards) - MAX_CARDS} more"):
            for c in cards[MAX_CARDS:]:
                st.markdown(f"{c['icon']} **{c['title']}** · {c['when']}")


def show_advice(report, plan):
    st.markdown("## What you can do")
    first = plan.issues[0]
    for label in plan.issues:
        steps = plan.first_steps.get(label, [])
        if not steps:
            continue
        with st.expander(f"First steps for {pretty(label).lower()}", expanded=label == first):
            st.markdown("".join(f'<div class="step"><b>{i}</b><div>{s}</div></div>' for i, s in enumerate(steps, 1)),
                        unsafe_allow_html=True)
    st.markdown("### Products that can help")
    st.caption("Ranked by how well they match what AquaWatch found, most relevant first.")
    cols = st.columns(3, gap="medium")
    for i, r in enumerate(plan.products):
        p = r.product
        with cols[i % 3].container(border=True):
            img = _image(p.id, p.image_url) if p.image_url else None
            if img:
                st.image(img, width="stretch")
            else:
                st.markdown(f'<div class="ph">{CAT_ICON.get(p.category, "🐟")}</div>', unsafe_allow_html=True)
            chips = "".join(f'<span class="pill">{pretty(h)}</span>' for h in r.helps_with)
            st.markdown(f'<div class="pname">{p.name}</div><span class="pill cat">{CAT_NAME.get(p.category, p.category)}</span>'
                        f'<span class="muted">{p.brand}</span><div style="margin-top:.4rem">{chips}</div>', unsafe_allow_html=True)
            st.caption(p.description)
            if p.how_to or p.caution:
                with st.expander("How to use and cautions"):
                    if p.how_to:
                        st.markdown(f"**How to use:** {p.how_to}")
                    if p.caution:
                        st.markdown(f"⚠️ {p.caution}")
            links = list(r.links.items())
            primary, rest = links[0], links[1:]
            st.link_button(primary[0] if primary[0] == "View product" else primary[0], primary[1],
                           type="primary" if primary[0] == "View product" else "secondary", width="stretch")
            if primary[0] == "View product" and rest:
                st.markdown(" · ".join(f"[{k}]({v})" for k, v in rest), help=None)
            elif rest:
                for k, v in rest:
                    st.link_button(k, v, width="stretch")
    st.caption(plan.disclaimer)


def show_result(res):
    report, paths, out, clip = res["report"], res["paths"], res["out"], res["clip"]
    show_verdict(report, clip)
    left, right = st.columns([3, 2], gap="large")
    with left:
        if paths.get("video"):
            st.video(paths["video"])
            st.caption("Green boxes are normal, orange is worth a look, red needs attention. "
                       "The bar at the bottom marks when alerts happen.")
        else:
            st.warning("No frames could be read from this video.")
    with right:
        show_findings(report)
    plan = recommend(report)
    if plan.issues:
        st.divider()
        show_advice(report, plan)
    snaps = [f for f in report.findings if f.snapshot_path and os.path.isfile(os.path.join(out, f.snapshot_path))]
    if snaps:
        with st.expander("Close-ups of what was flagged"):
            cols = st.columns(min(4, len(snaps)))
            for i, f in enumerate(snaps[:8]):
                cols[i % len(cols)].image(os.path.join(out, f.snapshot_path), caption=pretty(f.label))
    with st.expander("Technical details"):
        st.write(f"Video length {clip.duration:.1f}s, {report.n_tracks} fish tracks, modes: {report.meta.get('modes')}")
        st.caption("Alerts")
        st.dataframe(alert_rows(report), hide_index=True, width="stretch")
        st.caption("Stage timings (seconds)")
        st.json(report.meta.get("timings_s") or {})
        st.caption("Raw findings")
        st.json([f.to_dict() for f in report.findings])
        if report.errors:
            st.error("; ".join(report.errors))


def show_model_info():
    """Technical tab: inputs/outputs, metrics, why each parameter was chosen, and the experiment figures."""
    st.markdown("#### How the model works and how well it does")
    st.caption("For graders and engineers. The owner-facing results are on the other tabs.")
    sub_io, sub_why, sub_res = st.tabs(["Inputs, outputs, metrics", "Why these parameters", "Results and experiments"])
    with sub_io:
        st.markdown("**Inputs and outputs**")
        st.table({"": [a for a, _ in model_info.IO_ROWS], "What": [b for _, b in model_info.IO_ROWS]})
        st.markdown("**Key metrics and what they mean**")
        st.table({"Metric": [a for a, _ in model_info.METRIC_ROWS], "Meaning": [b for _, b in model_info.METRIC_ROWS]})
    with sub_why:
        st.markdown("**Loss, activation, normalization, augmentation and the other choices**")
        st.table({"Choice": [r[0] for r in model_info.PARAM_ROWS], "What we use": [r[1] for r in model_info.PARAM_ROWS],
                  "Why": [r[2] for r in model_info.PARAM_ROWS]})
    with sub_res:
        st.info(model_info.RECORDED)
        idx = model_info.figure_index()
        for name in model_info.CLASSIFIER_FIGURES:
            path = model_info.figure_path(name)
            if path:
                st.image(path, caption=idx.get(name, {}).get("caption", name), width="stretch")
        st.markdown("**Experiments run in this repository** (`python scripts/run_ablations.py`)")
        for title, what, name in model_info.EXPERIMENT_ROWS:
            path = model_info.figure_path(name)
            if path:
                st.markdown(f"*{title}:* {what}")
                st.image(path, caption=idx.get(name, {}).get("caption", name), width="stretch")
        if not any(model_info.figure_path(n) for n in model_info.CLASSIFIER_FIGURES):
            st.warning("No figures found. Run `make metrics` to draw them.")


def main():
    st.set_page_config(page_title="AquaWatch", page_icon="🐟", layout="wide", initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="hero"><h1>🐟 AquaWatch</h1><p>Upload a video of your aquarium. We check your fish for '
                'common signs of trouble and tell you what to do next.</p></div>', unsafe_allow_html=True)

    avail = runner.real_available()
    with st.sidebar:
        st.header("⚙️ Settings")
        use_mock = st.toggle("Use the simulated demo analysis instead of the real models", value=False, key="use_mock")
        st.caption("Analysis stages")
        picked = set()
        for stage in STAGES:
            ok = avail[stage] is None
            if st.checkbox(f"{stage}: {STAGE_HELP[stage]}", value=ok, disabled=use_mock or not ok, key=f"stage_{stage}"):
                picked.add(stage)
            if not ok:
                st.caption(f"{stage} is not available yet: {avail[stage]}")
    real = set() if use_mock else picked

    spec = None
    tab_up, tab_sample, tab_model = st.tabs(["📤 Upload a video", "🎬 Try a sample", "📊 Model & metrics"])
    with tab_up:
        up = st.file_uploader("Choose a video of your tank", type=["mp4", "mov", "avi", "mkv"], key="upload",
                              label_visibility="collapsed")
        if up is not None:
            tmp = os.path.join(tempfile.mkdtemp(prefix="aquawatch_"), up.name)
            with open(tmp, "wb") as fh:
                fh.write(up.getbuffer())
            if st.button("Analyze my video", type="primary", key="analyze_upload"):
                spec = tmp
        else:
            st.caption("MP4, MOV, AVI or MKV. A 10 to 60 second clip with a steady camera works best.")
    with tab_sample:
        clips = runner.available_clips()
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        choice = c1.selectbox("Sample video", list(clips), key="sample")
        st.caption("Sample credits: top-down carp clips from FHA-MTT (Wang Bo, 2025, CC BY 4.0, zenodo.org/records/17518455); "
                   "side-view tank clips from Mixkit (Mixkit License). The seed samples are synthetic.")
        if c2.button("Analyze sample", type="primary", key="analyze_sample", width="stretch"):
            spec = clips[choice]
    with tab_model:
        show_model_info()

    if spec:
        try:
            with st.spinner("Watching your fish... this takes a few seconds."):
                st.session_state["result"] = run_analysis(spec, real)
        except ValueError as e:
            st.session_state.pop("result", None)
            st.error(str(e))
    if "result" in st.session_state:
        st.divider()
        show_result(st.session_state["result"])


main()
