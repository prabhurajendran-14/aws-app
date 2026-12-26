"""Streamlit review app: check documents, review uncertain findings, watch the metrics.

Run from the repo root:
    streamlit run app/review_app.py

The app uses the same library and SQLite database as the API, so a run started
from the API, the command line or this app shows up everywhere.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from docqa import storage, tracing
from docqa.config import REPO_ROOT, load_settings
from docqa.display import highlight
from docqa.llm_client import LLMClient, ReplayClient
from docqa.run_logging import check_and_log
from docqa.skills.rules import font_and_size

st.set_page_config(page_title="AI Document QA Workflow", page_icon="📄", layout="wide")

settings = load_settings()
conn = storage.connect(settings.storage.database())


@st.cache_resource
def start_tracing() -> tracing.Tracer:
    """Set up Langfuse tracing once per app process, not on every rerun."""
    return tracing.setup(settings)


start_tracing()

SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}


REPLAY = settings.demo.replay_file


def llm_client() -> LLMClient | None:
    if REPLAY:  # demo mode: real recorded model output, no API calls
        path = REPO_ROOT / REPLAY if not REPLAY.startswith("/") else REPLAY
        return ReplayClient.from_file(path, settings.llm, settings.demo.replay_delay_seconds)
    try:
        return LLMClient.from_settings(settings.llm)
    except RuntimeError:
        return None


def show_finding(f: dict, with_context: bool = True) -> None:
    st.markdown(f"{SEVERITY_ICON.get(f['severity'], '')} **{f['skill']}** · paragraph "
                f"{f['paragraph_index']} · confidence {f['confidence']:.2f}")
    st.markdown(f"**Issue:** {f['issue']}  \n**Suggested fix:** {f['suggested_fix']}")
    if with_context:
        st.markdown(f"> {highlight(f.get('context'), f['quote'])}", unsafe_allow_html=True)


# --- Sidebar ------------------------------------------------------------------

st.sidebar.title("📄 AI Document QA Workflow")
# Fixed labels: if a label changed (say, a count in it), Streamlit would reset the choice.
page = st.sidebar.radio("Page", ["Check a document", "Review queue", "Runs and metrics"],
                        key="page", label_visibility="collapsed")
waiting = len(storage.review_queue(conn))
st.sidebar.markdown(f"**{waiting}** finding(s) waiting for review")
reviewer = st.sidebar.text_input("Your name (for reviews)", key="reviewer")
st.sidebar.caption(f"Model: {settings.llm.model}  \nPrompts: "
                   f"{', '.join(sorted(set(settings.prompt_versions.values())))}  \n"
                   f"Report ≥ {settings.routing.confidence_threshold} · "
                   f"discard < {settings.routing.discard_below}  \n"
                   f"Tracing: {'Langfuse' if tracing.current().enabled else 'off'}")


# --- Page 1: check a document -------------------------------------------------

if page == "Check a document":
    st.title("Check a document")
    client_available = llm_client() is not None
    if REPLAY:
        st.info("Demo mode: the LLM skills replay real model output recorded for the sample "
                "documents, so no API calls are made. Rules, guardrails and routing run live.")
    elif not client_available:
        st.info("No API key found, so only the rule skills will run.")
    uploaded = st.file_uploader("Word document", type=["docx"])
    rules_only = st.checkbox("Rules only (no API cost)", value=not client_available,
                             disabled=not client_available)

    if uploaded is not None and st.button("Check", type="primary"):
        with st.spinner("Checking..."), tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / Path(uploaded.name).name
            path.write_bytes(uploaded.getvalue())
            report, log = check_and_log(path, settings, None if rules_only else llm_client())
        st.session_state["last_run"] = log.run_id

    run_id = st.session_state.get("last_run")
    result = storage.run_report(conn, run_id) if run_id else None
    if result:
        if result["status"] == "rejected_input":
            st.error(result["error"])
        else:
            st.subheader(result["document"])
            status = result["status"].replace("_", " ")
            st.markdown(f"**Status:** {'🟠' if status == 'needs review' else '🟢'} {status}")
            cols = st.columns(5)
            cols[0].metric("In report", len(result["report"]))
            cols[1].metric("Waiting for review", len(result["pending_review"]))
            cols[2].metric("Dismissed / blocked",
                           f"{len(result['dismissed'])} / {len(result['blocked'])}")
            cols[3].metric("Cost", f"${result['cost_usd']:.4f}")
            cols[4].metric("Time", f"{result['latency_seconds']:.1f} s")
            if result.get("trace_url"):
                st.markdown(f"[View this run's trace in Langfuse]({result['trace_url']})")
            if result["partial"]:
                st.warning("Partial report: some checks did not run. The reasons are under Not checked.")
            st.markdown("### Report")
            if not result["report"]:
                st.success("No issues found.")
            for group in result["font_groups"]:
                with st.expander(group["summary"]):
                    for f in group["findings"]:
                        show_finding(f)
            for f in result["report"]:
                if f["skill"] == font_and_size.SKILL:
                    continue  # already shown in its group
                with st.container(border=True):
                    show_finding(f)
            if result["pending_review"]:
                st.info(f"{len(result['pending_review'])} uncertain finding(s) are in the review queue.")
            st.markdown("### Not checked")
            for line in result["not_checked"]:
                st.markdown(f"- {line}")


# --- Page 2: review queue -----------------------------------------------------

elif page == "Review queue":
    st.title("Review queue")
    st.caption("Findings the model was unsure about. Accepted ones join the document's report; "
               "rejected ones are kept as examples of false alarms.")
    queue = storage.review_queue(conn)
    if not queue:
        st.success("Nothing waiting for review.")
    elif not reviewer.strip():
        st.warning("Enter your name in the sidebar to review findings.")
    for f in queue:
        with st.container(border=True):
            st.caption(f"{f['document']} · run {f['run_id'][:8]} · {f['timestamp']}")
            show_finding(f)
            left, right, _ = st.columns([1, 1, 6])
            decision = None
            if left.button("✅ Accept", key=f"accept-{f['id']}", disabled=not reviewer.strip()):
                decision = True
            if right.button("❌ Reject", key=f"reject-{f['id']}", disabled=not reviewer.strip()):
                decision = False
            if decision is not None:
                status = storage.record_decision(conn, f["id"], decision, reviewer.strip())
                st.toast(f"{'Accepted' if decision else 'Rejected'}. Run is now {status.replace('_', ' ')}.")
                st.rerun()


# --- Page 3: runs and metrics -------------------------------------------------

else:
    st.title("Runs and metrics")
    rows = storage.list_runs(conn, limit=1000)
    if not rows:
        st.info("No runs yet. Check a document first.")
    else:
        runs = pd.DataFrame([dict(row) for row in rows]).drop(columns=["data"])
        runs["timestamp"] = pd.to_datetime(runs["timestamp"])
        # Number runs 1, 2, 3... oldest first. Charts use this, not the clock, so runs
        # made seconds apart still get a bar each.
        runs["run"] = range(len(runs), 0, -1)
        checked = runs[runs["status"] != "rejected_input"]
        llm_runs = checked[checked["model"].notna()]
        surfaced = checked["reported"].sum() + checked["queued"].sum()

        decisions = conn.execute("SELECT accepted FROM reviews").fetchall()
        accepted = sum(row["accepted"] for row in decisions)

        cols = st.columns(6)
        cols[0].metric("Runs", len(runs), help="Including rejected uploads")
        cols[1].metric("Review rate", f"{checked['queued'].sum() / surfaced:.0%}" if surfaced else "–",
                       help="Share of findings sent to a person")
        cols[2].metric("Accepted in review",
                       f"{accepted / len(decisions):.0%}" if decisions else "–",
                       help="Of reviewed findings, the share that were real issues")
        cols[3].metric("Dismissed / blocked",
                       f"{checked['dismissed'].sum()} / {checked['blocked'].sum()}")
        cols[4].metric("Avg cost per LLM run",
                       f"${llm_runs['cost_usd'].mean():.4f}" if len(llm_runs) else "–")
        cols[5].metric("Avg time", f"{checked['latency_seconds'].mean():.1f}s" if len(checked) else "–")

        st.markdown("#### Findings per run (latest 30)")
        recent = checked.head(30).iloc[::-1]
        st.bar_chart(recent.set_index("run")[["reported", "queued", "dismissed", "blocked"]],
                     x_label="Run (oldest to newest)", y_label="Findings",
                     # reported blue, queued amber, dismissed grey, blocked red
                     color=["#2563eb", "#f59e0b", "#9ca3af", "#dc2626"])

        left, right = st.columns(2)
        with left:
            st.markdown("#### Cost per LLM run (USD)")
            if len(llm_runs):
                st.bar_chart(llm_runs.set_index("run")["cost_usd"], x_label="Run", y_label="USD")
        with right:
            st.markdown("#### Time per run (seconds)")
            st.bar_chart(checked.set_index("run")["latency_seconds"], x_label="Run", y_label="Seconds")

        st.markdown("#### By skill")
        per_skill: dict[str, dict] = {}
        for row in rows:
            log = json.loads(row["data"])
            for skill, s in log["skills"].items():
                totals = per_skill.setdefault(skill, {"reported": 0, "queued": 0, "dismissed": 0,
                                                      "blocked": 0, "failed runs": 0, "tokens": 0,
                                                      "cost_usd": 0.0})
                for key in ("reported", "queued", "dismissed", "blocked"):
                    totals[key] += s[key]
                totals["failed runs"] += int(bool(s["failed"]) and log["model"] is not None)
                totals["tokens"] += s["input_tokens"] + s["output_tokens"]
                totals["cost_usd"] += s["cost_usd"]
        st.dataframe(pd.DataFrame(per_skill).T.round({"cost_usd": 4}), width="stretch")

        st.markdown("#### Recent runs")
        st.dataframe(runs[["run", "timestamp", "document", "status", "partial", "model", "reported", "queued",
                           "dismissed", "blocked", "errors", "cost_usd", "latency_seconds", "run_id"]],
                     width="stretch", hide_index=True)
