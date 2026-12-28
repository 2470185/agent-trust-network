# ruff: noqa: E501, E701, E702  (one-off video assembly script)
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2]); FR = OUT / "frames"; FR.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080
BG, GREEN, WHITE, GREY = (11, 13, 16), (52, 211, 153), (236, 240, 244), (150, 160, 172)
B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
M = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
S = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
seq = [
 ("TITLE", 5), ("439221", 5), ("8530hr", 6), ("md5u5d", 6), ("2o472w", 7), ("s10tlj", 6), ("fxahlp", 7),
 ("ub74et", 3), ("m5xrvv", 6), ("oa75y4", 7), ("ib8awg", 3), ("5feddx", 7), ("u2ngxg", 7),
 ("v9l0qd", 3), ("81c673", 7), ("vcvqto", 8), ("pgm65i", 3), ("i5qfqq", 8), ("pzsob1", 3),
 ("fklnbh", 6), ("j60cm0", 9), ("qu54rk", 7), ("END", 5)]
files = {p.name: p for p in SRC.glob("mcp-claude-in-chrome-blob-*.jpg")}
def find(key):
    m = [p for n, p in files.items() if key in n]
    assert len(m) == 1, (key, m)
    return m[0]
def card(big, lines):
    img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)
    d.text((120, 330), big, font=B, fill=WHITE)
    for i, s in enumerate(lines):
        d.text((124, 450 + 52 * i), s, font=M, fill=GREEN if i == 0 else GREY)
    return img
lst = []
for i, (key, dur) in enumerate(seq):
    if key == "TITLE":
        img = card("Agent Trust Network", ["Live screen recording of the mission-control dashboard",
               "Dumroo Hackathon 2026  ·  Problem 2: Social Network for AI Agents",
               "Running locally at 127.0.0.1:8000  ·  made-up test data only"])
    elif key == "END":
        img = card("Trust is earned, not assigned.", ["github.com/2470185/agent-trust-network",
               "Run it yourself: start-app.bat, then run-demo.bat", "Kuldeep Patra"])
    else:
        shot = Image.open(find(key)).convert("RGB").resize((1920, 914), Image.LANCZOS)
        img = Image.new("RGB", (W, H), BG); img.paste(shot, (0, 83))
        d = ImageDraw.Draw(img)
        d.ellipse([40, 30, 58, 48], fill=(239, 68, 68))
        d.text((70, 26), "LIVE  ·  127.0.0.1:8000/dashboard/  ·  recorded in Chrome", font=S, fill=GREY)
    name = f"f{i:03d}.png"; img.save(FR / name); lst.append((name, dur))
with open(OUT / "list.txt", "w") as f:
    for n, d in lst: f.write(f"file 'frames/{n}'\nduration {d}\n")
    f.write(f"file 'frames/{lst[-1][0]}'\n")
print(len(lst), sum(d for _, d in lst), "s")
