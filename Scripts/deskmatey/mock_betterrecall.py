"""Mock of the BetterRecall public pipe (plan section 4) and of the pet's own desktop glance.

search/get/thumb replies follow the pipe's line protocol ({"ok":true,"data":...} or {"ok":false,"error":...}).
tool_result() turns a reply into the tool message the model sees, including `unavailable` and `locked`.
Text is pre-redacted the way BetterRecall stores it: [EMAIL], [NAME], [PHONE], [ADDRESS], [CARD], [TOKEN].
Usage: import it; python mock_betterrecall.py prints a few samples.
"""
import json, random
from datetime import datetime, timedelta

# key | English user intent | app | window title | OCR text lines (;)
_TOPICS = """
build_error|ask what the error was in the terminal|WindowsTerminal.exe|cargo build - deskmatey|error[E0308]: mismatched types;--> src/pet/state.rs:142:17;expected `u32`, found `i64`;error: could not compile `deskmatey` due to 1 previous error
pr_review|ask which pull request they were reviewing|chrome.exe|Fix idle timer drift #412 - Pull request|[NAME] requested changes;Idle timer drifts after sleep resume;Files changed 4 +38 -12;Comment from [NAME]: can we add a test for resume?
recipe|ask about the recipe they looked at|firefox.exe|Easy lentil soup - recipe|Ingredients: 1 cup red lentils, 1 onion, 2 carrots;Simmer 25 minutes;Serves 4;Saved by [EMAIL]
flight|ask when their flight was that they looked up|msedge.exe|Booking confirmation - flights|Passenger: [NAME];Departure 07:45 gate B12;Booking ref [TOKEN];Contact [PHONE]
budget|ask what the total was in the budget spreadsheet|EXCEL.EXE|household_budget_december.xlsx - Excel|Rent 850;Groceries 310;Utilities 96;Total 1,256;Card ending [CARD]
meeting_notes|ask what was decided in the meeting|Teams.exe|Weekly sync | Microsoft Teams|Transcript: [NAME]: let's move the release to Friday;[NAME]: QA needs two more days;Action: [NAME] updates the changelog
article|ask about the article they were reading|chrome.exe|Why sleep matters for memory - article|Sleep helps move short-term memories into long-term storage;Adults need 7-9 hours;Screens before bed delay sleep
email_draft|ask what they wrote in that email draft|OUTLOOK.EXE|RE: invoice question - Message|To: [EMAIL];Hi [NAME], thanks for the quick reply;The invoice total should be 420, not 480;Best, [NAME]
video|ask what the video they watched was about|chrome.exe|How to fix a squeaky door - video|Video paused at 04:12;Step 3: spray the hinge pin;Comments 1.2K
game_session|ask how long they played the game|steam.exe|Steam - Library|Last played: yesterday;Play time this week: 6.4 hours;Achievement unlocked: First Harvest
design_doc|ask what the design doc said about the save format|WINWORD.EXE|save-format-v2.docx - Word|Save files move from JSON to a binary format;Version byte first;Owner: [NAME];Review by [EMAIL]
chat|ask what their friend said about the weekend plan|Discord.exe|#weekend-plans - Discord|[NAME]: hiking on Saturday?;[NAME]: only if it doesn't rain;[NAME]: meet at [ADDRESS] at 9
shopping|ask which headphones they were comparing|chrome.exe|Compare wireless headphones|Model A 30h battery, 199;Model B 24h battery, 149;Ship to [ADDRESS]
homework|ask which math problem they were stuck on|Acrobat.exe|calculus_sheet_5.pdf - Adobe Acrobat|Problem 4: integrate x * e^x dx;Hint: integration by parts;Due Friday
password_reset|ask what that security email said|OUTLOOK.EXE|Your password was changed - Message|Hi [NAME], your password was changed;If this wasn't you, contact [EMAIL];Reset code [TOKEN]
""".strip()

PERIODS = ["today", "yesterday", "this morning", "this afternoon", "last night", "last week", "past hour"]


def topics():
    out = []
    for line in _TOPICS.splitlines():
        key, intent, app, title, text = line.split("|", 4)
        out.append({"key": key, "intent": intent, "app": app, "title": title, "lines": text.split(";")})
    return out


TOPICS = topics()


def _id(t, rng):
    return "cap_" + t.strftime("%Y%m%d_%H%M%S") + "_" + "%04x" % rng.randrange(65536)


def _when(now, period, rng):
    back = {"today": (0.2, 8), "yesterday": (14, 34), "this morning": (2, 6), "this afternoon": (0.5, 4),
            "last night": (10, 16), "last week": (48, 160), "past hour": (0.05, 1)}.get(period, (1, 30))
    return now - timedelta(hours=rng.uniform(*back))


def search(topic, period, now, rng, n=None):
    """Reply to `search <json>`: 1-4 hits, one matches the topic, others are nearby noise. Returns (reply, match_id)."""
    n = rng.choice([1, 2, 3, 3, 4]) if n is None else n
    hits, match = [], None
    for i in range(n):
        t = topic if i == 0 else rng.choice(TOPICS)
        ts = _when(now, period, rng)
        hits.append({"id": _id(ts, rng), "time": ts.strftime("%Y-%m-%dT%H:%M:%S"), "app": t["app"], "title": t["title"],
                     "snippet": " ".join(t["lines"][:2])[:160]})
        match = match or hits[-1]["id"]
    hits.sort(key=lambda h: h["time"], reverse=True)
    return {"ok": True, "data": {"hits": hits}}, match


def no_hits():
    return {"ok": True, "data": {"hits": []}}


def get(hit, topic):
    """Reply to `get <id>`: the redacted OCR text (or transcript) of one capture."""
    kind = "transcript" if topic["lines"][0].startswith("Transcript") else "ocr"
    return {"ok": True, "data": {"id": hit["id"], "time": hit["time"], "app": hit["app"], "title": hit["title"],
                                 "kind": kind, "text": "\n".join(topic["lines"])}}


def find(reply, hit_id):
    return next(h for h in reply["data"]["hits"] if h["id"] == hit_id)


def thumb(hit, width=448, thumbnails_on=True):
    """Reply to `thumb <id> [w]`. The image itself is not mocked here; text-only data uses `thumbnails off`."""
    if not thumbnails_on:
        return {"ok": False, "error": "Thumbnails are disabled."}
    return {"ok": True, "data": {"id": hit["id"], "width": width, "format": "webp", "image_ref": "thumb:" + hit["id"]}}


LOCKED = {"ok": False, "error": "Store is locked."}
UNAVAILABLE = None  # no pipe: BetterRecall not installed or IPC off


def tool_result(reply):
    """The tool message content the app hands the model."""
    if reply is None:
        return json.dumps({"error": "unavailable"})
    if not reply["ok"]:
        return json.dumps({"error": "locked" if "locked" in reply["error"] else "unavailable"})
    return json.dumps(reply["data"], ensure_ascii=False)


def desktop_snapshot(s):
    """Text glance the app builds from its own hooks. s: dict from scenarios.desktop_state()."""
    lines = [f'foreground: {s["app"]} "{s["title"]}"',
             "recent: " + (", ".join(f"{a} ({m} min ago)" for a, m in s["recent"]) or "none"),
             f'idle: {s["idle_s"]} s', f'typing: {s["typing"]}, mouse: {s["mouse"]}',
             f'media: {s["media"]}', f'fullscreen: {"yes" if s["fullscreen"] else "no"}',
             f'local time: {s["time"]}']
    return "\n".join(lines)


if __name__ == "__main__":
    rng = random.Random(1)
    now = datetime(2026, 12, 10, 23, 41)
    t = rng.choice(TOPICS)
    r, m = search(t, "yesterday", now, rng)
    print(tool_result(r))
    print(tool_result(get(find(r, m), t)))
    print(tool_result(thumb(find(r, m), thumbnails_on=False)), tool_result(LOCKED), tool_result(UNAVAILABLE))
