import random
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402

TOPICS, BANK = core.load_bank()


def test_bank_loads_and_ids_unique():
    assert len(BANK) >= 90
    assert len({q.id for q in BANK}) == len(BANK)
    assert {q.topic for q in BANK} == set(TOPICS)
    assert all(1 <= q.difficulty <= 3 and q.key_points for q in BANK)


def test_next_box_schedule():
    assert core.next_box(3, 0) == (0, 0)          # Again resets
    assert core.next_box(0, 1) == (1, 1)          # Hard from new
    assert core.next_box(3, 1) == (3, 4)          # Hard keeps box, half interval (7/2 -> 4)
    assert core.next_box(2, 2) == (3, 7)          # Good moves up one
    assert core.next_box(2, 3) == (4, 14)         # Easy moves up two
    assert core.next_box(6, 3) == (6, 60)         # capped at top box


def test_grade_updates_card_and_log():
    p = core.Progress()
    now = 1_800_000_000.0
    p.grade("stats-1", 2, now=now)
    card = p.cards["stats-1"]
    assert card["box"] == 1 and card["seen"] == 1
    assert card["due"] == now + core.DAY_S
    p.grade("stats-1", 0, now=now)
    assert p.cards["stats-1"]["due"] == now + core.AGAIN_DELAY_S
    assert p.log[date.fromtimestamp(now).isoformat()] == 2


def test_queue_prefers_due_then_new():
    p = core.Progress()
    p.grade("stats-1", 0, now=0)  # due long ago
    nxt = p.pick_next(BANK, ["stats"], rng=random.Random(0))
    assert nxt.id == "stats-1"
    nxt = p.pick_next(BANK, ["stats"], skip="stats-1", rng=random.Random(0))
    assert nxt.topic == "stats" and nxt.id != "stats-1"


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "progress.json"
    p = core.Progress(level="Senior")
    p.grade("ml-2", 3)
    p.add_session({"ts": 1, "role": "r", "round": "ml", "level": "Senior", "overall": 4, "hire": "Hire"})
    p.save(path)
    q = core.Progress.load(path)
    assert q.cards == p.cards and q.sessions == p.sessions and q.level == "Senior"


def test_load_missing_or_corrupt(tmp_path):
    assert core.Progress.load(tmp_path / "nope.json").cards == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert core.Progress.load(bad).cards == {}


def test_streak():
    p = core.Progress(log={"2026-12-01": 3, "2026-11-30": 1, "2026-11-28": 2})
    assert p.streak(today=date(2026, 12, 2)) == 2   # today not yet practiced: counts from yesterday
    assert p.streak(today=date(2026, 12, 1)) == 2


def test_interviewer_brief_mentions_setup():
    brief = core.interviewer_brief("Data Analyst", "coding", "Senior", 3, "fintech", BANK, rng=random.Random(1))
    assert "Data Analyst" in brief and "Question 2 of 3" in brief and "fintech" in brief


def test_from_dict_rejects_other_json():
    import pytest
    with pytest.raises(ValueError):
        core.Progress.from_dict(["not", "progress"])
    with pytest.raises(ValueError):
        core.Progress.from_dict({"cards": "nope"})
    p = core.Progress(level="Staff")
    p.grade("sql-1", 2)
    assert core.Progress.from_dict(__import__("json").loads(p.to_json())).cards == p.cards


def test_natural_style_starts_with_introduction_and_has_no_numbering():
    brief = core.interviewer_brief("Data Analyst", "coding", "Senior", 3, "fintech", BANK, rng=random.Random(1), style="natural")
    assert "introduce themselves" in brief and "about 3 different topics" in brief and "fintech" in brief
    assert "Question 2 of" not in brief
