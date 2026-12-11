"""Engagement step: read every public Doubt Clear upload and its viewer comments.

Free YouTube Data API v3 with the same key as stats.py (read-only, ~1 quota unit per video).
Writes analysis/comments.md (per-video views/likes/comments + every comment thread with replies,
newest videos first) and analysis/comments.json (same data, for scripts). Writes only inside analysis/.
Posting replies is NOT done here: the OAuth token is read-only; replies go through YouTube Studio.
"""
import json, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "analysis"
IST = timezone(timedelta(hours=5, minutes=30))
KEY = os.environ.get("YOUTUBE_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""
CHANNEL = "UCnr4ef3wsderFvW-CKri3ZQ"  # @doubtclearyt
API = "https://www.googleapis.com/youtube/v3/"


def get(path, **params):
    r = requests.get(API + path, params={**params, "key": KEY}, timeout=60)
    return r.status_code, r.json()


def ist(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(IST).strftime("%Y-%m-%d %H:%M")


uploads = "UU" + CHANNEL[2:]
ids, token = [], None
while True:
    code, j = get("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50, **({"pageToken": token} if token else {}))
    if code != 200:
        sys.exit(f"playlistItems {code}: {json.dumps(j)[:300]}")
    ids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
    token = j.get("nextPageToken")
    if not token:
        break

videos = []
for i in range(0, len(ids), 50):
    code, j = get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
    videos += j.get("items", [])
videos.sort(key=lambda v: v["snippet"]["publishedAt"], reverse=True)

out = []
for v in videos:
    s = v.get("statistics", {})
    rec = {"id": v["id"], "title": v["snippet"]["title"], "published_ist": ist(v["snippet"]["publishedAt"]),
           "duration": v["contentDetails"]["duration"], "views": int(s.get("viewCount", 0)),
           "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0)), "threads": []}
    if rec["comments"]:
        token = None
        while True:
            code, j = get("commentThreads", part="snippet,replies", videoId=v["id"], maxResults=100,
                          order="time", textFormat="plainText", **({"pageToken": token} if token else {}))
            if code != 200:
                rec["error"] = f"{code}: {j.get('error', {}).get('message', '')}"
                break
            for t in j.get("items", []):
                top = t["snippet"]["topLevelComment"]
                c = top["snippet"]
                rec["threads"].append({
                    "id": top["id"], "author": c.get("authorDisplayName", ""),
                    "is_channel": c.get("authorChannelId", {}).get("value") == CHANNEL,
                    "text": c.get("textDisplay", ""), "likes": c.get("likeCount", 0), "at": ist(c["publishedAt"]),
                    "reply_count": t["snippet"].get("totalReplyCount", 0),
                    "replies": [{"author": r["snippet"].get("authorDisplayName", ""),
                                 "is_channel": r["snippet"].get("authorChannelId", {}).get("value") == CHANNEL,
                                 "text": r["snippet"].get("textDisplay", ""), "at": ist(r["snippet"]["publishedAt"])}
                                for r in t.get("replies", {}).get("comments", [])]})
            token = j.get("nextPageToken")
            if not token:
                break
    out.append(rec)

(A / "comments.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

now = datetime.now(IST).strftime("%d %b %Y %H:%M IST")
tv = sum(r["views"] for r in out); tl = sum(r["likes"] for r in out); tc = sum(r["comments"] for r in out)
lines = [f"# Doubt Clear comments and engagement", "",
         f"Updated {now} from the YouTube Data API. {len(out)} public uploads, {tv:,} views, {tl:,} likes, {tc:,} comments.", "",
         "| Posted (IST) | Video | Views | Likes | Comments | Like % |", "|---|---|---|---|---|---|"]
for r in out:
    pct = f"{100 * r['likes'] / r['views']:.1f}" if r["views"] else "-"
    lines.append(f"| {r['published_ist']} | [{r['title']}](https://youtu.be/{r['id']}) | {r['views']} | {r['likes']} | {r['comments']} | {pct} |")
lines += ["", "## Comment threads", ""]
for r in out:
    if not r["threads"] and not r.get("error"):
        continue
    lines.append(f"### {r['title']} ({r['published_ist']}, https://youtu.be/{r['id']})")
    if r.get("error"):
        lines.append(f"- (could not read: {r['error']})")
    for t in r["threads"]:
        who = "CHANNEL" if t["is_channel"] else t["author"]
        lines.append(f"- [{t['at']}] **{who}** ({t['likes']} likes, {t['reply_count']} replies, id {t['id']}): {t['text']}")
        for rp in t["replies"]:
            lines.append(f"  - [{rp['at']}] **{'CHANNEL' if rp['is_channel'] else rp['author']}**: {rp['text']}")
    lines.append("")
(A / "comments.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{len(out)} uploads, {tc} comments")
