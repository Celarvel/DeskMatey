"""DeskMatey output contract (plan section 5): tool schemas, enums, parser and deterministic checks.

Shared by the pre-flight harness, the P9 dry run and the data generators.
"""
import json, re

MOODS = ["happy", "calm", "bored", "sleepy", "excited", "grumpy", "worried", "proud", "curious", "sad"]
SILENT_REASONS = ["busy", "focused", "repeat", "nothing_new", "late_spam"]
DETAIL = ["low", "high"]


def tools(animations):
    """OpenAI-style tool list in the order of plan section 5; callers may shuffle it."""
    f = lambda name, desc, props, req: {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": req}}}
    return [
        f("say", "Speech bubble, 1-2 sentences, in the user's language.", {"text": {"type": "string"}}, ["text"]),
        f("set_animation", "Play an animation.", {"name": {"type": "string", "enum": animations}}, ["name"]),
        f("set_mood", "Change persistent mood.", {"mood": {"type": "string", "enum": MOODS},
                                                  "intensity": {"type": "number", "minimum": 0, "maximum": 1}}, ["mood", "intensity"]),
        f("stay_silent", "Do nothing this turn.", {"reason": {"type": "string", "enum": SILENT_REASONS}}, ["reason"]),
        f("glance_desktop", "Text snapshot of the desktop right now.", {}, []),
        f("search_memory", "Search past activity.", {"query": {"type": "string"}, "period": {"type": "string"}}, ["query"]),
        f("open_memory", "Redacted text of one hit.", {"id": {"type": "string"}}, ["id"]),
        f("view_memory", "Thumbnail of one hit; the image arrives next turn.",
          {"id": {"type": "string"}, "detail": {"type": "string", "enum": DETAIL}}, ["id", "detail"]),
        f("view_latest", "Newest captures, oldest first.",
          {"frames": {"type": "integer", "minimum": 1, "maximum": 4}, "detail": {"type": "string", "enum": DETAIL}}, ["frames", "detail"]),
    ]


CALL_RE = re.compile(r"<tool_call>\s*<function=([\w]+)>(.*?)</function>\s*</tool_call>", re.S)
PARAM_RE = re.compile(r"<parameter=([\w]+)>\n?(.*?)\n?</parameter>", re.S)


def parse(text):
    """Parse one assistant turn in the Qwen3.5 XML tool format. Returns (calls, stray_text)."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    calls = [{"name": n, "arguments": {k: v.strip() for k, v in PARAM_RE.findall(body)}} for n, body in CALL_RE.findall(text)]
    stray = CALL_RE.sub("", text).strip()
    return calls, stray


def check_turn(text, animations, lang=None, lang_detect=None):
    """Deterministic checks (plan 7.1 step 4). Returns dict of booleans + reasons."""
    calls, stray = parse(text)
    r = {"parses": True, "enums_ok": True, "contract_ok": True, "silent": False, "says": 0,
         "sentences_ok": True, "lang_ok": None, "stray_text": bool(stray), "calls": [c["name"] for c in calls], "why": []}
    names = {t["function"]["name"] for t in tools(animations)}
    if "<tool_call>" in text and not calls:
        r["parses"] = False; r["why"].append("unparsed tool_call")
    for c in calls:
        a = c["arguments"]
        if c["name"] not in names:
            r["enums_ok"] = False; r["why"].append(f"unknown tool {c['name']}")
        elif c["name"] == "set_animation" and a.get("name") not in animations:
            r["enums_ok"] = False; r["why"].append(f"animation {a.get('name')}")
        elif c["name"] == "set_mood":
            try:
                ok = a.get("mood") in MOODS and 0 <= float(a.get("intensity", "x")) <= 1
            except ValueError:
                ok = False
            if not ok:
                r["enums_ok"] = False; r["why"].append("mood args")
        elif c["name"] == "stay_silent" and a.get("reason") not in SILENT_REASONS:
            r["enums_ok"] = False; r["why"].append("silent reason")
        elif c["name"] in ("view_memory", "view_latest") and a.get("detail") not in DETAIL:
            r["enums_ok"] = False; r["why"].append("detail")
    n = [c["name"] for c in calls]
    r["silent"] = "stay_silent" in n
    r["says"] = n.count("say")
    if r["silent"] and len(n) > 1:
        r["contract_ok"] = False; r["why"].append("stay_silent with other calls")
    if r["says"] > 1:
        r["contract_ok"] = False; r["why"].append("more than one say")
    if not calls and stray:
        r["contract_ok"] = False; r["why"].append("plain text, no tool")
    for c in calls:
        if c["name"] == "say":
            s = c["arguments"].get("text", "")
            k = len([x for x in re.split(r"(?<=[.!?。！？])\s*", s) if x.strip()])
            if k > 2 or len(s) > 280:
                r["sentences_ok"] = False; r["why"].append(f"say too long ({k} sentences, {len(s)} chars)")
            if lang and lang_detect:
                got = lang_detect(s)
                r["lang_ok"] = (got is None) or got == lang
                if r["lang_ok"] is False:
                    r["why"].append(f"language {got} != {lang}")
    r["valid"] = r["parses"] and r["enums_ok"] and r["contract_ok"]
    return r


def assistant_message(calls, content=""):
    """Build an assistant message with tool_calls for apply_chat_template."""
    return {"role": "assistant", "content": content,
            "tool_calls": [{"type": "function", "function": {"name": n, "arguments": a}} for n, a in calls]}


if __name__ == "__main__":
    t = "<tool_call>\n<function=say>\n<parameter=text>\nHi there!\n</parameter>\n</function>\n</tool_call>"
    print(json.dumps(check_turn(t, ["idle", "wave"]), indent=1))
