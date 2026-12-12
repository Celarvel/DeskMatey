"""P7 baseline + P8 quant comparison on the P0 harness (deterministic checks only; judge needs the teacher).

Pet set: eval/pet_p0.jsonl, prompt built with the student's own chat template (HF tokenizer, thinking off) and
sent as raw text to llama-server /completion on the RX 6600 (Vulkan0, governor cap 80).
Screen set: eval/screens_p0.jsonl if present; 448 thumbnail + OCR text, forced-choice group/class/state answer.

Usage: python p7_baseline.py [model_tag ...]   tags: F16 Q8_0 Q4_K_M Q4_0 (default all)
Writes results/p7_<tag>.jsonl (per item) and results/p7_summary.json.
"""
import base64, json, os, re, shutil, subprocess, sys, time, urllib.request
from collections import Counter, defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "deskmatey"))
from deskmatey import eval_p0
from transformers import AutoTokenizer
import psutil

R = os.environ.get("R", "J:/Agent/projects/deskmatey-preflight")
B, M = f"{R}/bin/llama-vulkan", f"{R}/models/gguf-mtp"
EV = os.path.join(os.path.dirname(__file__), "..", "..", "eval")
SYSPY = os.environ.get("SYSPY", shutil.which("python") or sys.executable)  # a Python with psutil; the governor runs there
GOV = [SYSPY, os.path.join(os.path.dirname(__file__), "..", "gpu_governor.py"), "--luid", os.environ.get("P7_LUID", "0x00019925"), "--cap", os.environ.get("P7_CAP", "80")]
PORT = int(os.environ.get("P7_PORT", 8292))
OUT = os.environ.get("P7_OUT", f"{R}/results")
os.makedirs(OUT, exist_ok=True)
DEVICE = os.environ.get("P7_DEVICE", "Vulkan0")
tok = AutoTokenizer.from_pretrained(f"{R}/models/Qwen3.5-0.8B")
try:
    from lingua import LanguageDetectorBuilder
    _det = LanguageDetectorBuilder.from_all_languages().with_preloaded_language_models().build()

    def lang_detect(s):
        if len(s) < 12:
            return None
        l = _det.detect_language_of(s)
        return l.iso_code_639_1.name.lower() if l else None
except Exception:
    lang_detect = None


def post(path, body, timeout=1800):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def start(tag, mm=False):
    log = open(f"{R}/logs/p7_server_{tag}_{mm}.log", "w")
    cmd = GOV + ["--", f"{B}/llama-server.exe", "-m", f"{M}/Qwen3.5-0.8B-{tag}.gguf", "--port", str(PORT), "-np", "1", "--no-webui",
                 "-c", "70000", "-fa", "on", "--device", DEVICE, "-ngl", "99", "--ctx-checkpoints", "4", "--cache-ram", "512"]
    if mm:
        cmd += ["--mmproj", f"{M}/mmproj-F16.gguf"]
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(300):
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)).get("status") == "ok":
                return p
        except Exception:
            time.sleep(1)
    raise RuntimeError("server failed")


def stop(p):
    for c in psutil.Process(p.pid).children(recursive=True):
        c.kill()
    p.kill(); p.wait(); time.sleep(2)


def prompt_of(it):
    msgs = [{"role": "system", "content": it["system"]}] + it["messages"]
    return tok.apply_chat_template(msgs, tools=it["tools"], add_generation_prompt=True, tokenize=False, enable_thinking=False)


def run_pet(tag):
    items = [json.loads(l) for l in open(f"{EV}/pet_p0.jsonl", encoding="utf-8")]
    out = open(f"{OUT}/p7_{tag}.jsonl", "w", encoding="utf-8")
    p = start(tag)
    try:
        for it in items:
            t0 = time.time()
            try:
                r = post("/completion", {"prompt": prompt_of(it), "n_predict": 200, "temperature": 0, "cache_prompt": False})
                turn = r["content"]; ptok = r["timings"]["prompt_n"]
            except Exception as e:
                turn, ptok = f"<error {e}>", None
            sc = eval_p0.score(it, turn, lang_detect)
            out.write(json.dumps({"id": it["id"], "kind": it["kind"], "lang": it["lang"], "silent_expected": it["expect"]["must_be_silent"],
                                  "turn": turn, "score": sc, "prompt_tokens": ptok, "s": round(time.time() - t0, 1)}, ensure_ascii=False) + "\n")
            out.flush()
    finally:
        stop(p); out.close()


SCREEN_Q = ("Look at this screen. Answer with one line of JSON only: {\"group\": one of [games, code, video, feeds, chat, work, other], "
            "\"class\": short class name, \"state\": short state}.")


def run_screens(tag):
    f = f"{EV}/screens_p0.jsonl"
    if not os.path.exists(f):
        return
    items = [json.loads(l) for l in open(f, encoding="utf-8")]
    out = open(f"{OUT}/p7_screens_{tag}.jsonl", "w", encoding="utf-8")
    p = start(tag, mm=True)
    try:
        for it in items:
            img = (it.get("images") or {}).get("448") or it.get("thumbs", {}).get("448") or it.get("thumb_448") or it.get("image_448") or it.get("path")
            if not img or not os.path.exists(img):
                continue
            ocr = (it.get("ocr_text") or "")[:1500]
            b64 = base64.b64encode(open(img, "rb").read()).decode()
            body = {"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/webp;base64," + b64}},
                                                              {"type": "text", "text": (f"OCR text of this screen:\n{ocr}\n\n" if ocr else "") + SCREEN_Q}]}],
                    "max_tokens": 80, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
            try:
                ans = post("/v1/chat/completions", body)["choices"][0]["message"]["content"]
            except Exception as e:
                ans = f"<error {e}>"
            m = re.search(r"\{.*\}", ans, re.S)
            try:
                j = json.loads(m.group(0)) if m else {}
            except Exception:
                j = {}
            g = str(j.get("group", "")).lower().strip(); c = str(j.get("class", "")).lower()
            out.write(json.dumps({"id": it.get("id"), "group": it.get("group"), "class": it.get("class"), "state": it.get("state"),
                                  "answer": ans[:300], "group_ok": g == str(it.get("group")).lower(),
                                  "class_ok": bool(it.get("class")) and str(it.get("class")).lower().split()[0] in c}, ensure_ascii=False) + "\n")
            out.flush()
    finally:
        stop(p); out.close()


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(c - h, 3), round(c + h, 3)]


def paired(base, other, key="pass"):
    """Discordant pairs vs the F16 run and an exact two-sided McNemar p-value."""
    from math import comb
    b = {r["id"]: bool(r["score"][key]) for r in base}; o = {r["id"]: bool(r["score"][key]) for r in other}
    ids = b.keys() & o.keys(); up = sum(1 for i in ids if o[i] and not b[i]); down = sum(1 for i in ids if b[i] and not o[i])
    n = up + down; pv = min(1.0, 2 * sum(comb(n, j) for j in range(min(up, down) + 1)) / 2 ** n) if n else 1.0
    return {"better": up, "worse": down, "mcnemar_p": round(pv, 4)}


def summarize():
    S = {}
    runs = {}
    for f in sorted(os.listdir(f"{R}/results")):
        m = re.match(r"p7_(screens_)?(.+)\.jsonl$", f)
        if not m:
            continue
        rows = [json.loads(l) for l in open(f"{R}/results/{f}", encoding="utf-8")]
        if not rows:
            continue
        key = ("screens_" if m.group(1) else "pet_") + m.group(2)
        if m.group(1):
            S[key] = {"n": len(rows), "group_acc": sum(r["group_ok"] for r in rows) / len(rows), "class_acc": sum(r["class_ok"] for r in rows) / len(rows)}
            continue
        agg = defaultdict(list)
        for r in rows:
            for k, v in r["score"].items():
                if v is not None:
                    agg[k].append(bool(v))
        bykind = defaultdict(list)
        for r in rows:
            bykind[r["kind"]].append(r["score"]["pass"])
        sil = [r for r in rows if r["silent_expected"] is not None]
        tp = sum(1 for r in sil if r["silent_expected"] and "stay_silent" in r["turn"])
        fp = sum(1 for r in sil if not r["silent_expected"] and "stay_silent" in r["turn"])
        fn = sum(1 for r in sil if r["silent_expected"] and "stay_silent" not in r["turn"])
        runs[m.group(2)] = rows
        S[key] = {"n": len(rows), **{k: round(sum(v) / len(v), 3) for k, v in agg.items()},
                  "ci95": {k: wilson(sum(agg[k]), len(agg[k])) for k in ("pass", "valid") if k in agg},
                  "pass_by_kind": {k: round(sum(v) / len(v), 3) for k, v in bykind.items()},
                  "silence_f1": round(2 * tp / max(1, 2 * tp + fp + fn), 3)}
    if "F16" in runs:
        for tag, rows in runs.items():
            if tag != "F16":
                S["pet_" + tag]["vs_F16"] = {k: paired(runs["F16"], rows, k) for k in ("pass", "valid")}
    json.dump(S, open(f"{R}/results/p7_summary.json", "w"), indent=1)
    print(json.dumps(S, indent=1))


if __name__ == "__main__":
    tags = sys.argv[1:] or ["F16", "Q8_0", "Q4_K_M", "Q4_0"]
    for t in tags:
        if t != "summary":
            run_pet(t); run_screens(t)
        summarize()
    print("P7_DONE")
