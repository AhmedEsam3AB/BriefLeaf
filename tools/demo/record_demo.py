"""Record the Briefleaf demo (see docs/demo/README.md): drive a headless Chrome through the real app and capture every frame.

Frames  -> build/demo/frames/NNNNN.jpg  (+ timestamps)
Markers -> build/demo/demo-log.json          (captions, clicks, agent steps, speed-up segments)
"""
import asyncio, base64, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
import websockets

REPO = Path(__file__).resolve().parents[2]
SP = REPO / "build" / "demo"          # frames, log and the throwaway Chrome profile
FR = SP / "frames"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
URL = "http://127.0.0.1:8660"
PORT = 9333
W, H, DSF = 1280, 800, 1.5

# --- Scenario: edit these before re-recording ---
TOPIC = "Ryanair data breach"
Q1 = "Are regulators taking action, and is anyone calling for fines or compensation?"
# The two 'done' captions below describe what the agent did in the recorded run; check them after re-recording.
Q2 = "Draft three short talking points for our spokesperson, based only on this coverage."
STEP_TITLES = ["Task handed to the agent", "Searching the news", "found", "Reading a full article",
               "Article text fetched", "Research complete", "sources collected", "Draft summary written",
               "Editor check passed", "Editor check failed", "Editor feedback sent back", "Writing the answer",
               "Step limit reached", "stopped with an error"]

frames, log = [], []
def mark(kind, **kw):
    log.append({"t": time.time(), "type": kind, **kw}); print(f"[{time.strftime('%H:%M:%S')}] {kind} {kw}", flush=True)


class CDP:
    def __init__(self, ws):
        self.ws, self.n, self.pending = ws, 0, {}
    async def reader(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            if "id" in msg:
                fut = self.pending.pop(msg["id"], None)
                if fut and not fut.done(): fut.set_result(msg)
            elif msg.get("method") == "Page.screencastFrame":
                p = msg["params"]
                path = FR / f"{len(frames):05d}.jpg"
                path.write_bytes(base64.b64decode(p["data"]))
                frames.append({"t": time.time(), "file": path.name})
                asyncio.create_task(self.send("Page.screencastFrameAck", {"sessionId": p["sessionId"]}))
    async def send(self, method, params=None):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, 60)
        if "error" in res: raise RuntimeError(f"{method}: {res['error']}")
        return res.get("result", {})
    async def js(self, expr):
        res = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        return res.get("result", {}).get("value")


SCROLLER = "(document.querySelector('[data-testid=\"stAppScrollToBottomContainer\"]') || document.scrollingElement)"

async def wait_for(cdp, expr, timeout, every=1.0, during=None):
    end = time.time() + timeout
    while time.time() < end:
        if await cdp.js(expr): return True
        if during: await during()
        await asyncio.sleep(every)
    raise TimeoutError(expr)

async def click(cdp, finder, label):
    pos = await cdp.js(f"""(() => {{ const el = {finder}; if (!el) return null;
        el.scrollIntoView({{block: 'center'}}); const r = el.getBoundingClientRect();
        return [r.x + r.width / 2, r.y + r.height / 2]; }})()""")
    if not pos: raise RuntimeError(f"not found: {label}")
    await asyncio.sleep(0.5)
    x, y = pos
    mark("click", x=x, y=y, label=label)
    await cdp.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    await asyncio.sleep(0.25)
    for t in ("mousePressed", "mouseReleased"):
        await cdp.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})

async def type_text(cdp, text, delay=0.045):
    for ch in text:
        await cdp.send("Input.insertText", {"text": ch})
        await asyncio.sleep(delay)

async def enter(cdp):
    for t in ("keyDown", "keyUp"):
        await cdp.send("Input.dispatchKeyEvent", {"type": t, "key": "Enter", "code": "Enter",
                                                  "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13,
                                                  **({"text": "\r"} if t == "keyDown" else {})})

async def scroll_to(cdp, where, smooth=True):
    target = f"{SCROLLER}.scrollHeight" if where == "bottom" else str(where)
    await cdp.js(f"{SCROLLER}.scrollTo({{top: {target}, behavior: '{'smooth' if smooth else 'auto'}'}}); void 0")

def button(text):
    return f"[...document.querySelectorAll('button')].find(b => b.innerText.includes({json.dumps(text)}))"

async def hold(seconds):
    await asyncio.sleep(seconds)


def step_watcher(cdp, scope_expr):
    """Logs a 'step' marker each time a new agent step title appears; keeps the newest step in view."""
    seen = {}
    async def tick():
        text = await cdp.js(f"(() => {{ const el = {scope_expr}; return el ? el.innerText : ''; }})()") or ""
        for title in STEP_TITLES:
            count = text.count(title)
            if count > seen.get(title, 0):
                seen[title] = count
                mark("step", title=title, n=count)
        await scroll_to(cdp, "bottom")
    return tick


async def main():
    FR.mkdir(parents=True, exist_ok=True)
    for f in FR.glob("*.jpg"): f.unlink()
    profile = SP / "chrome-profile"
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               f"--window-size={W},{H}", "--hide-scrollbars", "--mute-audio", "--no-first-run",
                               "--no-default-browser-check", "--disable-extensions", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                page = next(t for t in targets if t["type"] == "page"); break
            except Exception:
                time.sleep(0.2)
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=None) as ws:
            cdp = CDP(ws)
            reader = asyncio.create_task(cdp.reader())
            await cdp.send("Page.enable"); await cdp.send("Runtime.enable")
            await cdp.send("Emulation.setDeviceMetricsOverride", {"width": W, "height": H, "deviceScaleFactor": DSF, "mobile": False})
            await cdp.send("Page.navigate", {"url": URL})
            await wait_for(cdp, "document.querySelector('input[placeholder^=\"e.g. Acme\"]') !== null", 60)
            await asyncio.sleep(2)
            await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": int(W * DSF), "maxHeight": int(H * DSF)})
            mark("start")

            # 1. Topics screen
            mark("chapter", text="1 · Save a topic")
            mark("caption", text="The Topics screen: every subject the PR specialist tracks lives here.")
            await hold(4)
            await click(cdp, "document.querySelector('input[placeholder^=\"e.g. Acme\"]')", "Topic field")
            mark("caption", text="The client is Ryanair. A passenger data breach broke this week, so that's the topic.")
            await type_text(cdp, TOPIC, 0.08)
            await enter(cdp)
            await hold(1.5)
            await click(cdp, "document.querySelector('[data-testid=\"stSelectbox\"] div[data-baseweb=\"select\"]')", "Time period")
            mark("caption", text="Pick the period: today, last week, last month, or custom dates.")
            await hold(2.5)
            await click(cdp, "[...document.querySelectorAll('li[role=\"option\"]')].find(o => o.innerText.trim() === 'Last week')", "Last week")
            await hold(1.5)
            await click(cdp, button("Save topic"), "Save topic")
            mark("caption", text="An AI check makes sure the topic is specific enough, and fixes typos.")
            await wait_for(cdp, f"document.body.innerText.includes('Topic saved') || document.body.innerText.includes('needs to be more specific')", 60)
            await hold(3.5)

            # 2. Run: the agent at work
            mark("chapter", text="2 · Watch the agent research")
            await click(cdp, button("play_arrow"), "Run")
            mark("caption", text="Run. The agent gets its brief: topic, dates, and today's date.")
            await wait_for(cdp, "document.body.innerText.includes('Researching')", 60)
            mark("speed_start", factor=4)
            watcher = step_watcher(cdp, "[...document.querySelectorAll('[data-testid=\"stExpander\"]')].pop()")
            await wait_for(cdp, "document.querySelector('textarea[placeholder^=\"Ask a follow-up\"]') !== null", 900, 1.5, watcher)
            mark("speed_end")

            # 3. The report
            mark("chapter", text="3 · Read the cited brief")
            await scroll_to(cdp, 0, smooth=False)
            mark("caption", text="The brief: key developments first, older events labelled as background, every claim cited.")
            await hold(6)
            for y in (350, 700, 1050, 1400):
                await scroll_to(cdp, y); await hold(3.2)
            mark("caption", text="Every source is listed with a link, so the specialist can check before sharing.")
            await scroll_to(cdp, "bottom"); await hold(4)
            await scroll_to(cdp, 0); await hold(1.5)
            await click(cdp, "[...document.querySelectorAll('summary')].find(s => s.innerText.includes('How the agent produced'))", "How the agent produced this report")
            mark("caption", text="Full transparency: every search the agent chose, and every article it found.")
            await hold(3)
            for y in (300, 650, 1000):
                await scroll_to(cdp, y); await hold(2.6)
            await scroll_to(cdp, 0); await hold(1)
            await click(cdp, "[...document.querySelectorAll('summary')].find(s => s.innerText.includes('How the agent produced'))", "Collapse steps")
            await hold(1.5)

            # 4. Follow-ups
            for i, (question, caption, done_caption) in enumerate([
                (Q1, "Ask a follow-up. The agent decides whether it needs to search again.",
                 "It searched again, found no sign of regulator action, and says so instead of guessing."),
                (Q2, "Turn coverage into action: talking points for the spokesperson.",
                 "No new search needed this time: talking points straight from the coverage, each with its source."),
            ]):
                mark("chapter", text=f"4 · Ask follow-up questions")
                answered = f"[...document.querySelectorAll('summary')].filter(s => s.innerText.includes('How the agent answered')).length >= {i + 1}"
                await click(cdp, "document.querySelector('textarea[placeholder^=\"Ask a follow-up\"]')", "Follow-up box")
                mark("caption", text=caption)
                await type_text(cdp, question, 0.035)
                await hold(0.8)
                await enter(cdp)
                await hold(2)
                mark("speed_start", factor=3)
                watcher = step_watcher(cdp, "[...document.querySelectorAll('[data-testid=\"stChatMessage\"]')].pop()")
                await wait_for(cdp, answered + " && !document.body.innerText.includes('Working on it')", 420, 1.5, watcher)
                mark("speed_end")
                await asyncio.sleep(1.5)
                await scroll_to(cdp, "bottom")
                mark("caption", text=done_caption)
                await hold(7)

            # 5. Saved chats
            mark("chapter", text="5 · Everything is saved")
            mark("caption", text="Every run is saved in the sidebar, with its report, follow-ups, and the steps behind them.")
            await click(cdp, button("Topics"), "Topics")
            await hold(3)
            mark("caption", text="Back on Topics, the card shows when this topic last ran. One click runs it again.")
            await hold(4)
            mark("end")
            await asyncio.sleep(1)
            await cdp.send("Page.stopScreencast")
            reader.cancel()
    finally:
        chrome.terminate()
        (SP / "demo-log.json").write_text(json.dumps({"frames": frames, "log": log}, indent=1))
        print(f"frames: {len(frames)}", flush=True)

asyncio.run(main())
