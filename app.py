"""Interview Loop: DS/ML interview practice in Streamlit.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime

import streamlit as st

import core
import ui

st.set_page_config(page_title="Interview Loop", page_icon="🎯", layout="wide")
ui.inject_css()


# ---------------------------------------------------------------- data + state

@st.cache_resource
def load_bank():
    topics, bank = core.load_bank()
    return topics, bank, {q.id: q for q in bank}


TOPICS, BANK, BY_ID = load_bank()
ss = st.session_state

# "file" (default): one progress.json on disk, for running on your own machine.
# "session": each visitor's progress lives in their browser session only. Use this
# when hosting publicly (e.g. Streamlit Community Cloud) so visitors don't share a file.
SESSION_MODE = os.environ.get("INTERVIEW_LOOP_PROGRESS", "file").lower() == "session"

if "progress" not in ss:
    ss.progress = core.Progress() if SESSION_MODE else core.Progress.load()
progress: core.Progress = ss.progress
ss.setdefault("card_id", None)
ss.setdefault("revealed", False)
ss.setdefault("feedback", {})  # card id -> Feedback | error str
ss.setdefault("iv", None)  # active mock interview


def save() -> None:
    if not SESSION_MODE:
        ss.progress.save()


def selected_topics() -> list[str]:
    return progress.topics or list(TOPICS)


def secret_key() -> str:
    try:
        return st.secrets.get("ANTHROPIC_API_KEY", "")
    except Exception:  # no secrets.toml
        return ""


# ---------------------------------------------------------------- sidebar

with st.sidebar:
    ui.brand(progress.streak())
    page = st.radio("Section", ["Practice", "Mock interview", "Progress", "Question bank"], label_visibility="collapsed")
    st.divider()

    has_env_key = bool(os.environ.get("ANTHROPIC_API_KEY") or secret_key())
    key_input = st.text_input(
        "Anthropic API key",
        type="password",
        placeholder="Using key from environment" if has_env_key else "sk-ant-...",
        help="Needed for Claude feedback and mock interviews. Kept only for this browser session. "
             "Get one at console.anthropic.com.",
    )
    api_key = key_input.strip() or secret_key() or None
    ai_ready = bool(api_key or has_env_key)
    if not ai_ready:
        st.info("Card practice works without a key. Add one to unlock Claude feedback and mock interviews.")

    level = st.selectbox("Target level", core.LEVELS, index=core.LEVELS.index(progress.level))
    if level != progress.level:
        progress.level = level
        save()
    st.caption(f"Model: `{core.MODEL}`")
    if SESSION_MODE:
        st.caption("Your progress lasts until you close this tab. Download a backup from **Progress** to keep it.")

# One-shot celebration queued by the previous run (toasts and balloons don't survive st.rerun).
if flash := ss.pop("flash", None):
    st.toast(flash["msg"], icon=flash.get("icon"))
    if flash.get("party"):
        st.balloons()


def client():
    return core.make_client(api_key)


# ---------------------------------------------------------------- practice

def pick_card(skip: str | None = None) -> None:
    q = progress.pick_next(BANK, selected_topics(), skip=skip)
    ss.card_id = q.id if q else None
    ss.revealed = False


GRADE_FLASH = [
    ("Back in 10 minutes. You've got this.", "🔁"),
    ("Tough one. See you in {t}.", "💪"),
    ("Nice! Next review in {t}.", "✅"),
    ("Easy! Pushed out to {t}.", "🚀"),
]


# Claude's 1-5 score -> self-grade (0 Again, 1 Hard, 2 Good, 3 Easy), used when you press
# Next after getting feedback without grading the card yourself.
SCORE_TO_GRADE = {1: 0, 2: 0, 3: 1, 4: 2, 5: 3}


def apply_grade(q, g: int, source: str = "") -> None:
    card = progress.cards.get(q.id, {"box": 0})
    before = card["box"]
    _, days = core.next_box(before, g)
    progress.grade(q.id, g)
    save()
    if before < core.MASTERED_BOX <= progress.cards[q.id]["box"]:
        ss.flash = {"msg": "Card mastered! It won't come back for weeks.", "icon": "🏆", "party": True}
    else:
        msg, icon = GRADE_FLASH[g]
        ss.flash = {"msg": source + msg.format(t=core.fmt_interval(days)), "icon": icon}


def next_question(q) -> None:
    """Move on. If Claude scored this answer and you didn't grade it, schedule it from that score."""
    fb = ss.feedback.get(q.id)
    if fb is not None and not isinstance(fb, str):
        score = core.clamp5(fb.score)
        g = SCORE_TO_GRADE[score]
        apply_grade(q, g, f"Graded {core.GRADES[g]} from Claude's {score}/5. ")
    ss.feedback.pop(q.id, None)
    pick_card(skip=q.id)
    st.rerun()


def render_feedback(fb, qid: str) -> None:
    if isinstance(fb, str):
        st.error(fb)
        return
    score = core.clamp5(fb.score)
    with st.container(border=True, key=f"fb_{qid}_{score}"):
        ui.score_ring(score, f"{score}/5", fb.verdict)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(":green[**You covered**]")
            st.markdown("\n".join(f"- {x}" for x in fb.covered) or "- Nothing substantial yet")
        with c2:
            st.markdown(":red[**Missing or off**]")
            st.markdown("\n".join(f"- {x}" for x in fb.missing) or "- No major gaps")
        st.markdown("**A stronger answer**")
        st.write(fb.better_answer)
        st.markdown(f"**Likely follow-up:** {fb.follow_up}")


def page_practice() -> None:
    ui.hero("Practice cards", "Answer out loud or in writing, compare with the key points, then grade yourself. Cards you miss come back sooner.")

    chosen = st.pills("Topics", list(TOPICS), selection_mode="multi", default=selected_topics(),
                      format_func=lambda k: TOPICS[k], key="topic_pills")
    if chosen and sorted(chosen) != sorted(selected_topics()):
        progress.topics = [k for k in TOPICS if k in chosen]
        save()
        if ss.card_id and BY_ID[ss.card_id].topic not in chosen:
            ss.card_id = None
    due, fresh = progress.queue(BANK, selected_topics())
    ui.queue_chips(len(due), len(fresh))

    if ss.card_id is None or BY_ID.get(ss.card_id) is None:
        pick_card()
    if ss.card_id is None:
        st.success("All caught up. Add more topics above, or run a mock interview.", icon="🎉")
        return

    q = BY_ID[ss.card_id]
    with st.container(border=True, key=f"card_{q.id}"):
        st.caption(f"{TOPICS[q.topic].upper()} · {core.DIFFICULTY_LABEL[q.difficulty]} · {progress.status(q.id)}")
        st.subheader(q.question)
        answer = st.text_area("Your answer (optional)", key=f"ans_{q.id}", height=140,
                              placeholder="Answer as you would out loud in the interview.")

        c1, c2, c3 = st.columns([1.4, 1.2, 1])
        if c1.button("Get feedback from Claude", disabled=not ai_ready, use_container_width=True,
                     help=None if ai_ready else "Add an API key in the sidebar"):
            if not answer.strip():
                ss.feedback[q.id] = "Write an answer first, then ask for feedback."
            else:
                with st.spinner("Claude is reading your answer…"):
                    try:
                        fb = core.grade_answer(client(), q, TOPICS[q.topic], answer, progress.level)
                        ss.feedback[q.id] = fb
                        if core.clamp5(fb.score) == 5:
                            st.balloons()
                    except core.ClaudeError as e:
                        ss.feedback[q.id] = str(e)
        if c2.button("Show key points", type="primary", disabled=ss.revealed, use_container_width=True):
            ss.revealed = True
        has_score = q.id in ss.feedback and not isinstance(ss.feedback[q.id], str)
        answered = has_score or ss.revealed
        if answered:
            if c3.button("Next question →", key="next_top", type="primary", use_container_width=True):
                next_question(q)
        elif c3.button("Skip", key="skip", use_container_width=True):
            pick_card(skip=q.id)
            st.rerun()

        if q.id in ss.feedback:
            render_feedback(ss.feedback[q.id], q.id)

        if ss.revealed:
            with st.container(key=f"kp_{q.id}"):
                st.markdown("**Key points**")
                st.markdown("\n".join(f"- {k}" for k in q.key_points))
                if q.code:
                    st.code(q.code, language="sql" if q.topic == "sql" else "python")
            st.markdown("**How did you do?**")
            with st.container(key="grades"):
                cols = st.columns(4)
                card = progress.cards.get(q.id, {"box": 0})
                for g, (col, label) in enumerate(zip(cols, core.GRADES)):
                    _, days = core.next_box(card["box"], g)
                    if col.button(f"**{label}**  \n:small[next in {core.fmt_interval(days)}]", key=f"g{g}", use_container_width=True):
                        apply_grade(q, g)
                        ss.feedback.pop(q.id, None)
                        pick_card(skip=q.id)
                        st.rerun()

        # A second Next at the bottom, so you don't have to scroll back up past long feedback.
        if answered:
            hint = ("Uses Claude's score to schedule this card if you haven't graded it." if has_score
                    else "Grade the card above to schedule it, or move on without grading.")
            _, right = st.columns([2, 1])
            if right.button("Next question →", key="next_bottom", type="primary", use_container_width=True, help=hint):
                next_question(q)


# ---------------------------------------------------------------- mock interview

def render_scorecard(sc: core.Scorecard, setup: dict) -> None:
    with st.container(border=True, key=f"sc_{id(sc)}"):
        st.subheader("Scorecard")
        overall = core.clamp5(sc.overall)
        ui.score_ring(overall, sc.hire_signal,
                      f"{setup['role']} · {core.ROUNDS[setup['round']][0]} · {setup['level']}", size=104)
        st.write(sc.summary)
        dcols = st.columns(max(1, len(sc.dimensions)))
        for col, d in zip(dcols, sc.dimensions):
            col.metric(d.name, f"{core.clamp5(d.score)}/5")
            col.caption(d.note)
        if sc.per_question:
            st.markdown("**Question by question**")
            for pq in sc.per_question:
                st.markdown(f"- **{core.clamp5(pq.score)}/5** {pq.question}: {pq.note}")
        c1, c2 = st.columns(2)
        c1.markdown(":green[**Strengths**]\n" + "\n".join(f"- {x}" for x in sc.strengths))
        c2.markdown(":red[**To improve**]\n" + "\n".join(f"- {x}" for x in sc.improve))
        if sc.study_next:
            st.markdown("**Study next:** " + ", ".join(sc.study_next))


def page_interview() -> None:
    ui.hero("Mock interview", "Claude plays the interviewer. Introduce yourself, and it follows up on what you say, or choose structured questions. End the round to get a scorecard.")
    if not ai_ready:
        st.warning("Add your Anthropic API key in the sidebar to run a mock interview.")
        return

    iv = ss.iv
    if iv is None:
        with st.form("setup"):
            role = st.selectbox("Role", core.ROLES)
            round_key = st.selectbox("Round", list(core.ROUNDS), format_func=lambda k: core.ROUNDS[k][0])
            style = st.radio("Interview style", list(core.STYLES), format_func=core.STYLES.get, horizontal=True,
                             help="Natural: introduce yourself, and the interviewer follows up on what you say. "
                                  "Structured: a set number of numbered questions.")
            c1, c2 = st.columns(2)
            lvl = c1.selectbox("Level", core.LEVELS, index=core.LEVELS.index(progress.level))
            n = c2.selectbox("Questions or topics", [3, 5, 8], index=1)
            jd = st.text_area("Company or job description (optional)",
                              placeholder='Paste a job description, or a focus like "fintech, fraud models, heavy SQL"')
            if st.form_submit_button("Start interview", type="primary"):
                ss.iv = {
                    "setup": {"role": role, "round": round_key, "level": lvl, "n": n, "style": style},
                    "system": core.interviewer_brief(role, round_key, lvl, n, jd, BANK, style=style),
                    "turns": [{"role": "user", "content": "I'm ready. Please begin the interview."}],
                    "pending": True,
                    "score": None,
                }
                st.rerun()
        return

    setup = iv["setup"]
    st.caption(f"{setup['role']} · {core.ROUNDS[setup['round']][0]} · {setup['level']} · "
               + (f"natural conversation, about {setup['n']} topics" if setup.get("style") == "natural" else f"{setup['n']} questions"))

    for t in iv["turns"][1:]:
        with st.chat_message("assistant" if t["role"] == "assistant" else "user"):
            st.markdown(t["content"])

    if iv["pending"]:
        with st.chat_message("assistant"):
            typing = st.empty()
            typing.markdown(ui.TYPING, unsafe_allow_html=True)

            def reply():
                first = True
                for chunk in core.stream_interviewer(client(), iv["system"], iv["turns"]):
                    if first:
                        typing.empty()  # swap the bouncing dots for the real words
                        first = False
                    yield chunk

            try:
                text = st.write_stream(reply())
                typing.empty()
                iv["turns"].append({"role": "assistant", "content": text if isinstance(text, str) else "".join(text)})
            except core.ClaudeError as e:
                typing.empty()
                st.error(str(e))
                if iv["turns"][-1]["role"] == "user" and len(iv["turns"]) > 1:
                    # put the unanswered message back so the user can resend it
                    ss["iv_retry"] = iv["turns"].pop()["content"]
        iv["pending"] = False

    answered = sum(1 for t in iv["turns"][1:] if t["role"] == "user")
    c1, c2, _ = st.columns([1, 1, 3])
    if c1.button("End & score", disabled=answered == 0 or iv["score"] is not None, type="primary"):
        with st.spinner("Writing your scorecard… this can take up to a minute."):
            try:
                sc = core.score_interview(client(), setup["role"], setup["round"], setup["level"], iv["turns"][1:])
                iv["score"] = sc
                progress.add_session({
                    "ts": time.time(), "role": setup["role"], "round": setup["round"], "level": setup["level"],
                    "overall": core.clamp5(sc.overall), "hire": sc.hire_signal, "summary": sc.summary,
                    "study": sc.study_next[:6],
                })
                save()
                if core.clamp5(sc.overall) >= 4:
                    st.balloons()
                    st.toast(f"{sc.hire_signal}! Strong round.", icon="🎉")
            except core.ClaudeError as e:
                st.error(str(e))
    if c2.button("New interview"):
        ss.iv = None
        st.rerun()

    if iv["score"] is not None:
        render_scorecard(iv["score"], setup)
    else:
        retry = ss.pop("iv_retry", None)
        if retry:
            st.info("Your last message wasn't sent. Copy it from below and send it again.")
            st.code(retry, language=None)
        if msg := st.chat_input("Your answer"):
            iv["turns"].append({"role": "user", "content": msg})
            iv["pending"] = True
            st.rerun()


# ---------------------------------------------------------------- progress

def page_progress() -> None:
    ui.hero("Progress", f"A card counts as mastered once it reaches box {core.MASTERED_BOX} (a two-week interval).")
    cards = progress.cards.values()
    reviews = sum(c.get("seen", 0) for c in cards)
    mastered = sum(1 for c in cards if c["box"] >= core.MASTERED_BOX)
    due_now = sum(1 for c in cards if c["due"] <= time.time())
    avg = (f"{sum(s['overall'] for s in progress.sessions) / len(progress.sessions):.1f}" if progress.sessions else "–")
    cols = st.columns(5)
    cols[0].metric("Cards reviewed", reviews)
    cols[1].metric("Mastered", f"{mastered} / {len(BANK)}")
    cols[2].metric("Due now", due_now)
    streak = progress.streak()
    cols[3].metric("Streak", f"{streak} day{'s' if streak != 1 else ''}")
    cols[4].metric("Avg mock score", avg)

    st.subheader("Mastery by topic")
    rows = []
    for key, name in TOPICS.items():
        qs = [q for q in BANK if q.topic == key]
        m = sum(1 for q in qs if progress.cards.get(q.id, {}).get("box", 0) >= core.MASTERED_BOX)
        learning = sum(1 for q in qs if q.id in progress.cards) - m
        rows.append((name, m, learning, len(qs)))
    ui.mastery_bars(rows)
    st.caption("Solid bar: mastered · light bar: learning")

    st.subheader("Mock interview history")
    if not progress.sessions:
        st.caption("No mock interviews yet. Your scorecards will collect here.")
    for s in progress.sessions:
        when = datetime.fromtimestamp(s["ts"]).strftime("%b %d, %Y")
        with st.expander(f"{when} · {core.ROUNDS.get(s['round'], (s['round'],))[0]} · {s['role']} · **{s['overall']}/5** ({s['hire']})"):
            st.write(s.get("summary", ""))
            if s.get("study"):
                st.markdown("**Study next:** " + ", ".join(s["study"]))

    st.subheader("Back up or restore")
    st.download_button("Download my progress (.json)", data=progress.to_json(),
                       file_name="interview-loop-progress.json", mime="application/json")
    upload = st.file_uploader("Restore from a backup file", type="json")
    if upload is not None and st.button("Restore this backup"):
        try:
            ss.progress = core.Progress.from_dict(json.loads(upload.getvalue().decode("utf-8")))
        except (ValueError, UnicodeDecodeError) as e:
            st.error(f"That file couldn't be restored: {e}")
        else:
            save()
            ss.card_id = None
            st.rerun()

    st.subheader("Reset")
    confirm = st.checkbox("I want to erase all card progress and interview history")
    if st.button("Erase my progress", disabled=not confirm):
        topics, lvl = progress.topics, progress.level
        ss.progress = core.Progress(topics=topics, level=lvl)
        save()
        ss.card_id = None
        st.rerun()


# ---------------------------------------------------------------- question bank

def page_bank() -> None:
    ui.hero("Question bank", f"All {len(BANK)} questions with their key points. Search, browse, or send any card to practice.")
    c1, c2 = st.columns([3, 1])
    query = c1.text_input("Search", placeholder="e.g. window function, p-value, LoRA").strip().lower()
    topic = c2.selectbox("Topic", ["", *TOPICS], format_func=lambda k: TOPICS.get(k, "All topics"))
    items = [q for q in BANK
             if (not topic or q.topic == topic)
             and (not query or query in (q.question + " " + " ".join(q.key_points) + " " + (q.code or "")).lower())]
    st.caption(f"{len(items)} of {len(BANK)} questions")
    for q in items:
        with st.expander(f"**{TOPICS[q.topic]}** · {q.question}"):
            st.caption(progress.status(q.id))
            st.markdown("\n".join(f"- {k}" for k in q.key_points))
            if q.code:
                st.code(q.code, language="sql" if q.topic == "sql" else "python")
            if st.button("Practice this card", key=f"p_{q.id}"):
                if q.topic not in selected_topics():
                    progress.topics = [*selected_topics(), q.topic]
                    save()
                ss.card_id, ss.revealed = q.id, False
                st.info("Card queued. Open **Practice** in the sidebar.")


{"Practice": page_practice, "Mock interview": page_interview, "Progress": page_progress, "Question bank": page_bank}[page]()
