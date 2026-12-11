"""P2 (dev-PC proxy), P3, P4, P5, P6-recall with llama.cpp (Vulkan build). Writes results/server.json.

GPU runs use Vulkan0 (RX 6600) under gpu_governor (cap 80). P2/P4/P5 run on the CPU with -t 4 to mimic the
Optiplex (MTP is reported broken on Vulkan, and the Optiplex is CPU-only).
"""
import json, os, re, subprocess, sys, time, urllib.request, random
import psutil

R = os.environ.get("R", "J:/Agent/projects/deskmatey-preflight")
B = f"{R}/bin/llama-vulkan"; M = f"{R}/models/gguf-mtp"
GOV = [sys.executable, os.path.join(os.path.dirname(__file__), "..", "gpu_governor.py"), "--luid", "0x00019925", "--cap", "80"]
OUTF = f"{R}/results/server.json"
RES = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
PORT = 8291
WIKI = open(f"{R}/evaltext/wiki.txt", encoding="utf-8").read()


def save():
    json.dump(RES, open(OUTF, "w"), indent=1)


def post(path, body, timeout=900):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


class Server:
    def __init__(self, args, gpu, log):
        cmd = [f"{B}/llama-server.exe", "--port", str(PORT), "-np", "1", "--no-webui"] + args
        cmd += ["--device", "Vulkan0", "-ngl", "99"] if gpu else ["--device", "none", "-ngl", "0", "-t", "4"]
        self.log = open(log, "w")
        self.p = subprocess.Popen((GOV + ["--"] if gpu else []) + cmd, stdout=self.log, stderr=subprocess.STDOUT)
        self.peak = 0
        for _ in range(300):
            try:
                if json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)).get("status") == "ok":
                    return
            except Exception:
                time.sleep(1)
        raise RuntimeError("server did not start: " + open(log).read()[-800:])

    def rss_mb(self):
        procs = [psutil.Process(self.p.pid)] + psutil.Process(self.p.pid).children(recursive=True)
        v = max((p.memory_info().rss for p in procs if "llama-server" in p.name()), default=0) / 2**20
        self.peak = max(self.peak, v); return v

    def stop(self):
        for c in psutil.Process(self.p.pid).children(recursive=True):
            c.kill()
        self.p.kill(); self.p.wait(); self.log.close(); time.sleep(2)


def tokens(text):
    return post("/tokenize", {"content": text})["tokens"]


def prefix_text(n_tokens):
    t = WIKI[: n_tokens * 6]
    ids = tokens(t)[:n_tokens]
    return post("/detokenize", {"tokens": ids})["content"]


def p3():
    """8 appended turns on a 20K static prefix; prompt tokens processed per turn."""
    s = Server(["-m", f"{M}/Qwen3.5-0.8B-Q4_0.gguf", "-c", "32768", "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on",
                "--ctx-checkpoints", "4", "--cache-ram", "256"], gpu=True, log=f"{R}/logs/p3.log")
    try:
        pre = "<|im_start|>system\nYou are Pip, a desktop pet. Event log follows.\n" + prefix_text(20000) + "<|im_end|>\n"
        conv, rows = pre, []
        for k in range(8):
            conv += f"<|im_start|>user\n[event {k}] app switch to editor<|im_end|>\n<|im_start|>assistant\n"
            r = post("/completion", {"prompt": conv, "n_predict": 24, "cache_prompt": True, "temperature": 0})
            conv += r["content"] + "<|im_end|>\n"
            rows.append({"turn": k, "prompt_n": r["timings"]["prompt_n"], "prompt_ms": round(r["timings"]["prompt_ms"]), "rss_mb": round(s.rss_mb())})
        RES["P3_append_only"] = {"rows": rows, "pass": all(x["prompt_n"] < 500 for x in rows[1:])}
    finally:
        s.stop()
    save()


def p6_recall():
    """Passkey recall at 16K and 30K, 5 depths, KV f16 / q8_0 / q4_0, F16 weights."""
    out = {}
    for kv in ["f16", "q8_0", "q4_0"]:
        s = Server(["-m", f"{M}/Qwen3.5-0.8B-F16.gguf", "-c", "32768", "-ctk", kv, "-ctv", kv, "-fa", "on"], gpu=True, log=f"{R}/logs/p6_{kv}.log")
        try:
            hits, n = 0, 0
            for L in [16000, 30000]:
                filler = prefix_text(L)
                for d in [0.1, 0.3, 0.5, 0.7, 0.9]:
                    key = str(random.Random(int(L * d)).randint(10000, 99999))
                    cut = int(len(filler) * d)
                    doc = filler[:cut] + f"\nThe secret pass key is {key}. Remember it.\n" + filler[cut:]
                    p = f"<|im_start|>user\n{doc}\n\nWhat is the secret pass key? Answer with the number only.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                    r = post("/completion", {"prompt": p, "n_predict": 12, "temperature": 0, "cache_prompt": False})
                    hits += key in r["content"]; n += 1
            out[kv] = {"recall": f"{hits}/{n}"}
        finally:
            s.stop()
    RES["P6_recall"] = out; save()


def p2_p4_cpu():
    """CPU (-t 4): peak RSS with/without mmproj at 32K q4_0 KV (P2 proxy); MTP draft 0-3 tok/s + acceptance (P4)."""
    img = f"{R}/p9/probe.png"
    out = {}
    for mm in [False, True]:
        args = ["-m", f"{M}/Qwen3.5-0.8B-Q4_0.gguf", "-c", "32768", "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on",
                "--ctx-checkpoints", "4", "--cache-ram", "256"] + (["--mmproj", f"{M}/mmproj-F16.gguf", "--no-mmproj-offload"] if mm else [])
        s = Server(args, gpu=False, log=f"{R}/logs/p2_{mm}.log")
        try:
            post("/completion", {"prompt": prefix_text(8000), "n_predict": 64, "temperature": 0})
            s.rss_mb()
            if mm and os.path.exists(img):
                import base64
                b64 = base64.b64encode(open(img, "rb").read()).decode()
                post("/v1/chat/completions", {"messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}, {"type": "text", "text": "What is this?"}]}],
                    "max_tokens": 32})
                s.rss_mb()
            out["mmproj" if mm else "text_only"] = {"peak_rss_mb": round(s.peak), "pass_lt_1gb": s.peak < 1024}
        finally:
            s.stop()
    RES["P2_memory_devpc_proxy"] = out; save()

    p4 = {}
    q = "<|im_start|>user\nWrite a short friendly note to a programmer who has been coding for 6 hours.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    ref = None
    for n in [0, 1, 2, 3]:
        args = ["-m", f"{M}/Qwen3.5-0.8B-Q4_0.gguf", "-c", "8192"] + (["--spec-type", "draft-mtp", "--spec-draft-n-max", str(n)] if n else [])
        try:
            s = Server(args, gpu=False, log=f"{R}/logs/p4_{n}.log")
        except Exception as e:
            p4[f"draft_{n}"] = {"error": str(e)[-300:]}; continue
        try:
            r = post("/completion", {"prompt": q, "n_predict": 160, "temperature": 0, "cache_prompt": False})
            t = r["timings"]; txt = r["content"]
            ref = ref or txt
            p4[f"draft_{n}"] = {"tok_s": round(t["predicted_per_second"], 2), "prompt_tok_s": round(t["prompt_per_second"], 1),
                                "draft_n": t.get("draft_n"), "draft_accepted": t.get("draft_n_accepted"),
                                "same_as_no_mtp": txt == ref}
        finally:
            s.stop()
    RES["P4_mtp_cpu_t4"] = p4; save()


def p5():
    """Image encode time on CPU -t 4 at 112/448/1024 max tokens, 1920x1080 input."""
    from PIL import Image, ImageDraw
    big = f"{R}/p5_1080p.png"
    if not os.path.exists(big):
        im = Image.new("RGB", (1920, 1080), (25, 25, 32)); d = ImageDraw.Draw(im)
        for k in range(40):
            d.text((20, 20 + k * 26), f"line {k}: build failed in module_{k}.py - expected int, got str", fill=(200, 200, 200))
        im.save(big)
    out = {}
    for mt in [112, 448, 1024]:
        o = subprocess.run([f"{B}/llama-mtmd-cli.exe", "-m", f"{M}/Qwen3.5-0.8B-Q4_0.gguf", "--mmproj", f"{M}/mmproj-F16.gguf",
                            "--image", big, "-p", "Describe.", "-n", "1", "--device", "none", "-ngl", "0", "-t", "4",
                            "--no-mmproj-offload", "--image-max-tokens", str(mt)], capture_output=True, text=True, timeout=900)
        log = o.stdout + o.stderr
        enc = re.search(r"image slice encoded in (\d+) ms", log) or re.search(r"encoded in (\d+) ms", log)
        ntok = re.search(r"n_tokens\s*=\s*(\d+)", log) or re.search(r"(\d+) tokens", log)
        out[str(mt)] = {"encode_ms": int(enc.group(1)) if enc else None, "tokens": int(ntok.group(1)) if ntok else None, "rc": o.returncode,
                        "log_tail": log[-400:] if not enc else ""}
    RES["P5_image_encode_cpu_t4"] = out; save()


if __name__ == "__main__":
    for f in sys.argv[1:] or ["p3", "p6_recall", "p2_p4_cpu", "p5"]:
        try:
            globals()[f]()
        except Exception as e:
            RES[f + "_error"] = repr(e)[:800]; save()
        print(f, "done", flush=True)
    print("SERVER_DONE")
