"""AquaWatch UI (owner: P1, task P1-06). Run: streamlit run p1/app.py
Customer-facing page: upload a video, get a plain verdict, the annotated video and a few alert cards.
Everything technical (stages, raw findings, timings) is under "Advanced" and "Technical details".
All logic lives in p1.runner (testable); this file only lays out the page."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # so `core`/`p1` import under streamlit

import streamlit as st  # noqa: E402

from core.registry import STAGES  # noqa: E402
from p1 import runner  # noqa: E402
from recommender import recommend  # noqa: E402
from p1.ui_text import alert_cards, alert_rows, clock, pretty, verdict  # noqa: E402

STAGE_HELP = {"perception": "Finds and follows each fish", "behavior": "Checks how fish move",
              "disease": "Looks for visible signs of illness", "fusion": "Combines evidence into alerts"}
MAX_CARDS = 5


def run_analysis(spec: str, real: set):
    clip = runner.resolve_clip(spec)
    report, tracks = runner.analyze(clip, real)
    out = os.path.join(tempfile.mkdtemp(prefix="aquawatch_out_"), clip.clip_id)
    paths = runner.write_outputs(clip, tracks, report, out)
    return {"clip": clip, "report": report, "paths": paths, "out": out}


def show_advice(report):
    plan = recommend(report)
    if not plan.issues:
        return
    st.subheader("What you can do")
    for label in plan.issues:
        steps = plan.first_steps.get(label, [])
        if steps:
            with st.expander(f"First steps for: {pretty(label)}", expanded=label == plan.issues[0]):
                st.markdown("\n".join(f"- {x}" for x in steps))
    st.markdown("**Products that can help**")
    cols = st.columns(min(3, max(1, len(plan.products))))
    for i, r in enumerate(plan.products):
        with cols[i % len(cols)].container(border=True):
            st.markdown(f"**{r.product.name}**")
            st.caption(r.product.description)
            st.caption("Helps with: " + ", ".join(pretty(h) for h in r.helps_with))
            if r.product.how_to:
                st.caption("How to use: " + r.product.how_to)
            if r.product.caution:
                st.caption("⚠️ " + r.product.caution)
            for store, url in r.links.items():
                st.link_button(f"Find on {store}", url)
    st.caption(plan.disclaimer)


def show_result(res):
    report, paths, out, clip = res["report"], res["paths"], res["out"], res["clip"]
    level, headline = verdict(report)
    getattr(st, level)(f"**{headline}**")
    if report.errors:
        st.warning("Part of the analysis could not run, so this result may be incomplete.")
    left, right = st.columns([3, 2], gap="large")
    with left:
        if paths.get("video"):
            st.video(paths["video"])
            st.caption("Boxes show tracked fish: green is normal, orange is worth a look, red needs attention. "
                       "The bar at the bottom marks when alerts happen.")
        else:
            st.warning("No frames could be read from this video.")
    with right:
        cards = alert_cards(report)
        for c in cards[:MAX_CARDS]:
            with st.container(border=True):
                st.markdown(f"**{c['icon']} {c['title']}**  \n{c['tag']} · {c['when']}")
                if c["message"]:
                    st.caption(c["message"])
        if len(cards) > MAX_CARDS:
            with st.expander(f"Show {len(cards) - MAX_CARDS} more"):
                for c in cards[MAX_CARDS:]:
                    st.markdown(f"{c['icon']} **{c['title']}**, {c['when']}")
        if cards:
            st.caption("AquaWatch is a screening aid, not a veterinary diagnosis. If a fish looks unwell, "
                       "check water quality and ask an aquatic vet.")
    show_advice(report)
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


def main():
    st.set_page_config(page_title="AquaWatch", page_icon="🐟", layout="wide")
    st.title("🐟 AquaWatch")
    st.write("Upload a video of your aquarium. AquaWatch checks your fish for common signs of trouble.")

    avail = runner.real_available()
    with st.expander("Advanced"):
        use_mock = st.toggle("Use the simulated demo analysis instead of the real models", value=False, key="use_mock")
        st.caption("Real stages (turn off any you want to simulate):")
        picked = set()
        for stage in STAGES:
            ok = avail[stage] is None
            if st.checkbox(f"{stage}: {STAGE_HELP[stage]}", value=ok, disabled=use_mock or not ok, key=f"stage_{stage}"):
                picked.add(stage)
            if not ok:
                st.caption(f"{stage} is not available yet: {avail[stage]}")
    real = set() if use_mock else picked

    spec = None
    tab_up, tab_sample = st.tabs(["Upload a video", "Try a sample"])
    with tab_up:
        up = st.file_uploader("Choose a video of your tank", type=["mp4", "mov", "avi", "mkv"], key="upload")
        if up is not None:
            tmp = os.path.join(tempfile.mkdtemp(prefix="aquawatch_"), up.name)
            with open(tmp, "wb") as fh:
                fh.write(up.getbuffer())
            if st.button("Analyze my video", type="primary", key="analyze_upload"):
                spec = tmp
    with tab_sample:
        clips = runner.available_clips()
        choice = st.selectbox("Sample video", list(clips), key="sample")
        if st.button("Analyze sample", type="primary", key="analyze_sample"):
            spec = clips[choice]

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
