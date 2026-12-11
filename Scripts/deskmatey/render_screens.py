"""Render licence-clean synthetic desktop screens with partial screen cards (plan section 7.3).

Own HTML templates in headless Chromium, CPU only. Output per image: WebP q70 at 448 and 896 px wide
(plus 320 and 1280 for ~10%), a labels.jsonl row per image, and 2-4 motion frames for ~10%.

Usage (venv K:\\cache\\deskmatey\\venv):
  python render_screens.py run --count 8000 --workers 6          # resumable, skips finished shards
  python render_screens.py eval                                    # writes eval/screens_p0.jsonl from finished shards
  python render_screens.py sample --n 40 --out K:\\scratch\\x      # quick look, full-res PNGs, no shards
"""
import argparse
import hashlib
import io
import json
import os
import random
import shutil
import sys
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from screens_text import LANGS, ui, weekday  # noqa: E402
from screens_html import TAXONOMY, APPS, GAME_GENRES, Ctx, tpl_game, ic, E  # noqa: E402
from screens_code import SNIPPETS  # noqa: E402
import screens_apps as A  # noqa: E402
import screens_apps2 as B  # noqa: E402
from screens_js import JS  # noqa: E402

ROOT = Path(r"J:\Agent\projects\deskmatey-data\screens\rendered")
SCRATCH = Path(r"K:\scratch\deskmatey-render")
EVAL_OUT = Path(r"E:\DeskMatey\eval\screens_p0.jsonl")
MASTER = "deskmatey-rendered-v1"
SHARD = 1000
TEST_FRAC = 0.08
MOTION_P = 0.45     # chance to render frames when the template supports motion
EXTRA_P = 0.10      # chance to also keep 320 and 1280 thumbs
LIVE_GAMES = {"Ironveil Protocol", "Blockhollow", "Gem Cascade", "Nitro Ribbon", "Saltmarch"}

CODE_SNIP = {"editor", "terminal", "diff", "debugger"}
TEMPLATES = {
    ("code", "editor"): ("code_editor", lambda c, sn: A.tpl_code_editor(c, sn)),
    ("code", "terminal"): ("code_terminal", lambda c, sn: A.tpl_code_terminal(c, sn)),
    ("code", "diff"): ("code_diff", lambda c, sn: A.tpl_code_diff(c, sn)),
    ("code", "debugger"): ("code_debugger", lambda c, sn: A.tpl_code_debugger(c, sn)),
    ("code", "notebook"): ("code_notebook", lambda c, sn: A.tpl_code_notebook(c, sn)),
    ("video", "long"): ("video_long", lambda c, sn: A.tpl_video_long(c)),
    ("video", "short"): ("video_short", lambda c, sn: A.tpl_video_short(c)),
    ("video", "livestream"): ("video_live", lambda c, sn: A.tpl_video_live(c)),
    ("video", "video_call"): ("video_call", lambda c, sn: A.tpl_video_call(c)),
    ("feeds", "social"): ("feed_social", lambda c, sn: A.tpl_feed_social(c)),
    ("feeds", "forum"): ("feed_forum", lambda c, sn: A.tpl_feed_forum(c)),
    ("feeds", "news"): ("feed_news", lambda c, sn: A.tpl_feed_news(c)),
    ("feeds", "shopping"): ("feed_shop", lambda c, sn: A.tpl_feed_shop(c)),
    ("chat", "text_chat"): ("chat_text", lambda c, sn: B.tpl_chat_text(c)),
    ("chat", "call"): ("chat_call", lambda c, sn: B.tpl_chat_call(c)),
    ("chat", "dms"): ("chat_dms", lambda c, sn: B.tpl_chat_dms(c)),
    ("chat", "server_list"): ("chat_servers", lambda c, sn: B.tpl_chat_servers(c)),
    ("work", "document"): ("work_doc", lambda c, sn: B.tpl_work_doc(c)),
    ("work", "spreadsheet"): ("work_sheet", lambda c, sn: B.tpl_work_sheet(c)),
    ("work", "slides"): ("work_slides", lambda c, sn: B.tpl_work_slides(c)),
    ("work", "email"): ("work_email", lambda c, sn: B.tpl_work_email(c)),
    ("work", "pdf"): ("work_pdf", lambda c, sn: B.tpl_work_pdf(c)),
    ("work", "design"): ("work_design", lambda c, sn: B.tpl_work_design(c)),
    ("work", "file_manager"): ("work_files", lambda c, sn: B.tpl_work_files(c)),
    ("work", "settings"): ("work_settings", lambda c, sn: B.tpl_work_settings(c)),
    ("other", "music_player"): ("music", lambda c, sn: B.tpl_music(c)),
    ("other", "desktop"): ("desktop", lambda c, sn: B.tpl_desktop(c)),
    ("other", "installer"): ("installer", lambda c, sn: B.tpl_installer(c)),
    ("other", "search"): ("search", lambda c, sn: B.tpl_search(c)),
}
for g in GAME_GENRES:
    TEMPLATES[("games", g)] = ("game", lambda c, sn: tpl_game(c))

CLASSES = [(g, k) for g, ks in TAXONOMY.items() for k in ks]
CLASS_W = [1.4 if g == "games" else 1.0 for g, _ in CLASSES]


def h01(s):
    return int(hashlib.sha1(s.encode()).hexdigest()[:12], 16) / float(16 ** 12)


def _test_sources():
    """Held-out source per class: one app (code: one snippet) chosen by hash, never used for training."""
    test = {}
    for g, k in CLASSES:
        if k in CODE_SNIP:
            ids = [s["id"] for s in SNIPPETS]
            test[k] = min(ids, key=lambda x: h01(f"{MASTER}|snip|{x}"))
        else:
            apps = [a for a in APPS[k] if a not in LIVE_GAMES]
            test[k] = min(apps, key=lambda a: h01(f"{MASTER}|{k}|{a}")) if len(APPS[k]) > 1 else None
    return test


TEST_SRC = _test_sources()
# Names shared by several classes (chat apps) stay out of training everywhere once held out anywhere.
TEST_NAMES = {v for k, v in TEST_SRC.items() if v and k not in CODE_SNIP}


def make_spec(idx):
    r = random.Random(f"{MASTER}:{idx}")
    g, k = r.choices(CLASSES, weights=CLASS_W)[0]
    state = r.choice(TAXONOMY[g][k])
    is_test = r.random() < TEST_FRAC
    ts = TEST_SRC[k]
    snippet = None
    if k in CODE_SNIP:
        ids = [s["id"] for s in SNIPPETS]
        snippet = ts if is_test else r.choice([x for x in ids if x != ts])
        app = r.choice(APPS[k])
        source = snippet
    else:
        if ts is None:  # single-app classes (desktop): split by content seed instead
            app = APPS[k][0]
        else:
            app = ts if is_test else r.choice([a for a in APPS[k] if a not in TEST_NAMES])
        source = app
    lang = r.choices(LANGS, weights=[2] + [1] * (len(LANGS) - 1))[0]
    res = r.choices([(1920, 1080), (2560, 1440), (1366, 768)], weights=[50, 25, 25])[0]
    dpr = {1920: r.choice([1, 1, 1.25]), 2560: r.choice([1, 1.25, 1.5]), 1366: 1}[res[0]]
    return dict(idx=idx, id=f"rs{idx:06d}", group=g, cls=k, state=state, app=app, snippet=snippet, source=source,
                split="test" if is_test else "train", lang=lang, theme=r.choice(["light", "dark"]), res=res, dpr=dpr,
                maximized=r.random() < 0.65, seed=r.randint(1, 2**31 - 1), layout=r.randint(0, 2),
                motion_roll=r.random(), nframes=r.randint(2, 4), extra_sizes=r.random() < EXTRA_P,
                scroll_rate=r.uniform(120, 700))


# ---------------------------------------------------------------- page assembly

FONTS = {"zh": "'Microsoft YaHei UI','Microsoft YaHei'", "ja": "'Yu Gothic UI','Meiryo UI'", "ko": "'Malgun Gothic'"}

PAGE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%;overflow:hidden;background:#000}
body{font-family:var(--font);font-size:14px;color:var(--fg)}
ul{padding:0}
.ic{font-family:'Segoe Fluent Icons','Segoe MDL2 Assets';font-style:normal;font-weight:normal;line-height:1;display:inline-block;vertical-align:middle}
.row{display:flex;align-items:center}.col{display:flex;flex-direction:column}.f1{flex:1;min-width:0;min-height:0}
.mut{color:var(--mut)}.ell{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.av{border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#fff;font-weight:600;flex:none}
canvas.k{display:block;width:100%;height:100%}
.btn{display:inline-block}
#wall{position:absolute;inset:0}
.win{position:absolute;display:flex;flex-direction:column;background:var(--bg);overflow:hidden}
.win.float{border-radius:8px;box-shadow:0 12px 40px rgba(0,0,0,.45);border:1px solid rgba(128,128,128,.35)}
.tbar{height:32px;display:flex;align-items:center;flex:none;background:var(--s3);color:var(--fg);font-size:12px}
.tbar .wb{width:46px;height:100%;display:flex;align-items:center;justify-content:center;font-size:10px}
.content{position:relative;flex:1;min-height:0;overflow:hidden}
.btabs{height:40px;display:flex;align-items:flex-end;background:var(--s3);flex:none;padding-left:8px;gap:2px}
.btab{height:32px;width:220px;display:flex;align-items:center;gap:8px;padding:0 10px;font-size:12px;border-radius:8px 8px 0 0;color:var(--mut)}
.btab.on{background:var(--s1);color:var(--fg)}
.btab .fav{width:14px;height:14px;border-radius:4px;flex:none}
.btool{height:42px;display:flex;align-items:center;gap:14px;padding:0 12px;background:var(--s1);border-bottom:1px solid var(--bd);flex:none;font-size:14px}
.addr{flex:1;height:30px;border-radius:15px;background:var(--bg);display:flex;align-items:center;gap:8px;padding:0 14px;font-size:13.5px}
#taskbar{position:absolute;left:0;right:0;bottom:0;height:48px;display:flex;align-items:center;background:var(--tb);backdrop-filter:blur(20px);border-top:1px solid rgba(128,128,128,.25);color:var(--fg)}
#taskbar .mid{position:absolute;left:50%;transform:translateX(-50%);display:flex;gap:6px;align-items:center}
#taskbar .ti{width:40px;height:40px;border-radius:5px;display:flex;align-items:center;justify-content:center;position:relative}
#taskbar .ti b{width:24px;height:24px;border-radius:6px;display:block}
#taskbar .ti.on{background:rgba(128,128,128,.18)}#taskbar .ti.on::after{content:'';position:absolute;bottom:2px;width:16px;height:3px;border-radius:2px;background:var(--acc)}
#taskbar .tsearch{height:32px;width:200px;border-radius:16px;background:rgba(128,128,128,.15);display:flex;align-items:center;gap:8px;padding:0 12px;font-size:13px;color:var(--mut)}
#taskbar .tray{margin-left:auto;display:flex;align-items:center;gap:12px;padding-right:14px;font-size:12px}
.startic{display:grid;grid-template-columns:10px 10px;gap:2px}.startic i{width:10px;height:10px;background:hsl(205,85%,52%);border-radius:1px}
"""

THEMES = {
    "light": "--bg:#ffffff;--s1:#f9f9f9;--s2:#f0f0f0;--s3:#e9e9e9;--fg:#1b1b1b;--mut:#616161;--bd:#dedede;--hov:#ebebeb;--tb:rgba(238,238,238,.88)",
    "dark": "--bg:#1f1f1f;--s1:#282828;--s2:#2f2f2f;--s3:#181818;--fg:#f2f2f2;--mut:#a8a8a8;--bd:#3c3c3c;--hov:#363636;--tb:rgba(28,28,28,.88)",
}
OTHER_TABS = [t for t in ["Seekly", "Weather", "Owlmail - Inbox", "Recipes", "Pinewood Herald", "Docs", "Tubeloom", "Cartwell", "Vidora", "Mailwick"]
              if not any(n in t for n in TEST_NAMES)]


def date_short(c):
    import screens_apps
    return screens_apps.date_str(c)


def taskbar(c, app_title):
    r = c.rng
    cols = [f"hsl({r.randint(0, 360)},55%,50%)" for _ in range(r.randint(5, 9))]
    on = r.randrange(len(cols))
    icons = "".join(f'<span class="ti {"on" if i == on else ""}"><b style="background:{col}"></b></span>' for i, col in enumerate(cols))
    search = f'<span class="tsearch">{ic("search")} {c.t("search")}</span>' if r.random() < 0.6 else ""
    return (f'<div id="taskbar" data-r="99"><div class="mid"><span class="ti"><span class="startic"><i></i><i></i><i></i><i></i></span></span>{search}{icons}</div>'
            f'<div class="tray">{ic("up")}{ic("wifi")}{ic("vol")}{ic("battery")}<div class="col" style="align-items:flex-end;line-height:1.3"><span>{c.clock()}</span><span>{date_short(c)}</span></div></div></div>')


def titlebar(c, title):
    h = (sum(map(ord, c.app)) * 41) % 360
    return (f'<div class="tbar" data-r="0"><span style="width:16px;height:16px;border-radius:4px;background:hsl({h},55%,50%);margin:0 10px 0 12px"></span>'
            f'<span class="f1 ell">{E(title)}</span><span class="wb">{ic("minimize")}</span><span class="wb">{ic("maximize")}</span><span class="wb">{ic("close")}</span></div>')


def browser_chrome(c, title, url):
    r = c.rng
    others = r.sample(OTHER_TABS, r.randint(0, 4))
    pos = r.randint(0, len(others))
    tabs = []
    for i, t in enumerate(others[:pos] + [None] + others[pos:]):
        on = t is None
        t = title if on else t
        tabs.append(f'<div class="btab {"on" if on else ""}"><span class="fav" style="background:hsl({(sum(map(ord, t)) * 23) % 360},55%,50%)"></span><span class="f1 ell">{E(t)}</span>{ic("x")}</div>')
    tabs = "".join(tabs)
    return (f'<div class="btabs" data-r="0">{tabs}<span style="padding:0 12px 8px">{ic("add")}</span><span class="f1"></span><span class="wb" style="width:46px;align-self:stretch;display:flex;align-items:center;justify-content:center;font-size:10px">{ic("minimize")}</span>'
            f'<span style="width:46px;align-self:stretch;display:flex;align-items:center;justify-content:center;font-size:10px">{ic("maximize")}</span><span style="width:46px;align-self:stretch;display:flex;align-items:center;justify-content:center;font-size:10px">{ic("close")}</span></div>'
            f'<div class="btool" data-r="0">{ic("back")}{ic("fwd")}{ic("reload")}<div class="addr">{ic("lock")}<span class="ell">{E(url)}</span><span class="f1"></span>{ic("star")}</div>'
            f'{c.avatar("me", 26)}{ic("more")}</div>')


def build_page(spec):
    r = random.Random(spec["seed"])
    W, H = round(spec["res"][0] / spec["dpr"]), round(spec["res"][1] / spec["dpr"])
    c = Ctx(r, spec["lang"], spec["theme"], spec["group"], spec["cls"], spec["state"], spec["app"], spec["layout"], W, H, spec["seed"])
    tname, fn = TEMPLATES[(spec["group"], spec["cls"])]
    sn = next((s for s in SNIPPETS if s["id"] == spec["snippet"]), None) if spec["snippet"] else None
    o = fn(c, sn)
    frame = o["frame"]
    acc = f"--acc:hsl({c.hue},65%,{45 if spec['theme'] == 'light' else 55}%)"
    font = FONTS.get(spec["lang"], "")
    serif = {"vi": "'Times New Roman',serif"}.get(spec["lang"], f"Georgia,{font + ',' if font else ''}'Times New Roman',serif")
    font = f"--font:{font + ',' if font else ''}'Segoe UI Variable Text','Segoe UI',sans-serif;--serif:{serif}"
    wall = f'<div id="wall">{c.canvas("scene", r.choice(["landscape", "abstract", "abstract", "city"]))}</div>'
    if frame == "full":
        screen = f'<div style="position:absolute;inset:0">{o["body"]}</div>'
        wmode = "fullscreen"
    elif frame == "desktop":
        screen = o["body"] + taskbar(c, "")
        wmode = "desktop"
    else:
        dialog = frame == "dialog"
        maxi = spec["maximized"] and not dialog
        if maxi:
            x, y, w, h = 0, 0, W, H - 48
            cls = "win"
        elif dialog:
            w, h = min(640, W - 40), min(440, H - 100)
            x, y = (W - w) // 2 + r.randint(-80, 80), (H - 48 - h) // 2 + r.randint(-60, 40)
            cls = "win float"
        else:
            w, h = int(W * r.uniform(0.55, 0.85)), int((H - 48) * r.uniform(0.62, 0.92))
            x, y = r.randint(0, W - w), r.randint(0, H - 48 - h)
            cls = "win float"
        chrome = browser_chrome(c, o["title"] or c.app, o["url"] or f"{c.app.lower()}.example") if frame == "browser" else titlebar(c, o["title"] or c.app)
        screen = (wall if not maxi else "") + f'<div class="{cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{chrome}<div class="content">{o["body"]}</div></div>' + taskbar(c, o["title"])
        wmode = "maximized" if maxi else ("dialog" if dialog else "windowed")
    motion = o["motion"]
    if motion and motion["kind"] == "loading" and not motion.get("speed"):
        motion = None
    m = dict(motion or {})
    if m.get("kind") == "scroll":
        m["rate"] = spec["scroll_rate"] / spec["dpr"]
    page = (f'<!doctype html><html lang="{spec["lang"]}"><head><meta charset="utf-8"><style>:root{{{THEMES[spec["theme"]]};{acc};{font}}}{PAGE_CSS}{o["css"]}</style></head>'
            f'<body>{screen}<script>window.__M={json.dumps(m)};{JS}</script></body></html>')
    return page, o, tname, wmode, (W, H), motion


# ---------------------------------------------------------------- rendering

def save_thumbs(png_bytes, base, sizes, out_dir):
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    paths = {}
    for w in sizes:
        h = round(im.height * w / im.width)
        t = im.resize((w, h), Image.LANCZOS)
        p = out_dir / f"{base}_w{w}.webp"
        t.save(p, "WEBP", quality=70, method=4)
        paths[str(w)] = f"{out_dir.name}/{p.name}"
    return paths, im


def mean_diff(a, b):
    from PIL import ImageChops, ImageStat
    sa, sb = a.resize((224, 126)), b.resize((224, 126))
    return sum(ImageStat.Stat(ImageChops.difference(sa, sb)).mean) / 3


class Renderer:
    def __init__(self, tmp):
        from playwright.sync_api import sync_playwright
        self.tmp = Path(tmp)
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(args=["--disable-gpu", "--disable-gpu-compositing", "--allow-file-access-from-files"])
        self.pages = {}

    def page(self, vw, vh, dpr):
        key = (vw, vh, dpr)
        if key not in self.pages:
            ctx = self.browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=dpr)
            self.pages[key] = ctx.new_page()
        return self.pages[key]

    def render(self, spec, out_dir, keep_png=False):
        html, o, tname, wmode, (vw, vh), motion = build_page(spec)
        f = self.tmp / "page.html"
        f.write_text(html, encoding="utf-8")
        pg = self.page(vw, vh, spec["dpr"])
        pg.goto(f.as_uri(), wait_until="load")
        png = pg.screenshot(type="png")
        ocr = pg.evaluate("__ocr()")
        sizes = [448, 896] + ([320, 1280] if spec["extra_sizes"] else [])
        base = spec["id"]
        if keep_png:
            (out_dir / f"{base}.png").write_bytes(png)
        imgs, im0 = save_thumbs(png, base, sizes, out_dir)
        rec = dict(id=spec["id"], template=tname, variant=f"{tname}|{spec['source']}", source=spec["source"], seed=spec["seed"],
                   group=spec["group"], **{"class": spec["cls"]}, app=spec["app"], state=spec["state"], activity=o["activity"],
                   details=o["details"][:3], text_hint=o["text_hint"], not_visible=o["not_visible"], ocr_text=ocr,
                   language=spec["lang"], split=spec["split"], theme=spec["theme"], resolution=list(spec["res"]), dpr=spec["dpr"],
                   window=wmode, images=imgs, frames=None, frame_interval_s=None, scroll_rate=0.0, extra=o["extra"])
        if motion and spec["motion_roll"] < MOTION_P:
            frames = [dict(t=0, images=imgs, ocr_text=ocr)]
            pos0 = pg.evaluate("__motion(0)")
            last_im, pos = im0, pos0
            for k in range(1, spec["nframes"]):
                pos = pg.evaluate(f"__motion({2 * k})")
                fpng = pg.screenshot(type="png")
                fimgs, fim = save_thumbs(fpng, f"{base}_f{k}", sizes[:2], out_dir)
                frames.append(dict(t=2 * k, images=fimgs, ocr_text=pg.evaluate("__ocr()")))
                last_im = fim
            if mean_diff(im0, last_im) < 0.08:  # nothing moved: keep the still image only
                for fr in frames[1:]:
                    for p in fr["images"].values():
                        (out_dir.parent / p).unlink(missing_ok=True)
            else:
                rec["frames"] = frames
                rec["frame_interval_s"] = 2
                rec["motion_kind"] = motion["kind"]
                if motion["kind"] == "scroll":
                    rec["scroll_rate"] = round((pos - pos0) * spec["dpr"] / (2 * (spec["nframes"] - 1)), 1)
        return rec

    def close(self):
        try:
            self.browser.close()
            self.pw.stop()
        except Exception:
            pass


def run_shard(k):
    out_dir = ROOT / f"shard_{k:04d}"
    done = out_dir / "labels.jsonl"
    if done.exists():
        return k, "skip", 0, 0
    out_dir.mkdir(parents=True, exist_ok=True)
    part = out_dir / "labels.jsonl.part"
    rend = Renderer(SCRATCH / f"w{os.getpid()}")
    n_ok, n_err = 0, 0
    t0 = time.time()
    with part.open("w", encoding="utf-8") as fo:
        for idx in range(k * SHARD, (k + 1) * SHARD):
            spec = make_spec(idx)
            for attempt in range(2):
                try:
                    rec = rend.render(spec, out_dir)
                    fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n_ok += 1
                    break
                except Exception:
                    if attempt == 1:
                        n_err += 1
                        with (out_dir / "errors.log").open("a", encoding="utf-8") as fe:
                            fe.write(f"{spec['id']} {spec['group']}/{spec['cls']}/{spec['state']}\n{traceback.format_exc()}\n")
                    rend.close()
                    rend = Renderer(SCRATCH / f"w{os.getpid()}")
    rend.close()
    part.replace(done)
    return k, f"done in {time.time() - t0:.0f}s", n_ok, n_err


def cmd_run(a):
    ROOT.mkdir(parents=True, exist_ok=True)
    n_shards = min(a.count, 20000) // SHARD
    todo = [k for k in range(n_shards) if not (ROOT / f"shard_{k:04d}" / "labels.jsonl").exists()]
    print(f"{n_shards} shards target, {len(todo)} to do, workers {a.workers}", flush=True)
    with Pool(a.workers) as p:
        for k, msg, ok, err in p.imap_unordered(run_shard, todo):
            print(f"shard {k:04d}: {msg}, ok {ok}, errors {err}", flush=True)
    cmd_stats(a)


def load_labels():
    rows = []
    for f in sorted(ROOT.glob("shard_*/labels.jsonl")):
        with f.open(encoding="utf-8") as fi:
            rows += [json.loads(x) for x in fi]
    return rows


def cmd_stats(a):
    rows = load_labels()
    from collections import Counter
    print(f"images {len(rows)}, test {sum(r['split'] == 'test' for r in rows)}, with frames {sum(bool(r['frames']) for r in rows)}")
    for (g, k), n in sorted(Counter((r["group"], r["class"]) for r in rows).items()):
        print(f"  {g:6s} {k:14s} {n}")


def cmd_eval(a):
    rows = [r for r in load_labels() if r["split"] == "test"]
    by = {}
    for r in rows:
        by.setdefault((r["group"], r["class"]), []).append(r)
    keys = [(g, k) for g, k in CLASSES]
    rng = random.Random(MASTER + "|eval")
    quota = {k: 300 // len(keys) for k in keys}
    for k in rng.sample(keys, 300 - sum(quota.values())):
        quota[k] += 1
    picked = []
    short = 0
    for k in keys:
        pool = by.get(k, [])
        rng.shuffle(pool)
        by_state = {}
        for r in pool:
            by_state.setdefault(r["state"], []).append(r)
        sel = []
        while len(sel) < quota[k] and any(by_state.values()):  # round robin over states
            for s in sorted(by_state):
                if by_state[s] and len(sel) < quota[k]:
                    sel.append(by_state[s].pop())
        short += quota[k] - len(sel)
        picked += sel
    if short:  # fill from the largest rows
        rest = [r for r in rows if r not in picked]
        rng.shuffle(rest)
        picked += rest[:short]
    EVAL_OUT.parent.mkdir(parents=True, exist_ok=True)
    keep = ["id", "template", "variant", "source", "group", "class", "app", "state", "activity", "details", "text_hint", "not_visible", "ocr_text", "language", "split", "theme", "resolution", "window"]
    with EVAL_OUT.open("w", encoding="utf-8") as fo:
        for r in picked:
            d = {k: r[k] for k in keep}
            d["images"] = {w: str(ROOT / p) for w, p in r["images"].items()}
            d["frames"] = [dict(t=f["t"], images={w: str(ROOT / p) for w, p in f["images"].items()}) for f in r["frames"]] if r["frames"] else None
            fo.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"eval: {len(picked)} test images over {len(keys)} rows ({short} filled from other rows) -> {EVAL_OUT}")


def cmd_sample(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rend = Renderer(out / "_tmp")
    want = None
    if a.classes:
        want = set(a.classes.split(","))
    i, n, t0 = a.start, 0, time.time()
    with (out / "labels.jsonl").open("w", encoding="utf-8") as fo:
        while n < a.n:
            spec = make_spec(i)
            i += 1
            if want and spec["cls"] not in want:
                continue
            if a.state and spec["state"] != a.state:
                continue
            rec = rend.render(spec, out, keep_png=a.png)
            fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    rend.close()
    print(f"{n} samples in {time.time() - t0:.1f}s -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("run")
    p.add_argument("--count", type=int, default=8000)
    p.add_argument("--workers", type=int, default=6)
    sp.add_parser("eval")
    sp.add_parser("stats")
    p = sp.add_parser("sample")
    p.add_argument("--n", type=int, default=40)
    p.add_argument("--start", type=int, default=900000)
    p.add_argument("--classes", default="")
    p.add_argument("--state", default="")
    p.add_argument("--png", action="store_true")
    p.add_argument("--out", default=str(SCRATCH / "sample"))
    a = ap.parse_args()
    {"run": cmd_run, "eval": cmd_eval, "stats": cmd_stats, "sample": cmd_sample}[a.cmd](a)
