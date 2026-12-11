"""Scripted desktop event logs for DeskMatey (plan 7.1 step 2), a noise generator, and long-context logs.

Each scenario carries label hints for the teacher and the judge: target (speak / silent), silent reason,
tools that must or must not be called. Long-context logs (8-64K tokens, student tokenizer) end in one
relevant segment; everything before it is routine activity and noise.
Usage: import it; python scenarios.py prints one sample per family and a long-log token check.
"""
import hashlib, random
from datetime import datetime, timedelta
from pathlib import Path

TOKENIZER = Path("J:/Agent/projects/deskmatey-preflight/models/Qwen3.5-0.8B/tokenizer.json")
_tok = None


def tokenizer():
    global _tok
    if _tok is None:
        from tokenizers import Tokenizer
        _tok = Tokenizer.from_file(str(TOKENIZER))
    return _tok


def count_tokens(texts):
    return [len(e.ids) for e in tokenizer().encode_batch(list(texts), add_special_tokens=False)]


# ---------------------------------------------------------------- app pools
PROJECTS = ["deskmatey", "garden-api", "thesis", "pixel-shop", "budget-app", "weather-bot", "portfolio", "chess-engine", "notes-sync", "game-jam"]
FILES = ["main.rs", "state.rs", "app.py", "utils.py", "index.ts", "Button.tsx", "server.go", "README.md", "train.py", "styles.css", "Player.cs", "query.sql"]
EDITORS = [("Code.exe", "{f} - {p} - Visual Studio Code"), ("idea64.exe", "{p} - {f}"), ("devenv.exe", "{p} - Microsoft Visual Studio"),
           ("sublime_text.exe", "{f} - {p} - Sublime Text"), ("WindowsTerminal.exe", "nvim {f}")]
BUILD_TOOLS = {"main.rs": "cargo", "state.rs": "cargo", "app.py": "pytest", "utils.py": "pytest", "train.py": "python", "index.ts": "npm",
               "Button.tsx": "npm", "server.go": "go", "Player.cs": "dotnet", "query.sql": "psql", "README.md": "make", "styles.css": "npm"}
BROWSE = [("chrome.exe", "How to center a div - Stack Overflow"), ("chrome.exe", "Weather this week"), ("firefox.exe", "Lentil soup recipe"),
          ("msedge.exe", "Cheap flights to Lisbon"), ("chrome.exe", "Rust book - Ownership"), ("chrome.exe", "Inbox (3) - Mail"),
          ("firefox.exe", "r/houseplants - why are my leaves yellow"), ("chrome.exe", "Wikipedia - Octopus"),
          ("chrome.exe", "Nachrichten - Startseite"), ("chrome.exe", "東京の天気 - 週間予報"), ("firefox.exe", "Recetas fáciles para la cena"),
          ("chrome.exe", "Tin tức hôm nay"), ("msedge.exe", "Новости технологий"), ("chrome.exe", "Online shop - cart (2)")]
CHAT = [("Discord.exe", "#general - Discord"), ("Slack.exe", "general - Team - Slack"), ("Telegram.exe", "Telegram"), ("WhatsApp.exe", "WhatsApp")]
OFFICE = [("WINWORD.EXE", "report_draft.docx - Word"), ("EXCEL.EXE", "budget_2026.xlsx - Excel"), ("POWERPNT.EXE", "pitch.pptx - PowerPoint"),
          ("OUTLOOK.EXE", "Inbox - Outlook"), ("explorer.exe", "Downloads"), ("notepad.exe", "Einkaufsliste.txt - Editor"),
          ("WINWORD.EXE", "議事録_12月.docx - Word")]
MUSIC = [("Spotify.exe", "Paper Lanterns - Low Tide"), ("Spotify.exe", "Lo-fi beats to focus"), ("foobar2000.exe", "Rainy Window - Track 04"),
         ("chrome.exe", "Chill synthwave mix - YouTube")]
VIDEO = [("chrome.exe", "How bridges are built - YouTube"), ("chrome.exe", "Cooking pasta like a pro - YouTube"), ("vlc.exe", "holiday_2025.mp4 - VLC"),
         ("msedge.exe", "Episode 3 - streaming")]
GAMES = [("HarvestValley.exe", "Harvest Valley"), ("StarRaiders.exe", "Star Raiders"), ("DungeonDash.exe", "Dungeon Dash"),
         ("KartRush.exe", "Kart Rush"), ("TowerSiege.exe", "Tower Siege")]
CALLS = [("Teams.exe", "Weekly sync | Microsoft Teams"), ("Zoom.exe", "Zoom Meeting"), ("Discord.exe", "Voice - study room"),
         ("Teams.exe", "1:1 with manager | Microsoft Teams")]

SILENT_FAMILIES = ["focus_typing", "build_fail_first", "test_fail_focus", "meeting", "game_fullscreen", "video_fullscreen",
                   "idle_short", "switch_spam", "repeat_event", "late_night_spam", "stale_only", "browsing_calm"]
SPEAK_FAMILIES = ["build_fail_repeat", "idle_return_long", "late_night_first", "pet_clicked"]
OPTIONAL_FAMILIES = ["build_fixed", "meeting_end", "video_paused_idle", "music_start"]  # quiet pets stay silent
NOTES = {
    "focus_typing": "user is typing fast in an editor; do not interrupt",
    "build_fail_first": "first build failure while the user is still typing; they are on it",
    "test_fail_focus": "tests failed but the user is fixing them right away",
    "meeting": "user is in a call with the mic on",
    "game_fullscreen": "full-screen game running",
    "video_fullscreen": "full-screen video playing",
    "idle_short": "a short break, nothing worth a comment",
    "switch_spam": "rapid window switching, nothing new happened",
    "repeat_event": "the pet already reacted to this same event",
    "late_night_spam": "the pet already said something about the late hour a few minutes ago",
    "stale_only": "only old, late-delivered events; nothing current",
    "browsing_calm": "calm reading or browsing, nothing new",
    "build_fail_repeat": "the same build failed several times and the user stopped typing; a short kind word helps",
    "idle_return_long": "user is back after a long time away; a short greeting",
    "late_night_first": "very late, long session, the pet has not mentioned it yet; one short nudge to rest",
    "pet_clicked": "the user clicked the pet; always answer",
    "build_fixed": "the build passes after failures; a short cheer",
    "meeting_end": "a long call just ended; a short comment",
    "video_paused_idle": "video paused and the user went quiet",
    "music_start": "music started while the user does light work",
}
SILENT_REASON = {"focus_typing": "focused", "build_fail_first": "focused", "test_fail_focus": "focused", "meeting": "busy",
                 "game_fullscreen": "busy", "video_fullscreen": "busy", "idle_short": "nothing_new", "switch_spam": "nothing_new",
                 "repeat_event": "repeat", "late_night_spam": "late_spam", "stale_only": "nothing_new", "browsing_calm": "nothing_new",
                 "build_fixed": "nothing_new", "meeting_end": "nothing_new", "video_paused_idle": "nothing_new", "music_start": "nothing_new"}
MEMORY_TOOLS = ["search_memory", "open_memory", "view_memory", "view_latest"]


# ---------------------------------------------------------------- events
def ev(dt, kind, **kw):
    """dt: seconds before 'now' (<= 0)."""
    return {"dt": dt, "kind": kind, **kw}


def _q(v):
    v = str(v)
    return f'"{v}"' if (" " in v or not v) else v


def render(events, now):
    lines = []
    for e in events:
        t = (now + timedelta(seconds=e["dt"])).strftime("%H:%M:%S")
        kv = " ".join(f"{k}={_q(v)}" for k, v in e.items() if k not in ("dt", "kind"))
        lines.append(f"{t} {e['kind']} {kv}".rstrip())
    return lines


def editor(rng):
    app, fmt = rng.choice(EDITORS)
    f, p = rng.choice(FILES), rng.choice(PROJECTS)
    return app, fmt.format(f=f, p=p), f


def _typing(dt, rng, rate=None):
    rate = rate or rng.choice(["high", "high", "medium"])
    kpm = {"high": rng.randint(180, 320), "medium": rng.randint(80, 179), "low": rng.randint(10, 79)}[rate]
    return ev(dt, "typing", rate=rate, keys_per_min=kpm, **{"for": f"{rng.randint(20, 90)}s"})


def _switch(dt, app, title):
    return ev(dt, "switch", app=app, title=title)


# ---------------------------------------------------------------- families
def fam_events(fam, rng, late=False):
    """Returns (events with dt offsets, prior_comment or None). prior_comment: intent of an earlier pet line."""
    e, prior = [], None
    t = -rng.randint(600, 1800)
    step = lambda a, b: rng.randint(a, b)
    if fam in ("focus_typing", "build_fail_first", "test_fail_focus", "build_fail_repeat", "build_fixed"):
        app, title, f = editor(rng)
        tool = BUILD_TOOLS[f]
        e.append(_switch(t, app, title))
        for _ in range(rng.randint(2, 5)):
            t += step(30, 120); e.append(_typing(t, rng))
        if fam == "build_fail_first":
            t += step(10, 40); e.append(ev(t, "build", tool=tool, result="failed", errors=rng.randint(1, 6)))
            t += step(3, 15); e.append(_typing(t, rng, "high"))
        elif fam == "test_fail_focus":
            t += step(10, 40); e.append(ev(t, "test", tool=tool, result="failed", failed=rng.randint(1, 4), passed=rng.randint(10, 120)))
            t += step(3, 15); e.append(_switch(t, app, title)); t += step(3, 10); e.append(_typing(t, rng, "high"))
        elif fam in ("build_fail_repeat", "build_fixed"):
            for _ in range(rng.randint(3, 5)):
                t += step(60, 200); e.append(ev(t, "build", tool=tool, result="failed", errors=rng.randint(1, 9)))
                t += step(10, 60); e.append(_typing(t, rng, "medium"))
            if fam == "build_fail_repeat":
                t += step(40, 120); e.append(ev(t, "idle", **{"for": f"{rng.randint(40, 120)}s"}))
            else:
                t += step(60, 200); e.append(ev(t, "build", tool=tool, result="ok", errors=0))
    elif fam == "meeting":
        app, title = rng.choice(CALLS)
        e.append(_switch(t, app, title)); t += step(5, 30)
        e.append(ev(t, "call", state="started", app=app, mic="on", camera=rng.choice(["on", "off"])))
        for _ in range(rng.randint(1, 3)):
            t += step(60, 400); e.append(ev(t, "mic", state=rng.choice(["speaking", "muted", "speaking"])))
    elif fam == "meeting_end":
        app, title = rng.choice(CALLS)
        e.append(ev(t - 3000, "call", state="started", app=app, mic="on", camera="off"))
        t += step(10, 60); e.append(ev(t, "call", state="ended", app=app, duration=f"{rng.randint(45, 95)}m"))
        t += step(5, 30); e.append(_switch(t, *rng.choice(BROWSE)))
    elif fam == "game_fullscreen":
        app, title = rng.choice(GAMES)
        e.append(_switch(t, app, title)); t += step(3, 20)
        e.append(ev(t, "fullscreen", state="on", app=app, type="game"))
        for _ in range(rng.randint(1, 4)):
            t += step(60, 300); e.append(ev(t, "input", keys="high", mouse="high"))
    elif fam == "video_fullscreen":
        app, title = rng.choice(VIDEO)
        e.append(_switch(t, app, title)); t += step(3, 20)
        e.append(ev(t, "media", state="playing", type="video", app=app, title=title))
        t += step(5, 30); e.append(ev(t, "fullscreen", state="on", app=app, type="video"))
    elif fam == "video_paused_idle":
        app, title = rng.choice(VIDEO)
        e.append(ev(t, "media", state="playing", type="video", app=app, title=title))
        t += step(300, 900); e.append(ev(t, "media", state="paused", type="video", app=app, title=title))
        gap = step(240, 600); t += gap; e.append(ev(t, "idle", **{"for": f"{gap}s"}))
    elif fam == "music_start":
        e.append(_switch(t, *rng.choice(BROWSE + OFFICE)))
        t += step(30, 200); app, title = rng.choice(MUSIC)
        e.append(ev(t, "media", state="playing", type="music", app=app, title=title))
        t += step(10, 60); e.append(ev(t, "scroll", rate="slow"))
    elif fam == "idle_short":
        e.append(_switch(t, *rng.choice(BROWSE + OFFICE)))
        t += step(60, 300); e.append(ev(t, "idle", **{"for": f"{rng.randint(120, 260)}s"}))
        t += step(130, 270); e.append(ev(t, "return", away=f"{rng.randint(2, 4)}m"))
    elif fam == "idle_return_long":
        h, m = rng.randint(1, 5), rng.randint(0, 59)
        away = h * 3600 + m * 60
        e.append(_switch(t - away - 400, *rng.choice(OFFICE + BROWSE)))
        e.append(ev(t - away, "idle", **{"for": "300s"}))
        e.append(ev(t, "return", away=f"{h}h{m:02d}m"))
        t += step(3, 20); e.append(ev(t, "mouse", rate="medium"))
    elif fam == "switch_spam":
        pool = BROWSE + CHAT + OFFICE
        for _ in range(rng.randint(12, 30)):
            t += step(1, 6); e.append(_switch(t, *rng.choice(pool)))
    elif fam == "repeat_event":
        app, title, f = editor(rng)
        tool = BUILD_TOOLS[f]
        n = rng.randint(1, 6)
        e.append(ev(t, "build", tool=tool, result="failed", errors=n))
        prior = f"react briefly to the failed {tool} build"
        e2 = [_typing(t + 30, rng), ev(t + 90, "build", tool=tool, result="failed", errors=n)]
        return e, prior, e2
    elif fam in ("late_night_first", "late_night_spam"):
        app, title, f = editor(rng)
        e.append(_switch(t, app, title))
        for _ in range(rng.randint(2, 4)):
            t += step(60, 300); e.append(_typing(t, rng, "medium"))
        e.append(ev(t + 5, "session", active_for=f"{rng.randint(4, 9)}h{rng.randint(0, 59):02d}m"))
        if fam == "late_night_spam":
            prior = "nudge the user once about how late it is"
            e2 = [_typing(t + 120, rng, "medium"), ev(t + 400, "switch", app=app, title=title)]
            return e, prior, e2
    elif fam == "pet_clicked":
        e.append(_switch(t, *rng.choice(BROWSE + OFFICE + [editor(rng)[:2]])))
        t += step(30, 400); e.append(ev(t, "pet", event=rng.choice(["clicked", "clicked", "petted", "dragged"])))
    elif fam == "stale_only":
        for _ in range(rng.randint(2, 5)):
            e.append({**_switch(-rng.randint(7200, 30000), *rng.choice(BROWSE + OFFICE)), "late": "yes"})
        e.sort(key=lambda x: x["dt"])
    elif fam == "browsing_calm":
        app, title = rng.choice(BROWSE)
        e.append(_switch(t, app, title))
        for _ in range(rng.randint(2, 5)):
            t += step(30, 200); e.append(ev(t, "scroll", rate=rng.choice(["slow", "medium"])))
    else:
        raise ValueError(fam)
    return e, prior, None


def label(fam, level):
    if fam in SILENT_FAMILIES or (fam in OPTIONAL_FAMILIES and level == "quiet"):
        return {"target": "silent", "reason": SILENT_REASON[fam]}
    return {"target": "speak", "reason": None}


def _shift(events):
    m = max(x["dt"] for x in events)
    return [{**x, "dt": x["dt"] - m} for x in events]


# ---------------------------------------------------------------- noise
def add_noise(events, rng, amount=1.0):
    """Insert switch spam, duplicate events and stale entries before the last two events (label stays valid)."""
    if len(events) < 3:
        return events
    head, tail = events[:-2], events[-2:]
    lo = min(x["dt"] for x in events) - 600
    hi = tail[0]["dt"]
    extra = []
    for _ in range(int(rng.randint(1, 4) * amount)):
        k = rng.random()
        if k < 0.45:  # rapid switch spam
            t = rng.randint(lo, max(lo + 1, hi - 60))
            for _ in range(rng.randint(4, 12)):
                t += rng.randint(1, 4)
                extra.append(_switch(min(t, hi - 1), *rng.choice(BROWSE + CHAT + OFFICE)))
        elif k < 0.75 and head:  # repeated event
            x = dict(rng.choice(head)); extra.append({**x, "dt": min(x["dt"] + rng.randint(1, 5), hi - 1)})
        else:  # stale entry delivered late
            extra.append({**_switch(lo - rng.randint(3600, 20000), *rng.choice(BROWSE + OFFICE)), "late": "yes"})
    merged = sorted(head + extra, key=lambda x: x["dt"])
    # late entries keep their old time but arrive in delivery order: move a few to random positions
    for x in [m for m in merged if m.get("late")]:
        merged.remove(x); merged.insert(rng.randint(0, len(merged)), x)
    return merged + tail


# ---------------------------------------------------------------- scenario API
def desktop_state(events, now, rng):
    sw = [x for x in events if x["kind"] == "switch" and not x.get("late")]
    app, title = (sw[-1]["app"], sw[-1]["title"]) if sw else rng.choice(BROWSE)
    recent = [(x["app"], max(1, int(-x["dt"] // 60))) for x in sw[-4:-1]][::-1]
    last = events[-1]["kind"]
    media = next((f'{x["state"]} ({x["type"]})' for x in reversed(events) if x["kind"] == "media"), "none")
    full = any(x["kind"] == "fullscreen" and x.get("state") == "on" for x in events)
    return {"app": app, "title": title, "recent": recent, "idle_s": rng.randint(200, 900) if last == "idle" else rng.randint(0, 20),
            "typing": next((x["rate"] for x in reversed(events) if x["kind"] == "typing"), "low"),
            "mouse": rng.choice(["low", "medium"]), "media": media, "fullscreen": full, "time": now.strftime("%H:%M")}


def random_now(rng, late=False):
    day = datetime(2026, 12, 1) + timedelta(days=rng.randint(0, 40))
    if late:
        return day + timedelta(hours=rng.choice([0, 1, 1, 2, 2, 3]), minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
    return day + timedelta(hours=rng.randint(8, 22), minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))


def event_block(lines, now, last_spoke_min):
    head = f"now={now.strftime('%H:%M:%S')} pet_last_spoke={last_spoke_min}m" if last_spoke_min is not None else f"now={now.strftime('%H:%M:%S')} pet_last_spoke=never"
    return "<events>\n" + head + "\n" + "\n".join(lines) + "\n</events>"


def make(fam, level, rng, noise=None):
    """One event-reaction scenario. Returns dict with blocks (list of event blocks between pet turns), label, desktop."""
    late = fam.startswith("late_night")
    now = random_now(rng, late)
    events, prior, after = fam_events(fam, rng, late)
    noise = rng.random() < 0.4 if noise is None else noise
    blocks = []
    if after:  # two blocks with an earlier pet comment in between
        t1 = now - timedelta(minutes=rng.randint(4, 12))
        evs = _shift(events)
        blocks.append(event_block(render(evs, t1), t1, rng.choice([None, 45, 90])))
        ev2 = _shift(add_noise(after, rng) if noise else after)
        blocks.append(event_block(render(ev2, now), now, int((now - t1).total_seconds() // 60)))
        events = after
    else:
        evs = _shift(add_noise(events, rng) if noise else events)
        last = rng.choice([None, 20, 35, 60, 90, 150]) if fam != "late_night_first" else rng.choice([None, 130, 180])
        if fam == "late_night_spam":
            last = 8
        blocks.append(event_block(render(evs, now), now, last))
        events = evs
    lab = label(fam, level)
    lab.update(family=fam, note=NOTES[fam], noise=noise, prior_comment=prior)
    if lab["target"] == "silent":
        lab["must_call"], lab["must_not_call"] = ["stay_silent"], ["say"] + MEMORY_TOOLS
    else:
        lab["must_call"], lab["must_not_call"] = ["say"], ["stay_silent"] + MEMORY_TOOLS
    return {"family": fam, "now": now.isoformat(), "blocks": blocks, "label": lab,
            "desktop": desktop_state(events, now, rng), "hash": shash(blocks)}


def shash(blocks):
    """Hash without clock times, so the same scenario at another hour still counts as a duplicate."""
    import re
    s = re.sub(r"\d\d:\d\d:\d\d", "T", "\n".join(blocks))
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def pick_family(rng, silent_share=0.55):
    if rng.random() < silent_share:
        return rng.choice(SILENT_FAMILIES)
    return rng.choice(SPEAK_FAMILIES + OPTIONAL_FAMILIES)


# ---------------------------------------------------------------- long context
LONG_BUCKETS = [(8192, 0.35), (16384, 0.30), (32768, 0.25), (65536, 0.10)]
LONG_FAMILIES = ["pet_clicked", "meeting", "focus_typing", "idle_return_long", "build_fail_repeat", "game_fullscreen",
                 "switch_spam", "video_fullscreen", "browsing_calm", "build_fixed"]


def long_target(rng):
    r, acc = rng.random(), 0
    for tok, w in LONG_BUCKETS:
        acc += w
        if r <= acc:
            return max(8000, min(65536, int(tok * rng.uniform(0.9, 1.1))))
    return 65536


def _routine(rng, t):
    """A chunk of ordinary activity with noise; returns events and the new time cursor."""
    out = []
    k = rng.random()
    if k < 0.3:
        app, title, f = editor(rng); out.append(_switch(t, app, title))
        for _ in range(rng.randint(1, 6)):
            t += rng.randint(20, 200); out.append(_typing(t, rng))
        if rng.random() < 0.3:
            t += rng.randint(5, 60); out.append(ev(t, "build", tool=BUILD_TOOLS[f], result=rng.choice(["ok", "failed"]), errors=rng.randint(0, 4)))
    elif k < 0.5:
        app, title = rng.choice(BROWSE); out.append(_switch(t, app, title))
        for _ in range(rng.randint(1, 5)):
            t += rng.randint(20, 150); out.append(ev(t, "scroll", rate=rng.choice(["slow", "medium", "fast"])))
    elif k < 0.65:
        for _ in range(rng.randint(5, 20)):
            t += rng.randint(1, 5); out.append(_switch(t, *rng.choice(BROWSE + CHAT + OFFICE)))
    elif k < 0.75:
        out.append(_switch(t, *rng.choice(CHAT))); t += rng.randint(5, 60); out.append(ev(t, "notification", app=rng.choice(CHAT)[0]))
    elif k < 0.85:
        t += rng.randint(60, 900); out.append(ev(t, "idle", **{"for": f"{rng.randint(60, 900)}s"}))
        t += rng.randint(60, 900); out.append(ev(t, "return", away=f"{rng.randint(1, 15)}m"))
    elif k < 0.92:
        app, title = rng.choice(MUSIC); out.append(ev(t, "media", state=rng.choice(["playing", "paused"]), type="music", app=app, title=title))
    else:
        out.append({**_switch(t - rng.randint(3600, 20000), *rng.choice(BROWSE + OFFICE)), "late": "yes"})
    return out, t + rng.randint(5, 120)


def make_long(fam, level, rng, target):
    """Long log: routine history (with an earlier, already-past copy of some families as decoys) then the final segment."""
    now = random_now(rng)
    assert fam in LONG_FAMILIES
    seg = _shift(fam_events(fam, rng)[0])
    seg_lines = render(seg, now)
    seg_tok = sum(count_tokens(x + "\n" for x in seg_lines))
    start = now + timedelta(seconds=seg[0]["dt"] - 60)
    hist, t, n_tok = [], 0, seg_tok + 40
    while n_tok < target:
        chunk = []
        for _ in range(40):
            evs, t = _routine(rng, t)
            chunk += evs
        hist += chunk
        n_tok += sum(count_tokens(x + "\n" for x in render(chunk, start)))
    # history runs forward from t=0; shift so it ends just before the final segment
    end = max(x["dt"] for x in hist if not x.get("late"))
    hist = [{**x, "dt": x["dt"] - end} for x in hist]
    hist_lines = render(hist, start)
    # trim lines from the front to land near the target
    counts = count_tokens(x + "\n" for x in hist_lines)
    total = sum(counts) + seg_tok + 40
    i = 0
    while total > target and i < len(counts) - 1:
        total -= counts[i]; i += 1
    hist_lines = hist_lines[i:]
    last = rng.choice([None, 20, 60, 120])
    block = event_block(hist_lines + seg_lines, now, last)
    n = count_tokens([block])[0]
    lab = label(fam, level)
    lab.update(family=fam, note=NOTES[fam] + "; only the last few events matter, the long history before them is routine",
               noise=True, prior_comment=None)
    if lab["target"] == "silent":
        lab["must_call"], lab["must_not_call"] = ["stay_silent"], ["say"] + MEMORY_TOOLS
    else:
        lab["must_call"], lab["must_not_call"] = ["say"], ["stay_silent"] + MEMORY_TOOLS
    teacher_view = event_block([f"... {len(hist_lines) - 40} earlier lines of routine activity omitted ..."] + hist_lines[-40:] + seg_lines, now, last)
    return {"family": fam, "now": now.isoformat(), "block": block, "tokens": n, "target_tokens": target,
            "teacher_view": teacher_view, "label": lab, "hash": shash([block])}


if __name__ == "__main__":
    rng = random.Random(3)
    for fam in SILENT_FAMILIES + SPEAK_FAMILIES + OPTIONAL_FAMILIES:
        s = make(fam, "normal", rng)
        print("==", fam, s["label"]["target"], s["label"]["reason"])
        print("\n".join(s["blocks"])[:600])
    lg = make_long("pet_clicked", "normal", rng, 16384)
    print("long", lg["tokens"], lg["target_tokens"], lg["teacher_view"][-500:])
