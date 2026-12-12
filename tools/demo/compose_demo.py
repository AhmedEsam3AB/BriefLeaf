"""Turn the recorded frames + markers into a captioned demo video (and a short GIF preview)."""
import json, subprocess, shutil, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[2]
SP = REPO / "build" / "demo"   # written by record_demo.py
OUT = SP / "render"
FPS = 12
DSF = 1.5
GREEN, DARK, LIGHT = (43, 138, 62), (24, 52, 34), (235, 246, 237)
ORANGE = (240, 140, 0)

def font(size, bold=False):
    try:
        f = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", size)
        try: f.set_variation_by_name("Bold" if bold else "Regular")
        except Exception: pass
        return f
    except Exception:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size, index=1 if bold else 0)

STEP_CAPTIONS = {
    "Task handed to the agent": "Code hands the agent its task. From here, the AI makes every research decision.",
    "Searching the news": "The agent picks its own search terms and date range.",
    "found": "Results go back to the agent, which decides what to look for next.",
    "Reading a full article": "A snippet isn't enough, so the agent opens the full article.",
    "Research complete": "The agent decides it has enough coverage and stops searching.",
    "sources collected": "Code gathers every source for the writer.",
    "Draft summary written": "A separate AI call writes the brief, using only those sources.",
    "Editor check passed": "An AI editor checks the brief against the sources: approved.",
    "Editor check failed": "The editor found problems, so the agent gets another round.",
    "Editor feedback sent back": "The editor's feedback goes back to the agent and the writer.",
    "Writing the answer": "The agent has what it needs and writes the answer.",
    "Step limit reached": "The agent hit its step limit, so code tells it to stop.",
}

data = json.loads((SP / "demo-log.json").read_text())
frames, log = data["frames"], data["log"]
assert frames, "no frames recorded"
t0 = next(m["t"] for m in log if m["type"] == "start")
t_end = next((m["t"] for m in log if m["type"] == "end"), frames[-1]["t"]) + 1.5
first = Image.open(SP / "frames" / frames[0]["file"])
VW, VH = 1920, 1200  # draw on a fixed canvas; recorded frames (CSS size 1280x800) are scaled up to it

speed_segments, open_seg = [], None
for m in log:
    if m["type"] == "speed_start": open_seg = (m["t"], m["factor"])
    elif m["type"] == "speed_end" and open_seg:
        speed_segments.append((open_seg[0], m["t"], open_seg[1])); open_seg = None

def speed_at(t):
    return next((f for a, b, f in speed_segments if a <= t < b), 1)

def latest(kind_set, t):
    best = None
    for m in log:
        if m["t"] > t: break
        if m["type"] in kind_set: best = m
    return best

def caption_at(t):
    m = latest({"caption", "step"}, t)
    if not m: return None
    return m["text"] if m["type"] == "caption" else STEP_CAPTIONS.get(m["title"])

def frame_at(t, _idx=[0]):
    i = _idx[0]
    while i + 1 < len(frames) and frames[i + 1]["t"] <= t: i += 1
    _idx[0] = i
    return frames[i]["file"]

F_CAP, F_CHAP, F_BADGE = font(36), font(27, True), font(25, True)

def overlay(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    # click ripple
    for m in log:
        if m["type"] == "click" and 0 <= t - m["t"] < 0.7:
            k = (t - m["t"]) / 0.7
            x, y, r = m["x"] * DSF, m["y"] * DSF, 18 + 40 * k
            d.ellipse((x - r, y - r, x + r, y + r), outline=ORANGE + (int(255 * (1 - k)),), width=6)
    # chapter pill + speed badge (top right)
    chap = latest({"chapter"}, t)
    x_right = VW - 28
    sp = speed_at(t)
    if sp > 1:
        txt = f"{sp}× speed  ▸▸"
        w = d.textlength(txt, font=F_BADGE) + 36
        d.rounded_rectangle((x_right - w, 24, x_right, 72), 24, fill=ORANGE + (235,))
        d.text((x_right - w + 18, 48), txt, font=F_BADGE, fill="white", anchor="lm")
        x_right -= w + 12
    if chap:
        w = d.textlength(chap["text"], font=F_CHAP) + 40
        d.rounded_rectangle((x_right - w, 24, x_right, 72), 24, fill=GREEN + (240,))
        d.text((x_right - w + 20, 48), chap["text"], font=F_CHAP, fill="white", anchor="lm")
    # caption bar
    cap = caption_at(t)
    if cap:
        lines = textwrap.wrap(cap, 70)
        bar_h = 40 + 48 * len(lines)
        d.rectangle((0, VH - bar_h, VW, VH), fill=DARK + (232,))
        for i, line in enumerate(lines):
            d.text((VW / 2, VH - bar_h + 20 + 48 * i + 24), line, font=F_CAP, fill="white", anchor="mm")
    return img

def card(title, subtitle, body_lines, footer=None):
    img = Image.new("RGB", (VW, VH), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, VW, 14), fill=GREEN)
    mark = Image.open(REPO / "assets" / "briefleaf-mark.png").convert("RGBA").resize((150, 150))
    img.paste(mark, (VW // 2 - 75, 150), mark)
    d.text((VW / 2, 360), title, font=font(84, True), fill=DARK, anchor="mm")
    d.text((VW / 2, 440), subtitle, font=font(38), fill=GREEN, anchor="mm")
    y = 540
    if body_lines:
        box_h = 60 + 54 * len(body_lines)
        d.rounded_rectangle((VW / 2 - 720, y, VW / 2 + 720, y + box_h), 26, fill=LIGHT)
        for i, line in enumerate(body_lines):
            bold = line.startswith("**")
            d.text((VW / 2, y + 30 + 54 * i + 27), line.strip("*"), font=font(34, bold), fill=DARK, anchor="mm")
    if footer:
        d.text((VW / 2, VH - 70), footer, font=font(28), fill=(92, 122, 101), anchor="mm")
    return img

def main():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    n = 0
    def emit(img, seconds=None):
        nonlocal n
        count = 1 if seconds is None else int(seconds * FPS)
        for _ in range(count):
            img.save(OUT / f"{n:05d}.jpg", quality=90); n += 1

    emit(card("Briefleaf", "AI news research for PR specialists", [
        "**Scenario",
        "You handle PR for Ryanair. A passenger data breach is in the news this week.",
        "What is the press saying, and what should the spokesperson say?",
    ], "A real run · live news · free AI models"), 7)

    t = t0
    while t < t_end:
        img = Image.open(SP / "frames" / frame_at(t)).convert("RGB")
        if img.size != (VW, VH): img = img.resize((VW, VH), Image.LANCZOS)
        emit(overlay(img, t))
        t += speed_at(t) / FPS

    emit(card("Briefleaf", "What you just saw", [
        "One AI agent chooses its own searches, and every step is visible",
        "A brief built only from real sources, every claim cited",
        "Follow-up questions answered from the coverage, with new searches when needed",
        "Talking points ready for the spokesperson",
    ], "Python · LangGraph · OpenRouter · Tavily · Streamlit   |   github.com/AhmedEsam3AB/News-Research-Agent"), 8)

    dest = REPO / "docs" / "demo"
    dest.mkdir(parents=True, exist_ok=True)
    mp4 = dest / "briefleaf-demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(OUT / "%05d.jpg"),
                    "-vf", "scale=1600:-2", "-c:v", "libx264", "-preset", "slow", "-crf", "25",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
    print("video:", mp4, round(mp4.stat().st_size / 1e6, 1), "MB,", round(n / FPS), "s")

if __name__ == "__main__":
    main()
