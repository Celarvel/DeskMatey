"""Turn public MIT screen datasets into DeskMatey thumbnails + partial labels (no teacher).

GUI-360 test images (Word, Excel, PowerPoint) -> train/test by task id (8% test).
AgentNet images already on disk (J:/Agent/cache/emb-eval/agentnet/img) -> eval only (they are BetterRecall's held-out set).
Each image: WebP q70 at widths 448 and 896 (BetterRecall thumb encoder: resize to WebP q70). Labels are partial
screen cards (group, class, app, split); the teacher fills activity, details and text_hint later.

Usage: python public_screens.py [--per-app 2500]
"""
import argparse, hashlib, json, os, random, zlib
from concurrent.futures import ProcessPoolExecutor
from PIL import Image

OUT = "J:/Agent/projects/deskmatey-data/screens/public"
G360 = "J:/Agent/cache/deskmatey/gui360/image"
AGN = "J:/Agent/cache/emb-eval/agentnet/img"
CLASS = {"excel": ("work", "spreadsheet", "Excel"), "word": ("work", "document", "Word"), "ppt": ("work", "slides", "PowerPoint")}


def thumbs(args):
    src, rid, sub = args
    try:
        im = Image.open(src).convert("RGB")
        out = {}
        for w in (448, 896):
            h = round(im.height * w / im.width)
            p = f"{OUT}/{sub}/{w}/{rid}.webp"
            if not os.path.exists(p):
                im.resize((w, h), Image.LANCZOS).save(p, "WEBP", quality=70)
            out[str(w)] = p
        return rid, out, im.size
    except Exception as e:
        return rid, None, str(e)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per-app", type=int, default=2500); a = ap.parse_args()
    jobs, labels = [], []
    rnd = random.Random(0)
    for app, (grp, cls, name) in CLASS.items():
        files = []
        for root, _, fs in os.walk(f"{G360}/{app}"):
            files += [os.path.join(root, f) for f in fs if f.lower().endswith((".png", ".jpg", ".jpeg"))]
        files.sort(); rnd.shuffle(files)
        for f in files[: a.per_app]:
            task = os.path.basename(os.path.dirname(f))
            split = "test" if zlib.crc32(task.encode()) % 100 < 8 else "train"
            rid = "g360_" + hashlib.sha1(f.encode()).hexdigest()[:16]
            jobs.append((f, rid, "gui360")); labels.append({"id": rid, "source": "GUI-360", "src": f, "task": task, "group": grp,
                                                            "class": cls, "app": name, "state": None, "split": split})
    for f in sorted(os.listdir(AGN)) if os.path.isdir(AGN) else []:
        rid = "agn_" + os.path.splitext(f)[0][:16]
        jobs.append((f"{AGN}/{f}", rid, "agentnet")); labels.append({"id": rid, "source": "AgentNet", "src": f"{AGN}/{f}", "group": None,
                                                                     "class": None, "app": None, "split": "eval_only"})
    for sub in ("gui360", "agentnet"):
        for w in (448, 896):
            os.makedirs(f"{OUT}/{sub}/{w}", exist_ok=True)
    by_id = {l["id"]: l for l in labels}
    with ProcessPoolExecutor(6) as ex:
        for rid, out, size in ex.map(thumbs, jobs, chunksize=16):
            if out:
                by_id[rid].update(thumbs=out, size=list(size))
            else:
                by_id[rid]["error"] = size
    with open(f"{OUT}/labels.jsonl", "w", encoding="utf-8") as f:
        for l in labels:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    c = {}
    for l in labels:
        k = (l["source"], l.get("class"), l["split"], "error" in l); c[str(k)] = c.get(str(k), 0) + 1
    json.dump(c, open(f"{OUT}/counts.json", "w"), indent=1); print(json.dumps(c, indent=1))


if __name__ == "__main__":
    main()
