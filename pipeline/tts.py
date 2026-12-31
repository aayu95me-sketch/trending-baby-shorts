"""Voice one script with Gemini TTS (free tier), voice Charon (Ayush 27 Nov: Charon for all content; was Orus). Usage: STYLE="..." python pipeline/tts.py <name>  (needs GEMINI_API_KEY in the environment; writes studio/public/<name>/voice_raw.wav)."""
import base64, json, os, re, subprocess, sys, requests
PY = ".venv/bin/python" if os.path.exists(".venv/bin/python") else sys.executable
name = sys.argv[1]; d = f"studio/public/{name}"
text = subprocess.run([PY, "pipeline/align.py", name, "tts-text"], capture_output=True, text=True).stdout.strip()
# tts.txt (optional): the same words in Devanagari. Puck reads Roman Hinglish with an American accent; Devanagari gives a native Indian accent (Ayush, 3 Nov).
if os.path.exists(f"{d}/tts.txt"):
    text = open(f"{d}/tts.txt", encoding="utf-8").read().strip()
ACCENT = ("Accent: a young Indian from Delhi speaking everyday Hinglish, with a natural Indian accent all the way through, including English words "
          "and numbers (say them the way Indians say them). Never an American or British accent. Read the transcript word for word: add, drop or change nothing. "
          "All money is Indian rupees.")
# lang.txt = "en": US channel Settle The Debate (30 Dec), American English instead of Hinglish.
EN = os.path.exists(f"{d}/lang.txt") and open(f"{d}/lang.txt").read().strip() == "en"
if EN:
    ACCENT = ("Accent: a young American, natural General American accent all the way through. "
              "Read the transcript word for word: add, drop or change nothing. All money is US dollars.")
# style.txt (optional, per reel): director's notes for this reel only, e.g. hyped cricket commentary (council, 26 Nov).
STYLE_FILE = open(f"{d}/style.txt", encoding="utf-8").read().strip() if os.path.exists(f"{d}/style.txt") else ""
style = ACCENT + " " + (os.environ.get("STYLE") or STYLE_FILE or ("Fast, young, witty Delhi explainer, Hinglish, real emotion, never a newsreader. Vary pace and pitch. "
         "Short pauses at '...'. Serious on facts, playful on jokes. Never sound like a newsreader or a dictation."))
prompt = f"### DIRECTOR'S NOTES\n{style}\n\n### TRANSCRIPT (speak only this, do not read the notes)\n{text}"
body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": os.environ.get("TTS_VOICE") or "Charon"}}}}}
# Each free Gemini TTS model has its own daily quota, so when the first one is used up try the other TTS models (all speak Puck).
key = os.environ["GEMINI_API_KEY"]
first = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
try:
    listed = [m["name"].split("/")[-1] for m in requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": key}, timeout=60).json().get("models", []) if "tts" in m["name"]]
except Exception:
    listed = []
models = [first] + [m for m in sorted(listed, reverse=True) if m != first]
# Length guard (18 Dec): gemini-3.8-flash-tts started reading the director's notes aloud before the script (15 Dec King, every take on 18 Dec),
# which shows up as a take far longer than the words need. A normal take runs ~2.7 words/s; reject takes over 1.3x that + 2 s.
# A too-long take gets one more try on the same model, then the next TTS model (2.5-flash-preview-tts gave a clean take on 18 Dec). Keep the shortest.
# 31 Dec (Ayush: "no emotions, feels like someone is reading the script"): the old limit words/2.7*1.1+1 forced ~2.45+ words/s and threw away
# slow, emotional takes. Unhurried telling runs ~2.0-2.2 words/s; a notes-read-aloud preamble still adds 10+ s, so words/2.0+3 still catches it.
# Inline Gemini tags like <long pause> <sigh> <gasp> <breath> (angle brackets, English) are allowed in tts.txt and are not counted as words.
words = len(re.sub(r"<[^>]+>", " ", text).split()); pauses = len(re.findall(r"<(?:long pause|short pause|sigh|sighs|breath|gasp)>", text))
limit = words / 2.0 + 3 + 0.5 * pauses
best = None; tries = 0
for model in models:
    for attempt in range(2):
        if tries >= 8:
            break
        tries += 1
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=180)
        print(model, r.status_code)
        if r.status_code != 200:
            print(r.text[:300]); break
        pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        secs = len(pcm) / 48000
        print(f"take {tries} ({model}): {secs:.1f} s for {words} words (limit {limit:.1f} s)")
        if best is None or len(pcm) < len(best):
            best = pcm
        if secs <= limit:
            break
        print("::warning::take too long (notes read aloud or slow)")
    if best is not None and len(best) / 48000 <= limit:
        break
if best is not None and len(best) / 48000 > limit:
    print(f"::error::every take was too long (shortest {len(best) / 48000:.1f} s); the voice probably reads the notes aloud")
    sys.exit(1)
if best is None:
    sys.exit(1)
pcm = best
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-", f"{d}/voice_raw.wav"], input=pcm, check=True)
print("ok", len(pcm) / 48000, "s")
