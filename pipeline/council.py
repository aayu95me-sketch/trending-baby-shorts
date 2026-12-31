"""Reel council (Ayush, 9 Nov 2026): every reel is judged in 4 parts, 1 script, 2 voice, 3 visuals, 4 the whole reel,
by Claude (leader) + Gemini (watches and hears the reel) + gpt-oss on Groq (reads script, scenes and the spoken transcript).
They debate the reel's chance of going viral and agree on ONE version. Free tiers only.

Usage: python pipeline/council.py <folder>       (folder under studio/public; files go to council/<folder>/)
Needs:  council/<folder>/reel.mp4      360p copy of the render (the workflow makes it from branch render-<folder>)
        council/<folder>/claude-brief.md   Claude's round 0: own scores + proposed fixes, written before seeing any reply
Rounds: 1 blind (each scores alone) -> 2 rebuttal (each reads the others + Claude) -> 3 only if claude-final.md exists
        (Claude's proposed final version; each answers AGREE/DISAGREE with a final score). Raw replies saved unedited.
"""
import base64, json, os, sys, time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
NAME = sys.argv[1]
src = ROOT / "studio" / "public" / NAME
d = ROOT / "council" / NAME
GK, QK = os.environ.get("GEMINI_API_KEY", ""), os.environ.get("GROQ_API_KEY", "")
stamp = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
read = lambda p: p.read_text(encoding="utf-8") if p.exists() else "(missing)"

tl = json.loads(read(src / "timeline.json")) if (src / "timeline.json").exists() else {}
spoken = " ".join(f"{w['start']:.1f}:{w['w']}" for w in tl.get("words", [])) or "(no timeline)"
PACK = f"""REEL: {NAME}
TOPIC AND LABELS: {read(src / 'labels.json')}
SCRIPT ([shown|spoken] pairs, @cue = scene change):
{read(src / 'script.txt')}
VOICE TEXT SENT TO TTS (Devanagari, Gemini TTS voice Charon):
{read(src / 'tts.txt')}
SCENES (what is on screen per beat):
{read(src / 'scenes.json')}
SPOKEN WORDS WITH START TIMES (Whisper on the final voice), total {tl.get('total', '?')} s:
{spoken}
SOURCES:
{read(src / 'sources.txt')}
VIEWER-MOMENT CARD (who, the doubt, second-1 feeling, the ONE ask line, swipe risk):
{read(src / 'viewer.md')}"""

US = "settle" in read(src / "labels.json").lower() or NAME.startswith("us-")
GOAL = ('GOAL (restate it first): "Grow Settle The Debate (YouTube Shorts, US viewers, English) into a brand: views, retention, subscribers."' if US else
        'GOAL (restate it first): "Grow Doubt Clear (YouTube Shorts + Facebook Reels, India, Hinglish) into a brand: views, retention, subscribers."')
CONCEPT = ("CONCEPT: for each Google Trends topic, answer the doubt people have about it (the truth, the logic, the purpose or the solution) "
           "so viewers get confirmation they can use. The answer must be TRUE and sourced even when the crowd believes otherwise; allegations stay allegations.")
RULES = ("RULES: Rs 0 spend (free tools only). Faceless, AI voice labelled. Trend topics die in about a day, so fixes must be doable the same evening. "
         "Do not invent numbers, view counts or algorithm facts; write 'verify' when unsure. Be blunt, flattery is useless.")
PARTS = """Judge 4 parts, each 0-10 (10 = best possible for going viral) with the probability (rough %) that THIS part helps the reel get
5x a typical new-channel view count, and the single highest-impact fix:
1 SCRIPT (hook in the first 1.5 s, the doubt, the truth/reveal, pace, one idea per line, ending/CTA, accuracy). Also score the
  viewer-moment card 0-10 (does the reel make THAT viewer feel THAT feeling and do THAT one action?). Playbook rules: high-arousal hook,
  loss in the hook and gain in the payoff, one specific gap answered in the middle (never in second 1), make the sharer look right
  ("send this to the friend who said X"), surprise early with no flat middle, one ask only, no branding early.
2 VOICE (Indian accent for Doubt Clear, natural American English for Settle The Debate; acting not reading, energy, clarity, numbers and names said right, speed)
3 VISUALS (Ayush, 9 Nov: realistic visuals OF THE TOPIC that sync with each line, no generic stock; effects must be eye-pleasing.
  Judge: does every line show the real person/place/thing being said, frame 1 scroll-stop, smoothness, captions readable, faces not covered by text; NO tag, label or text cut off at the left/right edge of the frame (Ayush 9 Dec: tags were clipped at the left edge; name the second if you see one); no word captions (Ayush 10 Nov: removed; beat text sits low so photos stay clean), small photo credits + a beat progress bar at the bottom)
4 WHOLE REEL (would a stranger watch to the end, comment, share, follow?). Give a FIRST-SECOND STOP score 0-10.
5 GROWTH SCORECARD (Ayush, 31 Dec: "we're a brand now, the council can't overlook retention, emotions, story, ending, acquisition").
  Score EACH 0-10, cite the second/line, and give its one fix. The channel's own data is in brackets; use it, don't invent more.
  a ACQUISITION: would the feed show this to strangers? topic lakhs searched in the last 24 h, frame 1 = known face/name + number,
    title/first line names the doubt [47% of viewers swipe at 0 s; under 45% stayed-to-watch = feed stops pushing]
  b HOOK 0-3 s: a person + a moment + stakes told as a scene, not background
  c STORY: HOOK -> TURN (line 2 = answer + "lekin"/"but" opening ONE question) -> BUILD joined by cause words + one human detail
    -> PAYOFF -> VERDICT. Fail if it is a list of facts [story Shorts 77-88% viewed vs number lists ~50%]
  d EMOTION: name the ONE feeling the viewer should end with; does the voice ACT it (pauses, sigh, falling tone) or read it?
    Fail if it sounds like someone reading a script
  e RETENTION: no flat middle, a reason to stay at s 3-9, max 3 spoken numbers, 27-32 s [avg loses 33 pts at s 3-9]
  f ENDING: last spoken line = one verdict sentence answering the doubt; last 2 s on mute show the answer in 4 words max;
    no teaser, no spoken "comment karo" last [Ayush 31 Dec: "I don't see the ending"]
  g ENGAGEMENT: a reason to comment (pinned question that splits opinion) and to share (makes the sharer look right)
  h SUBSCRIBE: why would a stranger follow after this one? series/playlist, related video, promise of the next doubt
  i BRAND + TRUST: sounds like this channel every time, facts sourced, allegations stay allegations, AI voice labelled,
    no reused or mass-produced feel (YouTube inauthentic-content risk)
  j HUMAN TOUCH (Ayush 31 Dec: "be the best human, manual way possible... a signal that there is a human behind"): does it feel
    handmade by a person who cares, or automated? Look for a personal take or opinion, talking to the viewer, real pauses and
    reactions, visuals picked for THIS line (not template filler), small specific details only a person who followed the story
    would add. Fail: template feel, robotic flow, generic stock. Auto-FAIL if the reel claims or implies no AI was used
    (the AI-voice label stays on every upload)
  PASS BARS (playbook gates): script 7+ with zero fact issues and viewer card 8+; visuals 7+; stop score 8+;
  growth: HOOK, STORY, EMOTION, ENDING and HUMAN TOUCH 8+, every other growth factor 7+, none below 6. Say PASS or FAIL per gate and per growth factor."""
FORMAT = """Answer in this exact shape:
## Goal (restated)
## Scores (table: part | score /10 | viral-help % | one-line reason), then viewer card /10 and first-second stop /10, PASS/FAIL per gate
## Growth scorecard (table: factor a-j | score /10 | the second/line it is about | one fix), PASS/FAIL each
## Weakest growth factor and why it caps the reel
## Viral chance of the whole reel as it is: X% (rough guess, say why)
## Fixes (ranked, max 6, each doable tonight for free; say exactly what to change: line, word, scene, timing)
## Viral chance after your fixes: Y%"""


def safe(fn):
    """Run one member's call; a failure is logged and the other member still runs."""
    try:
        return fn()
    except SystemExit as e:
        print("member failed:", e, flush=True)
        return None, None


def save(name, served, text):
    (d / name).write_text(f"<!-- raw reply, unedited. model: {served}; {stamp()} -->\n\n{text.strip()}\n", encoding="utf-8")


def gmodels():
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": GK}, timeout=60).json()
    names = [m["name"].split("/")[-1] for m in r.get("models", []) if "flash" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
    pref = [n for n in ("gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite") if n in names]
    return pref + [n for n in sorted(names, reverse=True) if n not in pref][:3]


def gemini(parts):
    last = ""
    for model in gmodels():
        for attempt in range(3):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": GK},
                                  json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.4}}, timeout=600)
            except requests.RequestException as e:
                last = f"{model} {e}"; print(last, flush=True); time.sleep(15 * (attempt + 1)); continue
            if r.status_code == 200:
                ps = r.json()["candidates"][0]["content"]["parts"]
                return model, "".join(p.get("text", "") for p in ps if not p.get("thought"))
            last = f"{model} {r.status_code} {r.text[:200]}"; print(last, flush=True); time.sleep(15 * (attempt + 1))
    raise SystemExit("gemini failed: " + last)


def groq(text):
    last = ""
    for model in ("openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b"):
        for attempt in range(3):
            try:
                r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + QK},
                                  json={"model": model, "temperature": 0.4, "max_completion_tokens": 3500, "messages": [{"role": "user", "content": text}]}, timeout=300)
            except requests.RequestException as e:
                last = f"{model} {e}"; print(last, flush=True); time.sleep(20 * (attempt + 1)); continue
            if r.status_code == 200:
                return model, r.json()["choices"][0]["message"]["content"]
            if r.status_code in (400, 404):
                break
            last = f"{model} {r.status_code} {r.text[:200]}"; print(last, flush=True); time.sleep(20 * (attempt + 1))
    raise SystemExit("groq failed: " + last)


BASE = f"You are an independent member of a 3-AI content council (Claude leads; Gemini and gpt-oss are members).\n{GOAL}\n{CONCEPT}\n{RULES}\n\n{PACK}\n\n{PARTS}\n\n{FORMAT}"
video = d / "reel.mp4"

f = d / "round1-gemini.md"
if not f.exists():
    parts = [{"text": "--- THE REEL (watch and listen) ---"}, {"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(video.read_bytes()).decode()}}] if video.exists() else []
    parts.append({"text": BASE + "\n\nYou watched and heard the reel above. Listen closely to the accent, the numbers, names and currency words. "
                  "Score alone; you have not seen anyone else's scores. Under 900 words."})
    served, text = safe(lambda: gemini(parts))
    if text: save(f.name, served, text); print("gemini r1", served, flush=True)

f = d / "round1-gptoss.md"
if not f.exists():
    served, text = safe(lambda: groq(BASE + "\n\nYou cannot watch the video; judge voice from the transcript and timing, visuals from the scene list. "
                        "Score alone; you have not seen anyone else's scores. Under 800 words."))
    if text: save(f.name, served, text); print("gptoss r1", served, flush=True)

g1, o1, c0 = read(d / "round1-gemini.md"), read(d / "round1-gptoss.md"), read(d / "claude-brief.md")
R2 = (f"{GOAL}\n{CONCEPT}\n{RULES}\n\n{PACK}\n\n{PARTS}\n\nRound 2 (rebuttal). Below are the other member's round 1 and Claude's brief (written before seeing any reply). "
      "Under 500 words: ## Where they are right ## Where they are wrong (cite the reel) ## Your FINAL scores (table: part | score | viral-help %; say what you changed) "
      "## Your FINAL growth scorecard (factor a-j | score; say what you changed) "
      "## The ONE version you back: the ranked fixes (max 5, the weakest growth factor first) ## Final viral chance after fixes: Y%\n\nCLAUDE'S BRIEF:\n" + c0)
f = d / "round2-gemini.md"
if not f.exists():
    served, text = gemini([{"text": R2 + "\n\nYOUR ROUND 1:\n" + g1 + "\n\nGPT-OSS ROUND 1:\n" + o1}]); save(f.name, served, text); print("gemini r2", served, flush=True)
f = d / "round2-gptoss.md"
if not f.exists():
    served, text = groq(R2 + "\n\nYOUR ROUND 1:\n" + o1 + "\n\nGEMINI ROUND 1:\n" + g1); save(f.name, served, text); print("gptoss r2", served, flush=True)

fin = d / "claude-final.md"
if fin.exists():
    both = "GEMINI ROUND 2:\n" + read(d / "round2-gemini.md") + "\n\nGPT-OSS ROUND 2:\n" + read(d / "round2-gptoss.md")
    q = (f"{GOAL}\n{CONCEPT}\n{RULES}\n\n{PARTS}\n\nRound 3 (agreement). Claude, the leader, read both round-2 replies and proposes the ONE final version below. "
         f"Under 300 words: AGREE or DISAGREE per point with why, anything critical still missing, then FINAL score /10 for each of the 4 parts and each growth factor a-j (PASS/FAIL) "
         f"and the final viral chance %.\n\n{both}\n\nCLAUDE'S PROPOSED FINAL VERSION:\n" + read(fin))
    for name, fn in (("round3-gemini.md", lambda: gemini([{"text": q}])), ("round3-gptoss.md", lambda: groq(q))):
        if not (d / name).exists():
            served, text = fn(); save(name, served, text); print(name, served, flush=True)
