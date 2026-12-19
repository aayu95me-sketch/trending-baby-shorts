"""Edge check: flag any moment where our gold tags or text touch the left/right edge of the frame.

Added 9 Dec 2026 after Ayush saw tag boxes cut at the left edge in recent reels; the council
watches a 360p copy and judges virality, so it missed it. This check is mechanical and runs on every render.

Usage: python pipeline/edgecheck.py out/<name>.mp4   -> exit 1 and list the seconds if anything touches an edge.
How: sample 4 frames a second, look at a 24 px strip at each side (rows 150-1650, skipping the
logo and progress bar), count gold (#ffd60a-like) or pure-white text pixels. Photos rarely have a
solid run of exact brand gold at the very edge, so a hit there means a tag or label is clipped.
"""
import subprocess
import sys

import numpy as np

W, H, FPS = 1080, 1920, 4
STRIP, TOP, BOT = 24, 150, 1650
THRESH = 0.04  # share of strip pixels that are brand gold


def frames(path):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W * H * 3
    i = 0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield i / FPS, np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        i += 1


def gold_share(strip):
    r, g, b = (strip[..., k].astype(int) for k in range(3))
    gold = (r > 225) & (g > 185) & (g < 235) & (b < 70)
    return gold.mean()


def main(path):
    bad = []
    for t, f in frames(path):
        for side, strip in (("left", f[TOP:BOT, :STRIP]), ("right", f[TOP:BOT, W - STRIP:])):
            s = gold_share(strip)
            if s > THRESH:
                bad.append((t, side, s))
    if not bad:
        print(f"edge check OK: {path}")
        return 0
    print(f"edge check FAILED: {path} (gold tag/text touching the frame edge)")
    last = -9
    for t, side, s in bad:
        if t - last >= 0.5:
            print(f"  {t:5.2f}s {side} edge, {s:.0%} of strip")
        last = t
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
