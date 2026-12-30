"""streamlit run label.py: score 40 conversations by hand, with the judge's rubric but without its scores."""

import json
from pathlib import Path

import streamlit as st

from regress.judge import CRITERIA, transcript

LABELS = Path("labels.json")
RESULT = Path("results/v3.json")

st.title("Label conversations")
if not RESULT.exists():
    st.error("Run `python -m regress run v3 --judge` first.")
    st.stop()

cases = json.loads(RESULT.read_text(encoding="utf-8"))["cases"][:40]
labels = json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {}
todo = [case for case in cases if case["id"] not in labels]

st.progress(len(labels) / len(cases), f"{len(labels)} of {len(cases)} done")
if not todo:
    st.success("All done. Now run `python -m regress agreement v3`.")
    st.stop()

case = todo[0]
st.subheader(case["id"])
st.text(transcript(case["runs"][0]["messages"]))
with st.form(case["id"]):
    scores = {
        name: st.radio(f"**{name}**: {text}", range(1, 6), index=None, horizontal=True)
        for name, text in CRITERIA.items()
    }
    if st.form_submit_button("Save and next"):
        if None in scores.values():
            st.warning("Score every criterion.")
        else:
            labels[case["id"]] = scores
            LABELS.write_text(json.dumps(labels, indent=1), encoding="utf-8")
            st.rerun()
