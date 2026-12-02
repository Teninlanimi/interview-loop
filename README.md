# Interview Loop

A single-page practice app for data science and machine learning interviews.

**Live version (claude.ai):** https://claude.ai/artifact/QkQUbazfehk4L8ym4P4YnQ

## Features

- **Practice cards.** 90 questions across 8 topics: Stats & Probability, ML Theory, Deep Learning & LLMs, SQL, Python & Coding, Product & Experiments, ML System Design, and Behavioral. Each card has key points, and SQL/Python cards have reference code.
- **Spaced repetition.** Grade each card Again / Hard / Good / Easy. Cards you miss come back sooner, using a Leitner box schedule (10 min → 1, 3, 7, 14, 30, 60 days).
- **Claude feedback.** Get a 1-5 score on your written answer, plus what you covered, what you missed, a stronger answer, and a likely follow-up question.
- **AI mock interviewer.** Choose a role, round type, level, and number of questions, and optionally paste a job description. Claude asks one question at a time with follow-ups, then writes a scorecard with a hire signal, area scores, per-question notes, and topics to study next.
- **Progress.** See mastery by topic, your practice streak, and your mock interview history.
- **Question bank.** Search and browse every question and answer.

## Running it

Open `interview-loop.html` in a browser. It is one self-contained file, with nothing to build.

Claude feedback, the mock interviewer, dictation, and saving progress to your account only work inside claude.ai (the live link above), because they use the claude.ai artifact runtime (`window.claude`). Opened on its own, the page still runs card practice and the question bank, and saves progress in that browser's localStorage.

## Editing questions

Questions are in the `RAW` array near the top of the `<script>` in `interview-loop.html`. Each entry looks like this:

```js
{t: "stats", d: 2, q: "Question text", a: ["key point", "key point"], code: "optional snippet"}
```

`t` is a topic key (`stats`, `ml`, `dl`, `sql`, `py`, `product`, `sysd`, `behav`) and `d` is difficulty, 1-3. Card IDs come from each card's position within its topic, so add new questions at the end of their topic group. Inserting one in the middle shifts the saved progress of the cards after it.
