"""Smoke tests that run app.py headlessly with Streamlit's AppTest (no API calls)."""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(tempfile.mkdtemp()) / "progress.json"
os.environ["INTERVIEW_LOOP_DATA"] = str(DATA)  # must be set before core is imported
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(ROOT / "app.py")


def run(page: str | None = None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    if page:
        at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, at.exception
    return at


def test_practice_reveal_and_grade_saves_progress():
    at = run()
    assert any("Practice cards" in m.value for m in at.markdown)
    reveal = next(b for b in at.button if b.label == "Show key points")
    reveal.click().run()
    assert not at.exception
    good = at.button(key="g2")
    good.click().run()
    assert not at.exception
    saved = json.loads(DATA.read_text())
    assert len(saved["cards"]) == 1
    (card,) = saved["cards"].values()
    assert card["box"] == 1 and card["last"] == 2


def test_interview_without_key_shows_warning():
    at = run("Mock interview")
    assert any("API key" in w.value for w in at.warning)


def test_bank_search_filters():
    at = run("Question bank")
    at.text_input[1].input("LoRA").run()  # [0] is the API key field in the sidebar
    assert not at.exception
    assert any("1 of" in c.value or "2 of" in c.value for c in at.caption)


def test_progress_page_renders():
    at = run("Progress")
    assert any("il-bars" in m.value for m in at.markdown)


def test_session_mode_does_not_write_file(monkeypatch):
    monkeypatch.setenv("INTERVIEW_LOOP_PROGRESS", "session")
    before = DATA.read_text() if DATA.exists() else None
    at = run()
    assert any("until you close this tab" in c.value for c in at.sidebar.caption)
    next(b for b in at.button if b.label == "Show key points").click().run()
    at.button(key="g3").click().run()
    assert not at.exception
    after = DATA.read_text() if DATA.exists() else None
    assert before == after


def test_progress_page_has_backup_download():
    at = run("Progress")
    assert any(e.proto.label == "Download my progress (.json)" for e in at.get("download_button"))


def test_grading_queues_a_toast():
    at = run()
    next(b for b in at.button if b.label == "Show key points").click().run()
    at.button(key="g2").click().run()
    assert not at.exception
    assert any("Next review in" in t.value for t in at.toast)


def test_next_appears_after_reveal_and_moves_on():
    at = run()
    assert any(b.label == "Skip" for b in at.button)
    first = at.session_state["card_id"]
    next(b for b in at.button if b.label == "Show key points").click().run()
    assert not any(b.label == "Skip" for b in at.button)
    at.button(key="next_bottom").click().run()
    assert not at.exception
    assert at.session_state["card_id"] != first


def test_next_after_claude_feedback_grades_from_score():
    import core
    at = run()
    qid = at.session_state["card_id"]
    fb = core.Feedback(score=4, verdict="Solid", covered=["a"], missing=[], better_answer="b", follow_up="c")
    at.session_state["feedback"] = {qid: fb}
    at.run()
    at.button(key="next_top").click().run()
    assert not at.exception
    saved = json.loads(DATA.read_text())
    assert saved["cards"][qid]["last"] == 2  # 4/5 -> Good
    assert any("Graded Good from Claude's 4/5" in t.value for t in at.toast)
