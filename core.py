"""Interview Loop core: question bank, spaced repetition, progress storage, and Claude calls.

Kept free of Streamlit so it can be tested and reused (e.g. from a CLI or notebook).
"""

from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator, Literal

import anthropic
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
QUESTIONS_PATH = ROOT / "questions.json"
DEFAULT_PROGRESS_PATH = Path(os.environ.get("INTERVIEW_LOOP_DATA", ROOT / "progress.json"))

MODEL = os.environ.get("INTERVIEW_LOOP_MODEL", "claude-opus-5-5")
FALLBACK_BETA = "server-side-fallback-2026-07-01"


# ---------------------------------------------------------------- question bank

@dataclass(frozen=True)
class Question:
    id: str
    topic: str
    difficulty: int
    question: str
    key_points: tuple[str, ...]
    code: str | None = None


def load_bank(path: Path = QUESTIONS_PATH) -> tuple[dict[str, str], list[Question]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    questions = [
        Question(
            id=q["id"],
            topic=q["topic"],
            difficulty=int(q["difficulty"]),
            question=q["question"],
            key_points=tuple(q["key_points"]),
            code=q.get("code"),
        )
        for q in data["questions"]
    ]
    return data["topics"], questions


DIFFICULTY_LABEL = {1: "Warm-up", 2: "Standard", 3: "Hard"}

ROUNDS: dict[str, tuple[str, list[str]]] = {
    "mixed": ("Mixed technical screen", ["stats", "ml", "sql", "product", "dl"]),
    "stats": ("Stats & probability", ["stats"]),
    "ml": ("ML theory deep dive", ["ml"]),
    "dl": ("Deep learning & LLMs", ["dl"]),
    "coding": ("SQL & Python live coding", ["sql", "py"]),
    "product": ("Product sense & A/B testing", ["product"]),
    "sysd": ("ML system design", ["sysd"]),
    "behav": ("Behavioral", ["behav"]),
}

ROLES = [
    "Data Scientist (product / analytics)",
    "Data Scientist (ML / modeling)",
    "Machine Learning Engineer",
    "AI / LLM Engineer",
    "Data Analyst",
]
LEVELS = ["Intern / new grad", "Mid-level", "Senior", "Staff"]


# ---------------------------------------------------------------- spaced repetition (Leitner boxes)

INTERVALS_DAYS = [0, 1, 3, 7, 14, 30, 60]  # indexed by box
GRADES = ["Again", "Hard", "Good", "Easy"]
MASTERED_BOX = 4
AGAIN_DELAY_S = 10 * 60
DAY_S = 86_400


def next_box(box: int, grade: int) -> tuple[int, int]:
    """Return (new_box, interval_days) for a grade 0=Again .. 3=Easy."""
    if grade == 0:
        return 0, 0
    if grade == 1:
        new = max(1, box)
        return new, max(1, round(INTERVALS_DAYS[new] / 2))
    new = min(len(INTERVALS_DAYS) - 1, box + (1 if grade == 2 else 2))
    return new, INTERVALS_DAYS[new]


def fmt_interval(days: int) -> str:
    if days == 0:
        return "10 min"
    if days == 1:
        return "1 day"
    if days < 30:
        return f"{days} days"
    return f"{round(days / 30)} mo"


# ---------------------------------------------------------------- progress storage

@dataclass
class Progress:
    cards: dict[str, dict] = field(default_factory=dict)  # id -> {box, due, seen, last, ts}
    sessions: list[dict] = field(default_factory=list)  # newest first
    log: dict[str, int] = field(default_factory=dict)  # ISO date -> reviews
    topics: list[str] | None = None  # selected practice topics (None = all)
    level: str = "Intern / new grad"

    # -- persistence
    @classmethod
    def from_dict(cls, raw: dict) -> "Progress":
        if not isinstance(raw, dict) or not isinstance(raw.get("cards", {}), dict):
            raise ValueError("Not an Interview Loop progress file")
        return cls(
            cards=raw.get("cards", {}),
            sessions=list(raw.get("sessions", [])),
            log=dict(raw.get("log", {})),
            topics=raw.get("topics"),
            level=raw.get("level", "Intern / new grad"),
        )

    @classmethod
    def load(cls, path: Path = DEFAULT_PROGRESS_PATH) -> "Progress":
        try:
            return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return cls()

    def to_json(self) -> str:
        return json.dumps(self.__dict__, indent=1)

    def save(self, path: Path = DEFAULT_PROGRESS_PATH) -> None:
        path = Path(path)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(self.to_json(), encoding="utf-8")
        tmp.replace(path)  # atomic on the same filesystem

    # -- reviews
    def grade(self, qid: str, grade: int, now: float | None = None) -> None:
        now = time.time() if now is None else now
        card = self.cards.get(qid, {"box": 0, "seen": 0})
        box, days = next_box(card["box"], grade)
        due = now + (AGAIN_DELAY_S if grade == 0 else days * DAY_S)
        self.cards[qid] = {"box": box, "due": due, "seen": card.get("seen", 0) + 1, "last": grade, "ts": now}
        today = date.fromtimestamp(now).isoformat()
        self.log[today] = self.log.get(today, 0) + 1
        for old in sorted(self.log)[:-90]:
            del self.log[old]

    def queue(self, bank: list[Question], topics: list[str], now: float | None = None) -> tuple[list[Question], list[Question]]:
        """(due cards oldest-due first, never-seen cards) within the selected topics."""
        now = time.time() if now is None else now
        pool = [q for q in bank if q.topic in topics]
        due = sorted((q for q in pool if q.id in self.cards and self.cards[q.id]["due"] <= now),
                     key=lambda q: self.cards[q.id]["due"])
        fresh = [q for q in pool if q.id not in self.cards]
        return due, fresh

    def pick_next(self, bank: list[Question], topics: list[str], skip: str | None = None,
                  rng: random.Random | None = None) -> Question | None:
        due, fresh = self.queue(bank, topics)
        due = [q for q in due if q.id != skip]
        if due:
            return due[0]
        fresh = [q for q in fresh if q.id != skip]
        return (rng or random).choice(fresh) if fresh else None

    def status(self, qid: str, now: float | None = None) -> str:
        now = time.time() if now is None else now
        card = self.cards.get(qid)
        if not card:
            return "New card"
        left = card["due"] - now
        return f"Box {card['box']} · " + (f"due in {fmt_interval(max(1, round(left / DAY_S)))}" if left > 0 else "due now")

    def streak(self, today: date | None = None) -> int:
        day = today or date.today()
        if not self.log.get(day.isoformat()):
            day -= timedelta(days=1)
        n = 0
        while self.log.get(day.isoformat()):
            n += 1
            day -= timedelta(days=1)
        return n

    def add_session(self, entry: dict) -> None:
        self.sessions.insert(0, entry)
        del self.sessions[25:]


# ---------------------------------------------------------------- Claude: output schemas

class Feedback(BaseModel):
    score: int = Field(description="1-5. 5 = strong-hire answer, 3 = acceptable but shallow, 1 = wrong or empty")
    verdict: str = Field(description="One short sentence")
    covered: list[str] = Field(description="Key ideas the candidate got right")
    missing: list[str] = Field(description="Important gaps or mistakes, specific")
    better_answer: str = Field(description="A concise 3-5 sentence answer as you would say it in the interview")
    follow_up: str = Field(description="The follow-up question an interviewer would most likely ask next")


class Dimension(BaseModel):
    name: str
    score: int = Field(description="1-5")
    note: str


class QuestionScore(BaseModel):
    question: str = Field(description="Short paraphrase of the question")
    score: int = Field(description="1-5")
    note: str


class Scorecard(BaseModel):
    overall: int = Field(description="1-5")
    hire_signal: Literal["Strong no hire", "No hire", "Lean no hire", "Lean hire", "Hire", "Strong hire"]
    summary: str = Field(description="2-3 sentences")
    dimensions: list[Dimension] = Field(description="Technical accuracy; Depth & tradeoffs; Structure & problem solving; Communication")
    per_question: list[QuestionScore]
    strengths: list[str]
    improve: list[str] = Field(description="Specific, actionable")
    study_next: list[str] = Field(description="Concrete topics to review")


class ClaudeError(Exception):
    """A failure with a message that is safe to show the user."""


def clamp5(v: int) -> int:
    return max(1, min(5, int(v)))


# ---------------------------------------------------------------- Claude: client and calls

def make_client(api_key: str | None = None) -> anthropic.Anthropic:
    # With no key, the SDK falls back to ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()


def friendly_error(e: Exception) -> ClaudeError:
    if isinstance(e, ClaudeError):
        return e
    if isinstance(e, anthropic.AuthenticationError):
        return ClaudeError("Your Anthropic API key was rejected. Check it in the sidebar.")
    if isinstance(e, anthropic.PermissionDeniedError):
        return ClaudeError("Your API key doesn't have access to this model.")
    if isinstance(e, anthropic.NotFoundError):
        return ClaudeError(f"Model '{MODEL}' wasn't found. Set INTERVIEW_LOOP_MODEL to a model your account can use.")
    if isinstance(e, anthropic.RateLimitError):
        return ClaudeError("Rate limited by the API. Wait a minute and try again.")
    if isinstance(e, anthropic.BadRequestError):
        return ClaudeError(f"The API rejected the request: {e.message}")
    if isinstance(e, anthropic.APIStatusError):
        return ClaudeError(f"The API returned an error ({e.status_code}). Try again shortly.")
    if isinstance(e, anthropic.APIConnectionError):
        return ClaudeError("Couldn't reach the Anthropic API. Check your internet connection.")
    if isinstance(e, TypeError) and "api_key" in str(e).lower():
        return ClaudeError("No Anthropic API key found. Add one in the sidebar or set ANTHROPIC_API_KEY.")
    return ClaudeError(f"Something went wrong: {e}")


def _common(effort: str) -> dict:
    return {
        "model": MODEL,
        "betas": [FALLBACK_BETA],
        "fallbacks": "default",  # if the model declines, the API retries on a fallback model
        "output_config": {"effort": effort},
    }


def grade_answer(client: anthropic.Anthropic, q: Question, topic_name: str, answer: str, level: str) -> Feedback:
    prompt = f"""You are a senior interviewer for data science and machine learning roles, grading one answer from a candidate targeting a {level} role.

Topic: {topic_name}
Question: {q.question}

Reference key points (the answer need not match the wording, but should cover the substance):
{chr(10).join("- " + k for k in q.key_points)}
{("Reference solution:" + chr(10) + q.code + chr(10)) if q.code else ""}
Candidate's answer:
<answer>
{answer.strip()}
</answer>

Grade like a real hiring-bar interviewer: credit correct ideas expressed differently, and penalize errors and hand-waving."""
    try:
        resp = client.beta.messages.parse(
            max_tokens=16000,
            messages=[{"role": "user", "content": prompt}],
            output_format=Feedback,
            **_common("medium"),
        )
    except Exception as e:  # noqa: BLE001 - converted to a user-facing message
        raise friendly_error(e) from e
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise ClaudeError("Claude couldn't grade that answer. Try rephrasing it.")
    return resp.parsed_output


STYLES = {"natural": "Natural conversation", "structured": "Structured questions"}


def interviewer_brief(role: str, round_key: str, level: str, n: int, jd: str, bank: list[Question],
                      rng: random.Random | None = None, style: str = "structured") -> str:
    name, topics = ROUNDS[round_key]
    pool = [q for q in bank if q.topic in topics]
    (rng or random).shuffle(pool)
    jd_block = f'\nThe candidate gave this job description or focus. Tailor questions to it:\n<job>\n{jd[:4000]}\n</job>\n' if jd.strip() else ""
    if style == "natural":
        return f"""You are role-playing a realistic interviewer for a {role} position at the {level} level. This is a {name.lower()} round, run as a natural conversation and pitched to that level.

How to run the interview:
- Open like a real person would: greet the candidate, give yourself a first name, say in a sentence what the chat will cover, then ask them to introduce themselves. Ask nothing else in that first message.
- Listen, and let their answers steer you. Build your next question from something specific they just said: a project, tool, number, decision, or claim. Refer to it in their own words.
- Dig in the way a curious interviewer does: why they chose that approach, what went wrong, how they measured it, what they would change, what their own part was. Do this for strong answers too, not only weak ones.
- Spend the first few exchanges on their background, then move naturally into the technical side of this round. Where you can, frame technical questions around the work they described, instead of asking for textbook definitions.
- Cover about {n} different topics in total, with as many follow-ups on each as the conversation deserves, usually one to three. Use the topic ideas below only as inspiration, and change topic with a natural bridge, not a label. Never number the questions.
- Ask exactly ONE question per message. Keep messages short and spoken in tone. React briefly and naturally to what they said before asking.
- Never invent details about the candidate. If something is unclear or doesn't add up, ask about it.
- If they ask you something, answer it in character with reasonable specifics you invent, then carry on.
- Do not teach, grade, hint, or reveal answers during the interview. If they don't know something, be gracious and move on.
- For SQL or coding questions, state the table schema or input precisely; the candidate writes code as plain text.
- When you've covered enough, ask what questions they have for you. Answer them, then thank the candidate and tell them to press "End & score" for feedback. Ask nothing further.
{jd_block}
Topic ideas:
{chr(10).join("- " + q.question for q in pool[:10])}"""
    return f"""You are role-playing a realistic interviewer for a {role} position at the {level} level. This is a {name.lower()} round.

How to run the interview:
- Open with one or two sentences of greeting and the format, then ask your first question.
- Ask exactly ONE question per message. Keep messages short and spoken in tone, like a real interviewer.
- Ask {n} main questions in total, pitched to the level. Label each like "Question 2 of {n}:". You may adapt questions from the pool below or ask your own realistic ones; prefer realistic scenarios over textbook definitions for mid-level and above.
- After each answer, either ask a probing follow-up (when the answer is vague, incorrect, or skips tradeoffs or edge cases) or move on. At most two follow-ups per main question.
- Do not teach, grade, hint, or reveal answers during the interview. Brief neutral acknowledgements are fine.
- For SQL or coding questions, state the table schema or input precisely; the candidate writes code as plain text.
- For case and system design questions, let the candidate drive. Answer clarifying questions with reasonable specifics you invent.
- If the candidate says they don't know, acknowledge it and move on.
- After the final question and its follow-ups, thank the candidate and tell them to press "End & score" for feedback. Ask nothing further.
{jd_block}
Question pool:
{chr(10).join("- " + q.question for q in pool[:10])}"""


def stream_interviewer(client: anthropic.Anthropic, system: str, turns: list[dict]) -> Iterator[str]:
    """Yield the interviewer's next message as it streams. Raises ClaudeError on failure."""
    try:
        with client.beta.messages.stream(
            max_tokens=4000,
            system=system,
            messages=turns,
            **_common("low"),
        ) as stream:
            yield from stream.text_stream
            final = stream.get_final_message()
    except Exception as e:  # noqa: BLE001
        raise friendly_error(e) from e
    if final.stop_reason == "refusal":
        raise ClaudeError("The interviewer couldn't continue from that message. Try rephrasing your answer.")


def score_interview(client: anthropic.Anthropic, role: str, round_key: str, level: str, turns: list[dict]) -> Scorecard:
    transcript = "\n\n".join(
        ("INTERVIEWER: " if t["role"] == "assistant" else "CANDIDATE: ") + t["content"] for t in turns
    )
    prompt = f"""You are a hiring committee member reviewing a mock interview for a {role} role at the {level} level ({ROUNDS[round_key][0].lower()} round). Evaluate the CANDIDATE only, honestly and specifically, as a real interviewer would. If the interview was a free conversation, treat each topic discussed as a question, and include how well they introduced themselves.

<transcript>
{transcript}
</transcript>"""
    try:
        resp = client.beta.messages.parse(
            max_tokens=16000,
            messages=[{"role": "user", "content": prompt}],
            output_format=Scorecard,
            **_common("medium"),
        )
    except Exception as e:  # noqa: BLE001
        raise friendly_error(e) from e
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise ClaudeError("Claude couldn't score this interview.")
    return resp.parsed_output
