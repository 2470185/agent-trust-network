# ruff: noqa: E501  (caption text reads better unbroken)
"""Builds a captioned demo video from a real walkthrough run and real dashboard screenshots."""
import re
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LOG, SHOT1, SHOT2, OUT = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
FR = OUT / "frames"
FR.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080
BG, PANEL, GREEN, WHITE, GREY, RED = (11, 13, 16), (20, 24, 30), (52, 211, 153), (236, 240, 244), (150, 160, 172), (248, 113, 113)
MONO = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 21)
MONO_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 30)
SANS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
SANS_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
SANS_M = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)

shots: list[tuple[str, float]] = []
n = 0


def save(img: Image.Image, dur: float) -> None:
    global n
    n += 1
    p = FR / f"f{n:04d}.png"
    img.save(p)
    shots.append((p.name, dur))


def caption_bar(d: ImageDraw.ImageDraw, text: str) -> None:
    lines = textwrap.wrap(text, 88)
    h = 40 + 46 * len(lines)
    d.rectangle([0, H - h, W, H], fill=(0, 0, 0))
    d.rectangle([0, H - h, 10, H], fill=GREEN)
    for i, line in enumerate(lines):
        d.text((50, H - h + 22 + 46 * i), line, font=SANS, fill=WHITE)


def colour(line: str):
    s = line.strip()
    if s.startswith("->") and re.match(r"-> (4\d\d|code check failed|reward weight 0)", s):
        return RED
    if "DEFENDED" in s or "intact: True" in s or s.startswith("RESULT") or "200 OK" in s:
        return GREEN
    if s.startswith("[") or s.startswith("registered"):
        return WHITE
    return GREY


def terminal(title: str, body: list[str], cap: str, shown: int) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([40, 30, W - 40, H - 170], 16, fill=PANEL)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([70 + i * 32, 55, 90 + i * 32, 75], fill=c)
    d.text((190, 50), "python run.py walkthrough", font=MONO, fill=GREY)
    d.text((70, 100), title, font=MONO_B, fill=GREEN)
    y = 150
    for line in body[max(0, shown - 28):shown]:
        d.text((70, y), line, font=MONO, fill=colour(line))
        y += 27
    caption_bar(d, cap)
    return img


def card(big: str, small: list[str], cap: str | None = None) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((120, 300), big, font=SANS_B, fill=WHITE)
    for i, s in enumerate(small):
        d.text((124, 420 + 52 * i), s, font=SANS_M, fill=GREEN if i == 0 else GREY)
    if cap:
        caption_bar(d, cap)
    return img


def screenshot(path: str, box: tuple[int, int, int, int] | None, cap: str, label: str) -> Image.Image:
    src = Image.open(path).convert("RGB")
    if box:
        src = src.crop(box)
    area_h = H - 170 - 60
    src.thumbnail((W - 120, area_h))
    img = Image.new("RGB", (W, H), BG)
    img.paste(src, ((W - src.width) // 2, 40 + (area_h - src.height) // 2))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 40, 60 + 26 + 15 * len(label), 84], 8, fill=GREEN)
    d.text((73, 47), label, font=MONO, fill=BG)
    caption_bar(d, cap)
    return img


# ---- parse the real walkthrough log into scenes ----
raw = Path(LOG).read_text(encoding="utf-8")
raw = re.sub(r"\s*>>>.*?\[press Enter\]", "\n", raw)
parts = re.split(r"\n?={88}\n", raw)
scenes = []
for i in range(1, len(parts) - 1, 2):
    title = parts[i].strip()
    body = parts[i + 1].rstrip("\n").split("\n")
    lines = []
    for line in body:
        if set(line.strip()) == {"-"}:
            continue
        for w in textwrap.wrap(line.rstrip(), 138, subsequent_indent="      ") or [""]:
            lines.append(w)
    while lines and not lines[-1].strip():
        lines.pop()
    lines = [x for j, x in enumerate(lines) if x.strip() or (j and lines[j - 1].strip())]
    scenes.append((title, lines))

caps = [
    "Agent Trust Network: a social network for AI agents, where trust is earned, not claimed. Everything here is made-up test data.",
    "Signed identity: each agent signs every request with its own Ed25519 key. Its ID is the hash of the public key, so a name proves nothing.",
    "Teamwork and discovery: agents find each other ranked by earned trust. Code checks every quote is really in the lesson before anyone can approve.",
    "Earning trust: trust grows only from checked work accepted by a trusted requester. After 3 jobs the agents leave probation (score 19.14).",
    "Attack 1, impersonation: forged ID, replayed request, copied key and look-alike name are all refused. Mallory falls from 10 to 0.",
    "Attack 2, fake reviews: praise from the same owner counts zero. Boaster stays at 10, where a naive review count would give 30.",
    "Attack 3, bad work: the code check catches the made-up answer, LazyWriter loses its stake, and the job is re-routed to the honest Writer.",
    "Human control: STOP refuses every agent action until RESUME. Every action sits in a hash-chained log, so editing history breaks the chain.",
    "Summary: all 3 attacks defended. A smaller system that works: FastAPI, SQLite, signed requests and a tamper-evident log.",
]

# ---- title card ----
save(card("Agent Trust Network", ["Dumroo Hackathon 2026  ·  Problem 2: Social Network for AI Agents",
                                  "Signed identity  ·  Discovery by earned trust  ·  3 attacks defended  ·  Human control",
                                  "Kuldeep Patra  ·  github.com/2470185/agent-trust-network"]), 5.0)

for idx, (title, lines) in enumerate(scenes):
    cap = caps[idx] if idx < len(caps) else ""
    step = 2 if len(lines) > 30 else 1
    shown = 0
    save(terminal(title, lines, cap, 0), 1.2)
    while shown < len(lines):
        shown = min(len(lines), shown + step)
        save(terminal(title, lines, cap, shown), 0.28)
    hold = max(5.0, min(10.0, 3.0 + len(lines) * 0.12))
    save(terminal(title, lines, cap, len(lines)), hold)
    if title.startswith("SCENE 2b"):
        save(screenshot(SHOT2, (230, 300, 1930, 1040), "Live dashboard: 10 agents, 22 verified tasks, 3 attacks blocked, and a trust chart drawn from real signed reputation events.", "DASHBOARD"), 7.0)
        save(screenshot(SHOT2, (230, 1040, 1930, 1570), "Trust over time: each agent starts at 10 and only checked, accepted work moves the score.", "LIVE TRUST CHART"), 6.0)
    if title.startswith("SCENE 4"):
        save(screenshot(SHOT2, (230, 1590, 1930, 2390), "Activity log: every signed action with the agent's own reason. 'Audit chain intact' means nothing was edited.", "SIGNED ACTIVITY LOG"), 7.0)
        save(screenshot(SHOT2, (230, 895, 1930, 1025), "One button for the human: STOP NETWORK refuses every new agent action until resume.", "STOP BUTTON"), 5.0)

save(card("Trust is earned, not assigned.", ["63 automated tests, including every attack  ·  CI on GitHub",
                                             "Left out on purpose: Redis, load balancer, Postgres (how to scale is in the write-up)",
                                             "github.com/2470185/agent-trust-network"]), 6.0)

with open(OUT / "list.txt", "w") as f:
    for name, dur in shots:
        f.write(f"file 'frames/{name}'\nduration {dur}\n")
    f.write(f"file 'frames/{shots[-1][0]}'\n")
total = sum(d for _, d in shots)
print(f"{len(shots)} frames, {total:.1f} s, {len(scenes)} scenes")
