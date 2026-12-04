"""Visual layer for the Streamlit app: global animation CSS and small animated HTML pieces.

Everything here is CSS-only (no JavaScript), works in light and dark themes, and turns
itself off for people whose system asks for reduced motion.
"""

from __future__ import annotations

import html

import streamlit as st

ACCENT = "#4f6bff"

CSS = """
<style>
:root{
  --il-accent:#4f6bff; --il-accent-2:#22b8cf; --il-good:#2fb67c; --il-warn:#f0a020; --il-bad:#ef5b5b;
  --il-track:rgba(128,128,140,.22); --il-ease:cubic-bezier(.2,.8,.2,1);
}

/* ---------- keyframes ---------- */
@keyframes il-rise   {from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes il-fade   {from{opacity:0}to{opacity:1}}
@keyframes il-pop    {0%{opacity:0;transform:scale(.7)}70%{opacity:1;transform:scale(1.05)}100%{transform:scale(1)}}
@keyframes il-flip   {from{opacity:0;transform:perspective(1000px) rotateX(-14deg) translateY(-8px)}to{opacity:1;transform:none}}
@keyframes il-slide  {from{opacity:0;transform:translateX(-14px)}to{opacity:1;transform:none}}
@keyframes il-slideR {from{opacity:0;transform:translateX(14px)}to{opacity:1;transform:none}}
@keyframes il-ring   {from{stroke-dashoffset:var(--il-full)}}
@keyframes il-bar    {from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes il-dot    {0%,80%,100%{transform:translateY(0);opacity:.35}40%{transform:translateY(-6px);opacity:1}}
@keyframes il-shine  {0%{background-position:200% 50%}100%{background-position:-200% 50%}}
@keyframes il-grid   {from{background-position:0 0,0 0}to{background-position:28px 28px,28px 28px}}
@keyframes il-flame  {0%,100%{transform:rotate(-6deg) scale(1)}50%{transform:rotate(6deg) scale(1.15)}}
@keyframes il-pulse  {0%{box-shadow:0 0 0 0 rgba(79,107,255,.45)}70%{box-shadow:0 0 0 10px rgba(79,107,255,0)}100%{box-shadow:0 0 0 0 rgba(79,107,255,0)}}
@keyframes il-count  {from{opacity:0;transform:translateY(8px) scale(.8)}to{opacity:1;transform:none}}

/* ---------- page furniture ---------- */
[data-testid="stHeading"]{animation:il-rise .5s var(--il-ease) both}
[data-testid="stCaptionContainer"]{animation:il-fade .6s .1s both}
[data-testid="stSidebar"] [data-testid="stRadio"] label{transition:transform .18s var(--il-ease)}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{transform:translateX(4px)}

/* practice card: replays for every new card because its key changes */
[class*="st-key-card_"]{animation:il-rise .5s var(--il-ease) both}
[class*="st-key-card_"] h3{animation:il-rise .55s .08s var(--il-ease) both}
[class*="st-key-kp_"]{animation:il-flip .5s var(--il-ease) both;transform-origin:top center}
[class*="st-key-kp_"] li{animation:il-slide .4s var(--il-ease) both}
[class*="st-key-kp_"] li:nth-child(1){animation-delay:.10s}
[class*="st-key-kp_"] li:nth-child(2){animation-delay:.18s}
[class*="st-key-kp_"] li:nth-child(3){animation-delay:.26s}
[class*="st-key-kp_"] li:nth-child(4){animation-delay:.34s}
[class*="st-key-kp_"] li:nth-child(5){animation-delay:.42s}
[class*="st-key-fb_"]{animation:il-rise .45s var(--il-ease) both}

/* buttons lift on hover, press down on click */
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{
  transition:transform .16s var(--il-ease),box-shadow .16s var(--il-ease),border-color .16s}
.stButton>button:hover:not(:disabled),.stDownloadButton>button:hover,.stFormSubmitButton>button:hover{
  transform:translateY(-2px);box-shadow:0 8px 18px -10px rgba(79,107,255,.75)}
.stButton>button:active:not(:disabled){transform:translateY(0) scale(.97)}
.stButton>button[kind="primary"]:not(:disabled){animation:il-pulse 2.4s 1s infinite}

/* grade buttons: two-line labels that wrap instead of truncating, colour-coded on hover */
.st-key-grades button{height:auto;min-height:3.4rem;padding-block:6px}
.st-key-grades button *{white-space:normal!important;overflow:visible!important;text-overflow:clip!important;line-height:1.25}
.st-key-grades button p{margin:0}
.st-key-grades [data-testid="stColumn"]{animation:il-rise .4s var(--il-ease) both}
.st-key-grades [data-testid="stColumn"]:nth-child(1){animation-delay:.05s}
.st-key-grades [data-testid="stColumn"]:nth-child(2){animation-delay:.12s}
.st-key-grades [data-testid="stColumn"]:nth-child(3){animation-delay:.19s}
.st-key-grades [data-testid="stColumn"]:nth-child(4){animation-delay:.26s}
.st-key-grades [data-testid="stColumn"]:nth-child(1) button:hover{border-color:var(--il-bad)!important;box-shadow:0 8px 18px -10px var(--il-bad)}
.st-key-grades [data-testid="stColumn"]:nth-child(2) button:hover{border-color:var(--il-warn)!important;box-shadow:0 8px 18px -10px var(--il-warn)}
.st-key-grades [data-testid="stColumn"]:nth-child(3) button:hover{border-color:var(--il-accent)!important}
.st-key-grades [data-testid="stColumn"]:nth-child(4) button:hover{border-color:var(--il-good)!important;box-shadow:0 8px 18px -10px var(--il-good)}

/* interview chat */
[data-testid="stChatMessage"]{animation:il-slide .4s var(--il-ease) both}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){animation-name:il-slideR}
[data-testid="stChatInput"]{animation:il-rise .4s both}

/* progress + bank */
[data-testid="stMetric"]{animation:il-pop .55s var(--il-ease) both}
[data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"]{animation-delay:.07s}
[data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"]{animation-delay:.14s}
[data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"]{animation-delay:.21s}
[data-testid="stColumn"]:nth-child(5) [data-testid="stMetric"]{animation-delay:.28s}
[data-testid="stExpander"]{animation:il-rise .4s var(--il-ease) both;transition:transform .18s var(--il-ease)}
[data-testid="stExpander"]:hover{transform:translateX(3px)}
[class*="st-key-sc_"]{animation:il-rise .55s var(--il-ease) both}

/* ---------- custom pieces ---------- */
.il-brand{font-weight:800;font-size:1.55rem;line-height:1.1;letter-spacing:-.02em;
  background:linear-gradient(90deg,var(--il-accent),var(--il-accent-2),var(--il-accent));background-size:200% auto;
  -webkit-background-clip:text;background-clip:text;color:transparent;animation:il-shine 6s linear infinite}
.il-sub{font-size:.78rem;opacity:.7;letter-spacing:.06em;text-transform:uppercase;margin-top:2px}
.il-streak{display:inline-flex;align-items:center;gap:6px;margin-top:10px;padding:4px 10px;border-radius:999px;
  background:rgba(240,160,32,.14);font-size:.82rem;font-weight:600;animation:il-pop .6s .2s both}
.il-streak .f{display:inline-block;animation:il-flame 1.2s ease-in-out infinite;transform-origin:50% 90%}

.il-hero{position:relative;overflow:hidden;border-radius:16px;padding:22px 24px;margin-bottom:6px;
  background-image:linear-gradient(rgba(79,107,255,.10) 1px,transparent 1px),linear-gradient(90deg,rgba(79,107,255,.10) 1px,transparent 1px);
  background-size:28px 28px;animation:il-grid 8s linear infinite, il-rise .5s var(--il-ease) both;
  border:1px solid rgba(79,107,255,.25)}
.il-hero h1{margin:0;font-size:1.9rem;line-height:1.15;letter-spacing:-.02em}
.il-hero p{margin:6px 0 0;opacity:.75;max-width:60ch}

.il-chips{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 6px}
.il-chip{display:inline-flex;align-items:baseline;gap:6px;padding:5px 12px;border-radius:999px;
  background:var(--il-track);font-size:.85rem;animation:il-pop .45s var(--il-ease) both}
.il-chip b{font-size:1.05rem;font-variant-numeric:tabular-nums;animation:il-count .6s .15s both}
.il-chip.due{background:rgba(239,91,91,.14)} .il-chip.new{background:rgba(79,107,255,.14)}
.il-chip:nth-child(2){animation-delay:.07s} .il-chip:nth-child(3){animation-delay:.14s}

.il-ringwrap{display:flex;align-items:center;gap:16px}
.il-ring{flex:none}
.il-ring circle.bg{stroke:var(--il-track)}
.il-ring circle.fg{stroke-linecap:round;transform:rotate(-90deg);transform-origin:50% 50%;
  animation:il-ring 1.1s .15s var(--il-ease) both}
.il-ring text{font-weight:800;fill:currentColor;animation:il-count .6s .5s both}
.il-ringlabel b{display:block;font-size:1.05rem}
.il-ringlabel span{opacity:.75;font-size:.9rem}

.il-bars{display:grid;gap:12px;margin:6px 0 4px}
.il-bar{display:grid;grid-template-columns:minmax(120px,190px) 1fr 64px;gap:12px;align-items:center;font-size:.9rem;
  animation:il-rise .45s var(--il-ease) both}
.il-track{height:12px;border-radius:6px;background:var(--il-track);overflow:hidden;display:flex}
.il-track i{display:block;height:100%;transform-origin:left;animation:il-bar 1s var(--il-ease) both}
.il-track i.m{background:linear-gradient(90deg,var(--il-accent),var(--il-accent-2))}
.il-track i.s{background:rgba(79,107,255,.35);animation-delay:.25s}
.il-bar .n{text-align:right;font-variant-numeric:tabular-nums;opacity:.75;font-size:.82rem}
@media (max-width:640px){.il-bar{grid-template-columns:1fr 56px}.il-bar .il-track{grid-column:1/-1;grid-row:2}}

.il-typing{display:inline-flex;gap:5px;padding:6px 2px}
.il-typing i{width:8px;height:8px;border-radius:50%;background:var(--il-accent);display:block;animation:il-dot 1.2s infinite}
.il-typing i:nth-child(2){animation-delay:.15s} .il-typing i:nth-child(3){animation-delay:.3s}

@media (prefers-reduced-motion: reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
}
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def _md(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def brand(streak: int) -> None:
    flame = (f'<div class="il-streak"><span class="f">🔥</span>{streak}-day streak</div>' if streak > 0 else "")
    _md(f'<div class="il-brand">Interview Loop</div><div class="il-sub">DS · ML interview practice</div>{flame}')


def hero(title: str, subtitle: str) -> None:
    _md(f'<div class="il-hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>')


def queue_chips(due: int, fresh: int) -> None:
    _md(
        '<div class="il-chips">'
        f'<span class="il-chip due">Due <b>{due}</b></span>'
        f'<span class="il-chip new">New <b>{fresh}</b></span>'
        f'<span class="il-chip">Ready <b>{due + fresh}</b></span>'
        "</div>"
    )


def _score_color(score: int) -> str:
    return "var(--il-good)" if score >= 4 else "var(--il-warn)" if score == 3 else "var(--il-bad)"


def score_ring(score: int, title: str, detail: str = "", size: int = 84) -> None:
    """An SVG ring that sweeps to score/5, with the number popping in."""
    r = size / 2 - 8
    full = 2 * 3.14159 * r
    offset = full * (1 - score / 5)
    _md(
        f'<div class="il-ringwrap">'
        f'<svg class="il-ring" width="{size}" height="{size}" viewBox="0 0 {size} {size}" role="img" aria-label="Score {score} out of 5">'
        f'<circle class="bg" cx="{size/2}" cy="{size/2}" r="{r}" fill="none" stroke-width="8"/>'
        f'<circle class="fg" cx="{size/2}" cy="{size/2}" r="{r}" fill="none" stroke-width="8" '
        f'style="stroke:{_score_color(score)};stroke-dasharray:{full:.1f};stroke-dashoffset:{offset:.1f};--il-full:{full:.1f}"/>'
        f'<text x="50%" y="54%" text-anchor="middle" dominant-baseline="middle" font-size="{size*0.3:.0f}">{score}</text>'
        f"</svg>"
        f'<div class="il-ringlabel"><b>{html.escape(title)}</b><span>{html.escape(detail)}</span></div>'
        f"</div>"
    )


def mastery_bars(rows: list[tuple[str, int, int, int]]) -> None:
    """rows: (topic name, mastered, learning, total). Bars grow in one after another."""
    parts = []
    for i, (name, m, s, total) in enumerate(rows):
        pm, ps = 100 * m / total, 100 * s / total
        parts.append(
            f'<div class="il-bar" style="animation-delay:{i * 0.06:.2f}s">'
            f"<span>{html.escape(name)}</span>"
            f'<div class="il-track" role="img" aria-label="{html.escape(name)}: {m} mastered, {s} learning, of {total}">'
            f'<i class="m" style="width:{pm:.1f}%;animation-delay:{0.15 + i * 0.06:.2f}s"></i>'
            f'<i class="s" style="width:{ps:.1f}%;animation-delay:{0.4 + i * 0.06:.2f}s"></i></div>'
            f'<span class="n">{m}/{total}</span></div>'
        )
    _md('<div class="il-bars">' + "".join(parts) + "</div>")


TYPING = '<div class="il-typing" aria-label="Interviewer is typing"><i></i><i></i><i></i></div>'
