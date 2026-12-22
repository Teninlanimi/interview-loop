# Interview Loop

A practice app for data science and machine learning interviews. It comes in two versions built on the same question bank:

- **Python / Streamlit app** (`app.py`), which runs on your machine and calls the Claude API with your own key.
- **Single-page HTML version** (`interview-loop.html`), live at https://interview-loop-two.vercel.app

## Features

- **Practice cards.** 91 questions across 8 topics: Stats & Probability, ML Theory, Deep Learning & LLMs, SQL, Python & Coding, Product & Experiments, ML System Design, and Behavioral. Each card has key points, and SQL/Python cards have reference code.
- **Spaced repetition.** Grade each card Again / Hard / Good / Easy. Cards you miss come back sooner, using a Leitner box schedule (10 min → 1, 3, 7, 14, 30, 60 days).
- **Claude feedback.** Get a 1-5 score on your written answer, plus what you covered, what you missed, a stronger answer, and a likely follow-up question.
- **AI mock interviewer.** Choose a role, round type, level, and length, and optionally paste a job description. In a natural conversation, Claude asks you to introduce yourself and follows up on what you say; structured mode asks a set number of numbered questions. At the end it writes a scorecard with a hire signal, area scores, per-question notes, and topics to study next.
- **Progress.** See mastery by topic, your practice streak, and your mock interview history.
- **Question bank.** Search and browse every question and answer.

## Running the Python app

Requires Python 3.10+.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

It opens at http://localhost:8501.

**API key.** Card practice works without a key. Claude feedback and mock interviews need an Anthropic API key from [console.anthropic.com](https://console.anthropic.com). API usage is billed per token, separately from a Claude.ai subscription. You can provide the key in any of these ways:

- paste it into the sidebar (kept only for that browser session),
- set the `ANTHROPIC_API_KEY` environment variable, or
- create `.streamlit/secrets.toml` containing `ANTHROPIC_API_KEY = "sk-ant-..."` (already in `.gitignore`).

**Settings (environment variables)**

| Variable | Default | Purpose |
|---|---|---|
| `INTERVIEW_LOOP_MODEL` | `claude-opus-5-5` | Claude model used for grading and interviews |
| `INTERVIEW_LOOP_DATA` | `progress.json` next to `app.py` | Where progress is saved |
| `INTERVIEW_LOOP_PROGRESS` | `file` | `session` keeps progress per browser session instead of in a file (for public hosting) |

Requests turn on the API's server-side refusal fallback (`fallbacks: "default"`), so if the main model declines a request, the API retries it on a fallback model.

**Tests**

```powershell
pip install pytest
pytest -q
```

`tests/test_core.py` covers the review schedule, saving, and the question bank. `tests/test_app.py` runs the Streamlit app headlessly with `AppTest`. No API calls are made.

## Project layout

| File | What it is |
|---|---|
| `app.py` | Streamlit UI: practice, mock interview, progress, question bank |
| `core.py` | Logic with no Streamlit dependency: question loading, Leitner schedule, progress storage, Claude prompts and calls (Pydantic structured outputs, streaming) |
| `questions.json` | The question bank |
| `interview-loop.html` | The standalone single-page version |
| `tests/` | pytest suite |

## Editing questions

Add questions to `questions.json`:

```json
{"id": "stats-16", "topic": "stats", "difficulty": 2, "question": "…", "key_points": ["…", "…"], "code": "optional snippet"}
```

`topic` is one of `stats`, `ml`, `dl`, `sql`, `py`, `product`, `sysd`, `behav`, and `difficulty` is 1-3. Give every question a unique `id`, because saved progress is keyed by it.

The HTML version keeps its own copy of the questions in the `RAW` array inside `interview-loop.html`, where IDs come from each card's position within its topic. Add new questions there at the end of their topic group.

## Hosting

To host the Python app on [Streamlit Community Cloud](https://share.streamlit.io), deploy this repo with `app.py` as the main file. Then add the following under the app's **Settings → Secrets**:

```toml
INTERVIEW_LOOP_PROGRESS = "session"   # each visitor keeps their own progress in their browser session
# ANTHROPIC_API_KEY = "sk-ant-..."    # optional: if set, every visitor's Claude usage is billed to you
```

In `session` mode, progress is never written to the server, so visitors don't share or overwrite each other's progress. Visitors can download a backup from the **Progress** page and restore it later. If you leave `ANTHROPIC_API_KEY` out, visitors paste their own key in the sidebar.

For persistent, multi-user progress on a hosted app, move storage to a database.

### HTML version on Vercel

`vercel.json` deploys the HTML version as a static site: `node scripts/build-web.mjs` writes `site/index.html` (adding the doctype and viewport tag that claude.ai normally supplies), and nothing is installed. Import this repo at [vercel.com/new](https://vercel.com/new) and keep the defaults. Every push to `main` then redeploys.

Card practice, spaced repetition, progress and the question bank work for everyone, with progress saved in the visitor's browser. Dictation only works on claude.ai.

Answer feedback and mock interviews need the visitor's own Anthropic API key, entered on the **Mock interview** page. The key is kept in their browser (for that tab only, unless they tick "Remember") and is sent only to Anthropic, using the official SDK loaded from jsDelivr at a pinned version. Usage is billed to the visitor's API account. Never put a key in `interview-loop.html`: the page's source is public. On claude.ai the key box is hidden and the page uses the viewer's Claude account instead.
