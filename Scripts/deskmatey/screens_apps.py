"""App templates: code, video, feeds, chat, work, other. See screens_html.py for the contract."""
import html
from screens_html import Ctx, out, ic, E, I
from screens_code import SNIPPETS, PALETTES, highlight
from screens_text import weekday

U = html.unescape

BASE_CSS = """
.app{position:absolute;inset:0;display:flex;flex-direction:column;background:var(--bg);color:var(--fg);overflow:hidden}
.mono{font-family:'Cascadia Mono',Consolas,monospace}
.pill{border-radius:999px}
.btnp{background:var(--acc);color:#fff;border-radius:6px;padding:6px 14px;font-weight:600;white-space:nowrap}
.btno{border:1px solid var(--bd);border-radius:6px;padding:5px 12px;white-space:nowrap}
.inp{border:1px solid var(--bd);background:var(--s1);border-radius:6px;padding:7px 10px;color:var(--mut)}
.card{background:var(--s1);border:1px solid var(--bd);border-radius:8px}
.hdr{height:52px;display:flex;align-items:center;gap:14px;padding:0 16px;border-bottom:1px solid var(--bd);background:var(--s1);flex:none}
.logo{display:flex;align-items:center;gap:8px;font-weight:700;font-size:18px;white-space:nowrap}
.logo i{width:26px;height:26px;border-radius:7px;background:var(--acc);display:inline-block}
.sb{display:flex;flex-direction:column;gap:2px;padding:10px 8px;flex:none;overflow:hidden}
.sb .it{display:flex;align-items:center;gap:12px;padding:8px 12px;border-radius:6px;white-space:nowrap}
.sb .it.on{background:var(--hov);font-weight:600}
.sb .it .ic{font-size:16px}
.badge{background:#d33;color:#fff;border-radius:9px;font-size:11px;padding:1px 6px;font-weight:700}
.caret{display:inline-block;width:2px;height:1.1em;background:var(--fg);vertical-align:text-bottom;margin-left:1px}
.thumbc{position:relative;border-radius:8px;overflow:hidden;background:#000;flex:none}
.thumbc .dur{position:absolute;right:4px;bottom:4px;background:rgba(0,0,0,.8);color:#fff;font-size:11px;padding:1px 4px;border-radius:3px}
.scrolly{overflow-y:auto;overflow-x:hidden}
.scrolly::-webkit-scrollbar{width:8px}.scrolly::-webkit-scrollbar-thumb{background:var(--bd);border-radius:4px}
.dim{position:absolute;inset:0;background:rgba(0,0,0,.5);pointer-events:none}
"""


def price(c):
    r = c.rng
    v = r.choice([9.99, 14.5, 19.99, 24.9, 39, 49.99, 89, 129, 15.75])
    L = c.lang
    if L == "en":
        return f"${v:,.2f}"
    if L == "vi":
        return f"{int(v * 25000):,}".replace(",", ".") + " ₫"
    if L in ("zh",):
        return f"¥{v * 7:.0f}"
    if L == "ja":
        return f"¥{int(v * 150):,}"
    if L == "ko":
        return f"₩{int(v * 1350 / 100) * 100:,}"
    if L == "ru":
        return f"{int(v * 90):,}".replace(",", " ") + " ₽"
    if L == "pt" and r.random() < 0.5:
        return f"R$ {v * 5:.2f}".replace(".", ",")
    return f"{v:.2f} €".replace(".", ",")


def date_str(c):
    r = c.rng
    d, m, y = r.randint(1, 28), r.randint(1, 12), r.choice([2025, 2026])
    if c.lang in ("en",):
        return f"{m}/{d}/{y}"
    if c.lang in ("zh", "ja"):
        return f"{y}/{m}/{d}"
    if c.lang == "ko":
        return f"{y}. {m}. {d}."
    return f"{d:02d}.{m:02d}.{y}" if c.lang in ("de", "ru") else f"{d:02d}/{m:02d}/{y}"


# ---------------------------------------------------------------- code

CODE_CSS = """
.ide{position:absolute;inset:0;display:flex;flex-direction:column;background:var(--cbg);color:var(--cfg);font-size:13px}
.ide .menub{height:30px;display:flex;align-items:center;gap:14px;padding:0 12px;font-size:13px;background:var(--cbar);flex:none}
.ide .act{width:48px;background:var(--cbar);display:flex;flex-direction:column;align-items:center;gap:22px;padding-top:14px;font-size:22px;opacity:.75;flex:none}
.ide .side{width:240px;background:var(--cside);padding:8px 0;flex:none;overflow:hidden}
.ide .side .h{font-size:11px;text-transform:uppercase;letter-spacing:.5px;padding:4px 16px 8px;opacity:.8}
.ide .tree div{padding:3px 0 3px 0;white-space:nowrap;font-size:13px}
.ide .tree .on{background:var(--csel)}
.ide .tabs{height:36px;display:flex;background:var(--cbar);flex:none}
.ide .tab{padding:0 16px;display:flex;align-items:center;gap:6px;border-right:1px solid rgba(128,128,128,.15);font-size:13px;opacity:.7;white-space:nowrap}
.ide .tab.on{background:var(--cbg);opacity:1;border-top:1px solid var(--acc)}
.ide .crumbs{height:24px;padding:0 16px;display:flex;align-items:center;font-size:12px;opacity:.7;flex:none}
.code{font-family:'Cascadia Mono',Consolas,monospace;font-size:var(--cfs);line-height:1.55;white-space:pre;overflow:hidden;flex:1;min-height:0;position:relative}
.code .ln{display:inline-block;width:52px;text-align:right;padding-right:18px;color:var(--cln);user-select:none}
.code .l{position:relative;padding-right:20px}
.code .err{text-decoration:wavy underline #f14c4c;text-underline-offset:3px}
.code .lens{color:#f14c4c;opacity:.85;margin-left:24px;font-style:italic}
.code .cur{background:rgba(255,220,0,.18)}
.code .bp::before{content:'';position:absolute;left:6px;top:50%;margin-top:-5px;width:10px;height:10px;border-radius:50%;background:#e51400}
.code .here::after{content:'';position:absolute;left:3px;top:50%;margin-top:-6px;border:6px solid transparent;border-left:10px solid #ffcc00}
.panel{height:34%;border-top:1px solid rgba(128,128,128,.3);display:flex;flex-direction:column;flex:none;background:var(--cbg)}
.panel .ptabs{display:flex;gap:20px;padding:6px 16px;font-size:11px;text-transform:uppercase;letter-spacing:.4px;flex:none}
.panel .ptabs .on{border-bottom:1px solid var(--cfg)}
.panel .pbody{padding:4px 16px;font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px;line-height:1.5;white-space:pre;overflow:hidden;flex:1}
.status{height:24px;background:var(--acc);color:#fff;display:flex;align-items:center;gap:16px;padding:0 10px;font-size:12px;flex:none;white-space:nowrap}
.red{color:#f14c4c}.grn{color:#3fb950}.yel{color:#d7ba7d}.blu{color:#4fa3ff}
.popup{position:absolute;background:var(--cside);border:1px solid rgba(128,128,128,.4);box-shadow:0 4px 14px rgba(0,0,0,.4);font-size:12.5px;z-index:3}
.popup div{padding:3px 12px;white-space:nowrap}.popup .on{background:var(--csel)}
.md{padding:20px 28px;overflow:hidden;font-size:14px;line-height:1.6;background:var(--cbg)}
.md h1{font-size:24px;border-bottom:1px solid rgba(128,128,128,.3);margin-bottom:10px}.md h2{font-size:18px;margin:14px 0 6px}
.md pre{background:rgba(128,128,128,.15);padding:10px;border-radius:6px;font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px;margin:8px 0}
.dbgbar{position:absolute;top:6px;left:50%;transform:translateX(-50%);background:var(--cside);border:1px solid rgba(128,128,128,.4);border-radius:4px;padding:4px 10px;display:flex;gap:14px;font-size:15px;z-index:4;box-shadow:0 2px 8px rgba(0,0,0,.4)}
.exc{margin:2px 0 2px 70px;border-top:2px solid #f14c4c;border-bottom:2px solid #f14c4c;background:rgba(241,76,76,.12);padding:6px 10px;font-family:'Segoe UI',sans-serif;white-space:normal}
.vars div{padding:2px 16px;white-space:nowrap;font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px}
.term{position:absolute;inset:0;display:flex;flex-direction:column;background:var(--cbg);color:var(--cfg)}
.term .ttabs{height:38px;display:flex;align-items:flex-end;gap:2px;padding:0 8px;background:var(--cbar);flex:none}
.term .ttab{padding:8px 16px;border-radius:6px 6px 0 0;font-size:12.5px;display:flex;gap:8px;align-items:center;opacity:.7}
.term .ttab.on{background:var(--cbg);opacity:1}
.term .tbody{padding:8px 12px;font-family:'Cascadia Mono',Consolas,monospace;font-size:var(--cfs);line-height:1.45;white-space:pre-wrap;overflow:hidden;flex:1}
.blk{display:inline-block;width:.6em;height:1.1em;background:var(--cfg);vertical-align:text-bottom}
"""


def _code_vars(c):
    pal_name = "light" if (c.theme == "light" and c.rng.random() < 0.6) else c.rng.choice(["dark", "dark2"])
    pal = PALETTES[pal_name]
    light = pal_name == "light"
    bar = "#f3f3f3" if light else ("#181818" if pal_name == "dark" else "#21252b")
    side = "#f8f8f8" if light else ("#1f1f1f" if pal_name == "dark" else "#21252b")
    sel = "#e4e6f1" if light else "#37373d"
    fs = c.rng.choice([12.5, 13, 13.5, 14, 15])
    v = (f"--cbg:{pal['bg']};--cfg:{pal['fg']};--cbar:{bar};--cside:{side};--csel:{sel};--cln:{pal['ln']};--cfs:{fs}px;"
         f"--acc:hsl({c.hue},55%,{40 if light else 38}%)")
    return pal, v


def _snippet(c, sid=None):
    return next(s for s in SNIPPETS if s["id"] == sid) if sid else c.rng.choice(SNIPPETS)


def _code_block(sn, pal, err=None, lens=None, cur=None, here=None, bps=(), caret=None, maxl=60):
    lines = sn["code"].rstrip("\n").split("\n")[:maxl]
    rows = []
    for i, ln in enumerate(lines, 1):
        h = highlight(ln, sn["lang"], pal)
        cls = "l"
        if i == cur or i == here:
            cls += " cur"
        if i in bps:
            cls += " bp"
        if i == here:
            cls += " here"
        if i == err:
            h = f'<span class="err">{h}</span>'
        if lens and i == err:
            h += f'<span class="lens">{E(lens)}</span>'
        if caret and i == caret:
            h += '<span class="caret" style="background:var(--cfg)"></span>'
        rows.append(f'<div class="{cls}"><span class="ln">{i}</span>{h}</div>')
    return "".join(rows)


def _tree(c, sn):
    files = {"python": ["__init__.py", "cli.py", sn["file"], "storage.py"], "javascript": ["index.js", sn["file"], "api.js", "styles.css"],
             "typescript": ["index.ts", sn["file"], "checkout.ts", "types.ts"], "rust": [sn["file"], "lib.rs", "args.rs"],
             "go": ["main.go", sn["file"], "config.go"], "java": ["App.java", sn["file"], "Board.java"], "cpp": ["main.cpp", sn["file"], "grid.h", "render.cpp"]}[sn["lang"]]
    tests = {"python": "test_" + sn["file"], "javascript": sn["file"].replace(".js", ".test.js"), "typescript": sn["file"].replace(".ts", ".test.ts"),
             "rust": "integration.rs", "go": sn["file"].replace(".go", "_test.go"), "java": "TaskQueueTest.java", "cpp": "grid_test.cpp"}[sn["lang"]]
    rows = [f'<div style="padding-left:8px;font-weight:600">{ic("down")} {E(sn["project"].upper())}</div>', f'<div style="padding-left:20px">{ic("right")} .git</div>',
            f'<div style="padding-left:20px">{ic("down")} src</div>']
    rows += [f'<div class="{"on" if f == sn["file"] else ""}" style="padding-left:40px">{E(f)}</div>' for f in files]
    rows += [f'<div style="padding-left:20px">{ic("down")} tests</div>', f'<div style="padding-left:40px">{E(tests)}</div>',
             '<div style="padding-left:20px">README.md</div>', '<div style="padding-left:20px">.gitignore</div>']
    return "".join(rows)


def _ide_shell(c, sn, center, panel="", side=None, status_extra="", errs=0, warns=0, debug=False):
    menus = "".join(f"<span>{c.t(k)}</span>" for k in ["file", "edit", "view", "run", "terminal", "help"])
    acts = "".join(ic(n) for n in (["doc", "search", "sync", "bug", "grid"]))
    side_html = side if side is not None else f'<div class="side" data-r="2"><div class="h">{c.t("explorer")}</div><div class="tree">{_tree(c, sn)}</div></div>'
    others = [f for f in ["README.md", "config.toml", "notes.md"] if c.rng.random() < 0.5]
    tabs = f'<div class="tab on">{E(sn["file"])} {ic("x")}</div>' + "".join(f'<div class="tab">{E(f)}</div>' for f in others)
    branch = c.rng.choice(["main", "dev", "fix/" + sn["project"][:6], "feature/export"])
    st_bg = ' style="background:#c75a00"' if debug else ""
    status = (f'<div class="status" data-r="9"{st_bg}><span>{ic("sync")} {E(branch)}</span><span>{ic("err")} {errs}  {ic("warn")} {warns}</span>{status_extra}<span class="f1"></span>'
              f'<span>Ln {c.rng.randint(1, 30)}, Col {c.rng.randint(1, 40)}</span><span>UTF-8</span><span>{E(sn["lang"].capitalize())}</span></div>')
    return (f'<div class="ide" data-r="1"><div class="menub">{menus}</div><div class="row f1" style="align-items:stretch;min-height:0"><div class="act">{acts}</div>{side_html}'
            f'<div class="col f1" style="min-width:0"><div class="tabs" data-r="3">{tabs}</div><div class="crumbs">src &rsaquo; {E(sn["file"])}</div>'
            f'<div class="row f1" style="align-items:stretch;min-height:0" data-r="4">{center}</div>{panel}</div></div>{status}</div>'), branch


def _panel(c, tabs_on, body, tabs=("problems", "output", "debug_console", "terminal")):
    t = "".join(f'<span class="{"on" if k == tabs_on else ""}">{c.t(k)}</span>' for k in tabs)
    return f'<div class="panel" data-r="6"><div class="ptabs">{t}</div><div class="pbody">{body}</div></div>'


def _prompt(c, sn, shell):
    if shell == "ps":
        return f'PS C:\\Users\\dev\\{sn["project"]}&gt; '
    return f'<span class="grn">dev@workbox</span>:<span class="blu">~/{sn["project"]}</span>$ '


def tpl_code_editor(c, sn):
    r, st = c.rng, c.state
    pal, cv = _code_vars(c)
    nlines = sn["code"].count("\n")
    shell = r.choice(["ps", "sh"])
    panel, errs, se = "", 0, ""
    nv = ["the full project history", "who wrote the code", "whether the code was committed", "the browser"]
    lang = sn["lang"]
    if st == "writing":
        cl = r.randint(3, nlines - 2)
        center = f'<div class="code" style="padding-top:4px">{_code_block(sn, pal, cur=cl, caret=cl)}</div>'
        if r.random() < 0.5:
            sug = r.sample(["append", "items", "insert", "index", "count", "copy", "sort", "values", "keys", "len"], 5)
            center = center.replace('</div></div>', '</div></div>', 1)
            center += f'<div class="popup" style="left:{160 + r.randint(0, 200)}px;top:{cl * 20 + 60}px">' + "".join(f'<div class="{"on" if i == 0 else ""}">{ic("code")} {E(s)}</div>' for i, s in enumerate(sug)) + "</div>"
        act = f"writing {lang} code in {sn['file']}"
        det = [f"file {sn['file']} open", f"cursor on line {cl}", "no errors shown"]
        hint = f"{sn['file']} in project {sn['project']}"
    elif st == "error":
        ln, msg = sn["error"]
        lens = r.random() < 0.5
        center = f'<div class="code" style="padding-top:4px">{_code_block(sn, pal, err=ln, lens=msg if lens else None)}</div>'
        errs = r.randint(1, 4)
        body = f'<span class="red">{ic("err")}</span> {E(msg)}  <span style="opacity:.6">{E(sn["file"])} [Ln {ln}, Col {r.randint(2, 20)}]</span>'
        if errs > 1:
            body += f'\n<span class="yel">{ic("warn")}</span> unused variable  <span style="opacity:.6">{E(sn["file"])} [Ln {r.randint(1, nlines)}, Col 5]</span>'
        panel = _panel(c, "problems", body)
        act = f"editing {sn['file']} with a red error on line {ln}"
        det = [f"error: {msg}", f"red squiggle on line {ln}", f"{errs} problem(s) in status bar"]
        hint = f"error '{msg}' in {sn['file']}"
    elif st == "failing_test":
        center = f'<div class="code" style="padding-top:4px">{_code_block(sn, pal)}</div>'
        lines = [_prompt(c, sn, shell) + E(sn["test_cmd"])] + [(f'<span class="red">{E(x)}</span>' if ("FAIL" in x or "fail" in x or "Failure" in x) else E(x)) for x in sn["test"]]
        panel = _panel(c, "terminal", "\n".join(lines))
        act = f"ran the tests for {sn['project']} and some fail"
        det = [f"ran {sn['test_cmd']}", "failing test in red in the terminal", sn["test"][0][:90]]
        hint = f"{sn['test_cmd']}: " + sn["test"][-1][:80]
        nv.append("the full test log above")
    elif st == "build_running":
        center = f'<div class="code" style="padding-top:4px">{_code_block(sn, pal)}</div>'
        lines = [_prompt(c, sn, shell) + E(sn["build_cmd"])] + [E(x) for x in sn["build"]]
        panel = _panel(c, "terminal", "\n".join(lines) + '\n<span class="blk"></span>')
        se = f'<span>{ic("sync")} Building...</span>'
        act = f"waiting for a build of {sn['project']} to finish"
        det = [f"ran {sn['build_cmd']}", "build output scrolling in the terminal", "build not finished yet"]
        hint = f"{sn['build_cmd']}: " + sn["build"][-1][:80]
        nv.append("how long the build will take")
    else:  # reading_docs
        help_lines = "\n".join(E(x) for x in sn["help"][:6])
        md = (f'<div class="md f1"><h1>{E(sn["project"])}</h1><p>A small {E(lang)} project. Run it locally, no setup beyond the toolchain.</p>'
              f'<h2>Usage</h2><pre>{E(sn["help_cmd"])}\n{help_lines}</pre><h2>Notes</h2><p>Tests live in <code>tests/</code>. Keep functions short and documented.</p></div>')
        center = f'<div class="code" style="padding-top:4px;flex:1">{_code_block(sn, pal)}</div><div style="width:1px;background:rgba(128,128,128,.3)"></div>{md}'
        act = f"reading the README of {sn['project']} next to the code"
        det = ["README preview open beside the code", f"usage section shows {sn['help_cmd']}", f"{sn['file']} on the left"]
        hint = f"README '{sn['project']}', Usage"
    body, branch = _ide_shell(c, sn, center, panel, errs=errs, warns=r.randint(0, 3), status_extra=se)
    title = f"{sn['file']} - {sn['project']} - {c.app}"
    return out(body=f'<div style="{cv};position:absolute;inset:0">{body}</div>', css=CODE_CSS, title=title, activity=act, details=det[:3], text_hint=hint,
               not_visible=r.sample(nv, 3), extra={"code_lang": lang, "snippet": sn["id"], "branch": branch},
               motion={"kind": "loading", "pct": 0, "speed": 0} if st == "build_running" else None)


def tpl_code_debugger(c, sn):
    r, st = c.rng, c.state
    pal, cv = _code_vars(c)
    nlines = sn["code"].count("\n")
    here = r.randint(4, nlines - 2) if st == "breakpoint" else sn["error"][0]
    bps = sorted({here, r.randint(2, nlines)})
    code = _code_block(sn, pal, here=here, bps=bps)
    if st == "error":
        ln, msg = sn["error"]
        exc = f'<div class="exc"><b class="red">Exception has occurred:</b> {E(msg)}</div>'
        rows = code.split("</div>")
        code = "</div>".join(rows[:ln]) + "</div>" + exc + "</div>".join(rows[ln:])
    dbg = "".join(f'<span style="color:{col}">{ic(n)}</span>' for n, col in [("play", "#75beff"), ("step", "#75beff"), ("down", "#75beff"), ("up", "#75beff"), ("refresh", "#89d185"), ("stop", "#f48771")])
    center = f'<div class="code" style="padding-top:4px">{code}</div><div class="dbgbar" data-noocr>{dbg}</div>'
    names = {"python": ["self", "name", "qty", "item", "rows"], "javascript": ["recipes", "q", "li", "r"], "typescript": ["item", "prev", "sum", "discount"],
             "rust": ["text", "counts", "w", "word"], "go": ["url", "start", "resp", "err"], "java": ["task", "capacity", "tasks"], "cpp": ["x", "y", "n", "next"]}[sn["lang"]]
    vals = ["3", "'lamp'", "None", "Item(name='lamp', qty=2)", "[]", "0", "12", "true", "nil", "\"ping\"", "{...}"]
    vars_ = "".join(f'<div><span class="blu">{E(n)}</span>: {E(r.choice(vals))}</div>' for n in names)
    funcs = [f"{f} {sn['file']}:{r.randint(1, nlines)}" for f in r.sample(["main", "handler", "add", "remove", "tally", "step", "check", "render", "total"], 3)]
    stack = "".join(f'<div>{E(f)}</div>' for f in funcs)
    side = (f'<div class="side vars" data-r="2"><div class="h">{c.t("variables")}</div>{vars_}<div class="h" style="margin-top:12px">{c.t("call_stack")}</div>{stack}'
            f'<div class="h" style="margin-top:12px">{c.t("breakpoints")}</div>' + "".join(f'<div>{E(sn["file"])} {b}</div>' for b in bps) + "</div>")
    cons = f'&gt; {E(names[0])}\n{E(r.choice(vals))}' if st == "breakpoint" else f'<span class="red">{E(sn["error"][1])}</span>'
    panel = _panel(c, "debug_console", cons)
    body, branch = _ide_shell(c, sn, center, panel, side=side, debug=True, errs=1 if st == "error" else 0)
    if st == "breakpoint":
        act, det = f"debugging {sn['file']}, stopped at a breakpoint", [f"paused on line {here}", "variables panel open", f"{len(bps)} breakpoint(s) set"]
        hint = f"debugger paused at {sn['file']} line {here}"
    else:
        act, det = f"debugging {sn['file']}, an exception stopped the program", [f"exception: {sn['error'][1]}", f"stopped on line {here}", "call stack shown"]
        hint = f"Exception has occurred: {sn['error'][1]}"
    return out(body=f'<div style="{cv};position:absolute;inset:0">{body}</div>', css=CODE_CSS, title=f"{sn['file']} - {sn['project']} - {c.app}",
               activity=act, details=det, text_hint=hint, not_visible=r.sample(["the program's window", "the full stack trace", "who wrote the code", "the test results"], 3),
               extra={"code_lang": sn["lang"], "snippet": sn["id"]})


def tpl_code_terminal(c, sn):
    r, st = c.rng, c.state
    pal, cv = _code_vars(c)
    shell = r.choice(["ps", "sh"])
    P = _prompt(c, sn, shell)
    hist = []
    if r.random() < 0.7:
        hist += [P + "git status", "On branch main", "Changes not staged for commit:", f'  <span class="red">modified:   src/{E(sn["file"])}</span>', ""]
    if r.random() < 0.5:
        hist += [P + ("ls" if shell == "sh" else "dir"), "README.md  src  tests  " + ("Cargo.toml" if sn["lang"] == "rust" else "package.json" if sn["lang"] in ("javascript", "typescript") else "go.mod" if sn["lang"] == "go" else "pyproject.toml"), ""]
    if st == "writing":
        cmd = r.choice([f"git commit -m \"fix {sn['file']}\"", f"{sn['test_cmd']} -k ", "git checkout -b feature/", f"code src/{sn['file']}"])
        cut = r.randint(max(3, len(cmd) // 2), len(cmd))
        lines = hist + [P + E(cmd[:cut]) + '<span class="blk"></span>']
        act, det, hint = "typing a command in the terminal", [f"partial command: {cmd[:cut]}", f"project folder {sn['project']}", "no output yet"], f"prompt with '{cmd[:cut]}'"
    elif st == "error":
        bad = {"python": ["Traceback (most recent call last):", f'  File "src/{sn["file"]}", line {sn["error"][0]}, in &lt;module&gt;', sn["error"][1]],
               "rust": [sn["error"][1], f" --&gt; src/{sn['file']}:{sn['error'][0]}:9", "error: could not compile `" + sn["project"] + "` due to 1 previous error"],
               "go": [sn["error"][1]], "java": [f"src/{sn['file']}:{sn['error'][0]}: " + sn["error"][1], "1 error"],
               "cpp": [sn["error"][1], "ninja: build stopped: subcommand failed."],
               "javascript": [sn["error"][1], f"    at render (src/{sn['file']}:{sn['error'][0]}:24)"],
               "typescript": [f"src/{sn['file']}({sn['error'][0]},17): " + sn["error"][1], "Found 1 error."]}[sn["lang"]]
        cmd = sn["build_cmd"] if sn["lang"] in ("rust", "go", "java", "cpp", "typescript") else ("python src/" + sn["file"] if sn["lang"] == "python" else "node src/" + sn["file"])
        lines = hist + [P + E(cmd)] + [f'<span class="red">{x if "&" in x else E(x)}</span>' for x in bad] + [P + '<span class="blk"></span>']
        act, det, hint = "a command failed with a red error in the terminal", [f"ran {cmd}", f"error: {U(bad[-1])[:90]}", "prompt waiting again"], f"error: {U(bad[0])[:90]}"
    elif st == "failing_test":
        lines = hist + [P + E(sn["test_cmd"])] + [(f'<span class="red">{E(x)}</span>' if ("FAIL" in x or "fail" in x or "Failure" in x) else E(x)) for x in sn["test"]] + [P + '<span class="blk"></span>']
        act, det, hint = "tests failed in the terminal", [f"ran {sn['test_cmd']}", sn["test"][0][:90], sn["test"][-1][:90]], sn["test"][-1][:90]
    elif st == "build_running":
        lines = hist + [P + E(sn["build_cmd"])] + [E(x) for x in sn["build"]]
        act, det, hint = "a build is running in the terminal", [f"ran {sn['build_cmd']}", sn["build"][-1][:90], "no prompt yet, still running"], f"{sn['build_cmd']} running"
    else:
        lines = hist + [P + E(sn["help_cmd"])] + [E(x) for x in sn["help"]] + [P + '<span class="blk"></span>']
        act, det, hint = f"reading help output for {sn['help_cmd'].split()[0]}", [f"ran {sn['help_cmd']}", "usage text shown", "no errors"], sn["help"][0][:90]
    tname = "PowerShell" if shell == "ps" else "bash"
    tabs = f'<div class="ttab on" data-r="1">{ic("code")} {tname} {ic("x")}</div>' + (f'<div class="ttab">{ic("code")} {tname}</div>' if r.random() < 0.4 else "") + f'<div class="ttab">{ic("add")}</div>'
    body = f'<div class="term" style="{cv}"><div class="ttabs">{tabs}</div><div class="tbody" data-r="2">' + "\n".join(lines) + "</div></div>"
    return out(body=body, css=CODE_CSS, title=f"{tname} - {c.app}", activity=act, details=det, text_hint=hint,
               not_visible=r.sample(["the source code", "the code editor", "earlier output that scrolled away", "the browser"], 3),
               extra={"code_lang": sn["lang"], "snippet": sn["id"], "shell": tname},
               motion={"kind": "loading", "pct": 0, "speed": 0} if st == "build_running" else None)


DIFF_CSS = """
.pr{position:absolute;inset:0;background:var(--bg);color:var(--fg);display:flex;flex-direction:column;overflow:hidden}
.pr .ptitle{font-size:24px;padding:16px 24px 4px}
.pr .pmeta{padding:0 24px 12px;display:flex;gap:10px;align-items:center;color:var(--mut)}
.pr .state{background:#238636;color:#fff;border-radius:999px;padding:4px 12px;font-weight:600}
.pr .ptabs{display:flex;gap:4px;padding:0 24px;border-bottom:1px solid var(--bd)}
.pr .ptabs span{padding:8px 14px}.pr .ptabs .on{border-bottom:2px solid hsl(20,90%,55%);font-weight:600}
.dfile{border:1px solid var(--bd);border-radius:6px;margin:12px 24px;overflow:hidden}
.dfile .fh{background:var(--s2);padding:8px 12px;font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px;border-bottom:1px solid var(--bd)}
.dl{font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px;line-height:1.6;white-space:pre}
.dl .n{display:inline-block;width:44px;text-align:right;padding-right:8px;color:var(--mut)}
.dl.add{background:rgba(46,160,67,.18)}.dl.del{background:rgba(248,81,73,.18)}.dl.hunk{background:rgba(56,139,253,.12);color:var(--mut)}
.chk{border:1px solid var(--bd);border-radius:6px;margin:12px 24px}
.chk div{padding:10px 14px;border-bottom:1px solid var(--bd);display:flex;gap:10px;align-items:center}
.rv{margin:0 24px 0 70px;border:1px solid var(--bd);border-radius:6px;padding:10px;background:var(--s1)}
"""


def tpl_code_diff(c, sn):
    r, st = c.rng, c.state
    n = r.randint(12, 980)
    title = E(r.choice([f"Fix edge case in {sn['file']}", f"Add tests for {sn['project']}", f"Refactor {sn['file'].split('.')[0]} helpers", "Handle empty input", "Speed up the main loop"]))
    user = c.nick()
    lines = sn["code"].split("\n")
    a = r.randint(0, max(0, len(lines) - 14))
    seg = lines[a:a + 12]
    rows = [f'<div class="dl hunk"><span class="n"></span>@@ -{a + 1},12 +{a + 1},13 @@</div>']
    for i, ln in enumerate(seg):
        k = r.random()
        if k < 0.12:
            rows.append(f'<div class="dl del"><span class="n">{a + i + 1}</span>- {E(ln)}</div>')
            rows.append(f'<div class="dl add"><span class="n">{a + i + 1}</span>+ {E(ln.replace("  ", "    ", 1) if ln.strip() else "# keep order stable")}</div>')
        elif k < 0.2:
            rows.append(f'<div class="dl add"><span class="n">{a + i + 1}</span>+ {E(ln)}</div>')
        else:
            rows.append(f'<div class="dl"><span class="n">{a + i + 1}</span>  {E(ln)}</div>')
    tabs = [("conversation", st in ("failing_test", "build_running")), ("commits", False), ("checks", False), ("files_changed", st in ("reviewing", "writing"))]
    tabs_h = "".join(f'<span class="{"on" if on else ""}">{c.t(k)}</span>' for k, on in tabs)
    if st in ("reviewing", "writing"):
        if st == "writing":
            txt = E(r.choice(["Could this return early when the list is empty?", "Nice, but please add a test for the zero case.", "Maybe rename this to make the intent clearer"]))
            cut = r.randint(len(txt) // 2, len(txt))
            rows.insert(r.randint(3, len(rows) - 1), f'<div class="rv"><div class="inp" style="color:var(--fg);min-height:60px">{txt[:cut]}<span class="caret"></span></div>'
                                                     f'<div class="row" style="gap:8px;justify-content:flex-end;margin-top:8px"><span class="btno">{c.t("cancel")}</span><span class="btnp" style="background:#238636">{c.t("comment")}</span></div></div>')
        main = f'<div class="dfile"><div class="fh">src/{E(sn["file"])}</div>{"".join(rows)}</div>'
        act = f"reviewing pull request #{n} on {c.app}" if st == "reviewing" else f"writing a review comment on pull request #{n}"
        det = [f"PR #{n}: {U(title)}", f"diff of src/{sn['file']}", "added lines green, removed red"]
        hint = f"#{n} {U(title)}, Files changed"
    else:
        bad = st == "failing_test"
        jobs = ["build (ubuntu)", "build (windows)", "lint", "test (3.12)" if sn["lang"] == "python" else "test"]
        jr = []
        for j in jobs:
            if bad and j.startswith("test"):
                jr.append(f'<div><span class="red">{ic("x")}</span><b>{E(j)}</b><span class="mut">Failing after {r.randint(20, 300)}s</span></div>')
            elif not bad and r.random() < 0.6:
                jr.append(f'<div><span class="yel">&#9679;</span><b>{E(j)}</b><span class="mut">In progress</span></div>')
            else:
                jr.append(f'<div><span class="grn">{ic("check")}</span><b>{E(j)}</b><span class="mut">Successful in {r.randint(20, 300)}s</span></div>')
        head = c.t("checks_failed") if bad else c.t("checks_running")
        main = (f'<div class="row" style="margin:16px 24px;gap:10px">{c.avatar(user, 36)}<div class="card f1" style="padding:12px"><b>{user}</b> <span class="mut">{c.ago()}</span>'
                f'<div style="margin-top:6px">{c.p("doc")}</div></div></div><div class="chk"><div style="font-weight:600">{"<span class=red>" + ic("x") + "</span>" if bad else "<span class=yel>&#9679;</span>"} {head}</div>{"".join(jr)}</div>'
                f'<div style="margin:0 24px"><span class="btno" style="opacity:.6">{c.t("merge")}</span></div>')
        act = f"pull request #{n}: CI checks {'failed' if bad else 'still running'}"
        det = [f"PR #{n}: {U(title)}", U(head), "test job failed" if bad else "jobs in progress"]
        hint = f"#{n} {U(title)}, {U(head)}"
    body = (f'<div class="pr"><div class="ptitle" data-r="1">{title} <span class="mut">#{n}</span></div><div class="pmeta" data-r="2"><span class="state">{ic("code")} Open</span>'
            f'<span><b>{user}</b> wants to merge {r.randint(1, 9)} commits into <code>main</code></span></div><div class="ptabs" data-r="3">{tabs_h}</div><div class="f1 scrolly" data-r="4">{main}</div></div>')
    return out(body=body, css=DIFF_CSS, frame="browser", title=f"{U(title)} #{n}", url=f"{c.app.lower()}.dev/{sn['project']}/pull/{n}", activity=act, details=det,
               text_hint=hint, not_visible=r.sample(["the full file", "the author's other PRs", "the build logs", "the editor"], 3),
               extra={"code_lang": sn["lang"], "snippet": sn["id"]})


NB_CSS = """
.nb{position:absolute;inset:0;background:var(--bg);color:var(--fg);display:flex;flex-direction:column}
.nb .tool{display:flex;gap:14px;padding:6px 16px;border-bottom:1px solid var(--bd);align-items:center;font-size:13px;flex:none}
.nb .cells{padding:14px 10% 14px 6%;overflow:hidden;flex:1}
.cell{display:flex;gap:10px;margin-bottom:12px}
.cell .pr{width:64px;text-align:right;font-family:'Cascadia Mono',Consolas,monospace;font-size:12px;color:var(--mut);padding-top:8px;flex:none}
.cell .src{flex:1;background:var(--s2);border:1px solid var(--bd);border-radius:4px;padding:8px 10px;font-family:'Cascadia Mono',Consolas,monospace;font-size:13px;line-height:1.5;white-space:pre}
.cell.act .src{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc)}
.cell .outp{flex:1;font-family:'Cascadia Mono',Consolas,monospace;font-size:12.5px;white-space:pre;padding:4px 10px}
.cell table{border-collapse:collapse;font-size:12.5px}.cell td,.cell th{border:1px solid var(--bd);padding:3px 10px;text-align:right}
.trace{background:rgba(248,81,73,.12);color:var(--fg)}
"""


def tpl_code_notebook(c, sn):
    r, st = c.rng, c.state
    pal = PALETTES["light" if not c.dark else "dark"]
    n0 = r.randint(1, 20)
    src1 = "import pandas as pd\nimport matplotlib.pyplot as plt\n\ndf = pd.read_csv(\"data/readings.csv\", parse_dates=[\"time\"])\ndf.head()"
    src2 = "daily = df.resample(\"D\", on=\"time\")[\"temp_c\"].mean()\ndaily.plot(figsize=(8, 3), title=\"Daily mean temperature\")\nplt.show()"
    src3 = r.choice(["df[\"temp_c\"].describe()", "df.groupby(\"station\")[\"temp_c\"].agg([\"min\", \"max\"])", "df[\"temp_f\"] = df[\"temp_c\"] * 9 / 5 + 32"])
    hl = lambda s: "\n".join(highlight(x, "python", pal) for x in s.split("\n"))
    rows = "".join(f'<tr><td>{i}</td><td>2026-0{r.randint(1, 9)}-{r.randint(10, 28)} {r.randint(0, 23):02d}:00</td><td>{r.choice(["north", "harbor", "airport"])}</td><td>{r.uniform(-5, 31):.1f}</td></tr>' for i in range(5))
    tbl = f'<table><tr><th></th><th>time</th><th>station</th><th>temp_c</th></tr>{rows}</table>'
    cells = [f'<div class="cell"><div class="pr"></div><div class="f1" style="padding:4px 10px"><h2 style="font-size:20px">Weather readings</h2><div class="mut">Quick look at station data</div></div></div>',
             f'<div class="cell"><div class="pr">[{n0}]:</div><div class="src">{hl(src1)}</div></div>',
             f'<div class="cell"><div class="pr"></div><div class="outp">{tbl}</div></div>',
             f'<div class="cell"><div class="pr">[{n0 + 1}]:</div><div class="src">{hl(src2)}</div></div>',
             f'<div class="cell"><div class="pr"></div><div class="outp"><div style="width:520px;height:190px">{c.canvas("chart", "line")}</div></div></div>']
    if st == "error":
        cells.append(f'<div class="cell act"><div class="pr">[{n0 + 2}]:</div><div class="src">{hl("df[\"humidity\"].mean()")}</div></div>')
        cells.append(f'<div class="cell"><div class="pr"></div><div class="outp trace"><span style="color:#d33">KeyError</span>                                  Traceback (most recent call last)\n'
                     f'Cell In[{n0 + 2}], line 1\n----&gt; 1 df["humidity"].mean()\n\n<span style="color:#d33">KeyError</span>: \'humidity\'</div></div>')
        act, det, hint = "a notebook cell raised a KeyError", ["red traceback under the last cell", "KeyError: 'humidity'", "earlier cells ran fine"], "KeyError: 'humidity'"
    elif st == "running":
        cells.append(f'<div class="cell act"><div class="pr">[*]:</div><div class="src">{hl(src3)}</div></div>')
        act, det, hint = "running a cell in a data notebook", ["cell marked [*], still running", "line chart of temperatures above", "table preview of the data"], "Weather readings notebook, cell running"
    else:
        cut = r.randint(len(src3) // 2, len(src3))
        cells.append(f'<div class="cell act"><div class="pr">[ ]:</div><div class="src">{hl(src3[:cut])}<span class="caret"></span></div></div>')
        act, det, hint = "writing code in a data notebook", ["typing in a new cell", "line chart output above", "table of readings"], "Weather readings notebook"
    tool = "".join(f"<span>{x}</span>" for x in [ic("save"), ic("add"), ic("cut"), ic("copy"), ic("paste"), ic("play"), ic("stop"), ic("refresh"), "Code &#9662;"]) + '<span class="f1"></span><span>Python 3 (ipykernel) &#9675;</span>'
    menus = "".join(f"<span>{c.t(k)}</span>" for k in ["file", "edit", "view", "run", "help"])
    body = (f'<div class="nb"><div class="tool" data-r="1"><b>{E(c.app)}</b>{menus}</div><div class="tool" data-r="2">{tool}</div>'
            f'<div class="cells" data-r="3">{"".join(cells)}</div></div>')
    return out(body=body, css=NB_CSS, frame=r.choice(["browser", "app"]), title=f"weather.ipynb - {c.app}", url=f"localhost:8888/lab/tree/weather.ipynb",
               activity=act, details=det, text_hint=hint, not_visible=r.sample(["the raw CSV file", "the editor", "the terminal", "the full dataset"], 3),
               extra={"code_lang": "python", "snippet": "nb_weather"},
               motion={"kind": "loading", "pct": 0, "speed": 0} if st == "running" else None)


# ---------------------------------------------------------------- video

VID_CSS = """
.vp{position:relative;background:#000;overflow:hidden}
.vp canvas.k{position:absolute;inset:0}
.vctl{position:absolute;left:0;right:0;bottom:0;padding:0 14px 8px;background:linear-gradient(transparent,rgba(0,0,0,.7));color:#fff}
.vctl .bar{height:4px;background:rgba(255,255,255,.3);margin-bottom:8px;position:relative}.vctl .bar i{position:absolute;left:0;top:0;bottom:0;background:var(--acc)}
.vctl .row{gap:18px;font-size:13px}.vctl .ic{font-size:18px}
.bigplay{position:absolute;left:50%;top:50%;width:68px;height:68px;margin:-34px;border-radius:50%;background:rgba(0,0,0,.6);color:#fff;display:flex;align-items:center;justify-content:center;font-size:28px}
.adtag{position:absolute;left:12px;bottom:46px;background:rgba(0,0,0,.6);color:#fff;padding:6px 10px;border-radius:4px;font-size:13px}
.skip{position:absolute;right:0;bottom:56px;background:rgba(0,0,0,.75);color:#fff;padding:10px 18px;font-size:15px;border:1px solid rgba(255,255,255,.4);border-right:0}
.adbar i{background:#f2c94c!important}
.vtitle{font-size:20px;font-weight:700;margin:12px 0 8px}
.chrow{display:flex;align-items:center;gap:10px}
.sub{background:var(--fg);color:var(--bg);border-radius:999px;padding:8px 16px;font-weight:600}
.desc{background:var(--s2);border-radius:10px;padding:10px 12px;margin-top:12px;font-size:13px}
.rec{display:flex;gap:8px;margin-bottom:8px}.rec .t{font-weight:600;font-size:13.5px;line-height:1.35}.rec .m{font-size:12px;color:var(--mut)}
.cm{display:flex;gap:12px;margin:14px 0}.cm .n{font-weight:600;font-size:13px}
.livebadge{background:#e91916;color:#fff;font-weight:700;padding:2px 6px;border-radius:4px;font-size:12px}
.lchat{width:320px;border-left:1px solid var(--bd);display:flex;flex-direction:column;background:var(--s1);flex:none}
.lchat .msgs{flex:1;overflow:hidden;padding:8px 12px;font-size:13px;line-height:1.5;display:flex;flex-direction:column;justify-content:flex-end}
.tile{position:relative;border-radius:10px;overflow:hidden;background:#3a3a3f}
.tile .nm{position:absolute;left:8px;bottom:8px;background:rgba(0,0,0,.55);color:#fff;padding:2px 8px;border-radius:4px;font-size:13px}
.tile.spk{box-shadow:0 0 0 3px #4ade80 inset}
.cbar{display:flex;justify-content:center;gap:12px;padding:12px;flex:none}
.cbar span{width:46px;height:46px;border-radius:50%;background:var(--s2);display:flex;align-items:center;justify-content:center;font-size:18px}
.cbar .leave{background:#d92d20;color:#fff;width:auto;padding:0 18px;border-radius:24px;font-weight:600;font-size:14px}
"""


def _vctl(c, cur, dur, paused, extra_cls=""):
    p = cur / dur
    fm = lambda s: f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{(s // 60) % 60:02d}:{s % 60:02d}"
    return (f'<div class="vctl {extra_cls}"><div class="bar"><i data-prog style="width:{p * 100:.1f}%"></i></div><div class="row">{ic("play" if paused else "pause")}{ic("next")}{ic("vol")}'
            f'<span><span data-time>{fm(cur)}</span> / {fm(dur)}</span><span class="f1"></span>{ic("gear")}{ic("full")}</div></div>')


def tpl_video_long(c):
    r, st = c.rng, c.state
    title = c.p("video_title")
    chan = E(r.choice(["Fieldnotes", "Slow Workshop", "Pocket Kitchen", "Quiet Peaks", "Chord Garden", "Tinker Bench", "Map & Compass"]))
    dur = r.randint(240, 3600)
    cur = r.randint(5, dur - 5)
    kind = r.choice(["landscape", "city", "interior", "food", "cam", "abstract"])
    paused = st == "paused"
    show_ctl = paused or st in ("ad",) or r.random() < 0.5
    player_inner = c.canvas("scene", kind if st != "ad" else "product", anim=st in ("playing", "fullscreen"))
    nv = ["the video's full description", "who uploaded it before", "the viewer's watch history", "the sound"]
    if st == "ad":
        prod = c.p("product")
        player_inner += (f'<div class="adtag">{c.t("ad")} &middot; 0:{r.randint(1, 25):02d} &middot; {prod}</div><div class="skip">{c.t("skip_ad")} {ic("next")}</div>'
                         + _vctl(c, r.randint(1, 10), r.randint(15, 30), False, "adbar"))
    elif paused:
        player_inner += f'<div class="bigplay">{ic("play")}</div>' + _vctl(c, cur, dur, True)
    elif show_ctl:
        player_inner += _vctl(c, cur, dur, False)
    else:
        player_inner += f'<div class="vctl" style="background:none;padding:0"><div class="bar" style="margin:0;height:3px"><i data-prog style="width:{cur / dur * 100:.1f}%"></i></div></div>'
    motion = {"kind": "video", "pos": cur, "dur": dur} if st in ("playing", "fullscreen") else None
    if st == "fullscreen":
        body = (f'<div class="app" style="background:#000"><div class="vp" style="position:absolute;inset:0" data-r="1">{player_inner}'
                f'<div style="position:absolute;left:24px;top:18px;color:#fff;font-size:22px;text-shadow:0 1px 4px #000">{title}</div></div></div>')
        return out(body=body, css=BASE_CSS + VID_CSS, frame="full", title=U(title), activity=f"watching a video fullscreen: {U(title)}",
                   details=["video fills the screen", f"title: {U(title)}", "playing"], text_hint=U(title), not_visible=r.sample(nv + ["the comments", "the channel name"], 3), motion=motion)
    recs = "".join(f'<div class="rec"><div class="thumbc" style="width:168px;height:94px">{c.canvas("scene", r.choice(["landscape", "city", "food", "abstract", "interior", "cam"]))}<span class="dur">{r.randint(1, 40)}:{r.randint(10, 59)}</span></div>'
                   f'<div class="col" style="gap:3px"><div class="t">{c.p("video_title")}</div><div class="m">{E(r.choice(["Fieldnotes", "Low Orbit", "Hearthside Cooking", "Daily Drift", "Patchbay"]))}</div><div class="m">{c.t("views", n=c.num(900, 3_000_000))}</div></div></div>'
                   for _ in range(8))
    subs = c.num(1000, 4_000_000)
    views = c.num(1000, 9_000_000)
    info = (f'<div class="vtitle">{title}</div><div class="chrow">{c.avatar(chan, 40)}<div class="col"><b>{chan}</b><span class="mut" style="font-size:12px">{c.t("subscribers", n=subs)}</span></div>'
            f'<span class="sub" style="margin-left:14px">{c.t("subscribe")}</span><span class="f1"></span><span class="btno pill">{ic("like")} {c.num(100, 90000)}</span><span class="btno pill">{ic("share")} {c.t("share")}</span></div>'
            f'<div class="desc"><b>{c.t("views", n=views)} &middot; {date_str(c)}</b><div>{c.p("post")}</div></div>')
    shift = ""
    comments = ""
    if st == "comments_open":
        cms = "".join(f'<div class="cm">{c.avatar(nm, 36)}<div><div class="n">@{nm} <span class="mut" style="font-weight:400">{c.ago()}</span></div><div>{c.p("comment")}</div>'
                      f'<div class="mut" style="font-size:12px;margin-top:4px">{ic("like")} {r.randint(0, 900)} &nbsp; {c.t("reply")}</div></div></div>' for nm in (c.nick() for _ in range(7)))
        ncm = r.randint(20, 9000)
        comments = (f'<div style="margin-top:18px"><b style="font-size:18px">{c.t("comments_n", n=ncm)}</b><div class="row" style="gap:12px;margin-top:12px">{c.avatar("me", 36)}'
                    f'<div class="f1" style="border-bottom:1px solid var(--bd);padding:6px 0;color:var(--mut)">{c.t("add_comment")}</div></div>{cms}</div>')
        shift = f"margin-top:-{r.randint(260, 420)}px"
    body = (f'<div class="app"><div class="hdr" data-r="1">{ic("menu")}<span class="logo"><i></i>{E(c.app)}</span><span class="f1"></span>'
            f'<div class="inp pill" style="width:40%;display:flex;justify-content:space-between"><span>{c.t("search")}</span>{ic("search")}</div><span class="f1"></span>{ic("bell")}{c.avatar("me", 32)}</div>'
            f'<div class="row f1" style="align-items:flex-start;gap:24px;padding:20px 24px 0;overflow:hidden"><div class="f1" style="{shift}" data-r="2"><div class="vp" style="aspect-ratio:16/9;border-radius:12px">{player_inner}</div>{info}{comments}</div>'
            f'<div style="width:400px;flex:none" data-r="3">{recs}</div></div></div>')
    act = {"playing": f"watching a video: {U(title)}", "paused": f"paused a video: {U(title)}", "ad": "an ad is playing before the video",
           "comments_open": f"reading comments under a video: {U(title)}"}[st]
    det = {"playing": [f"channel {U(chan)}", f"{U(c.t('views', n=views))}", "recommended videos on the right"],
           "paused": ["play button shown, video paused", f"channel {U(chan)}", "progress bar part way"],
           "ad": ["'Skip ad' button visible", "ad counter in the player", "video has not started yet"],
           "comments_open": ["comment list visible", "player scrolled partly out of view", f"channel {U(chan)}"]}[st]
    return out(body=body, css=BASE_CSS + VID_CSS, frame="browser", title=f"{U(title)} - {c.app}", url=f"{c.app.lower()}.tv/watch?v={c.seed2():x}",
               activity=act, details=det, text_hint=f"{U(title)} by {U(chan)}", not_visible=r.sample(nv, 3), motion=motion)


def tpl_video_short(c):
    r, st = c.rng, c.state
    user = c.nick()
    cap = c.p("post")
    kind = r.choice(["cam", "food", "landscape", "city", "interior"])
    inner = c.canvas("scene", kind if st != "ad" else "product", anim=st == "playing")
    likes, cms = c.num(100, 2_000_000), c.num(10, 90000)
    if st == "paused":
        inner += f'<div class="bigplay" style="background:none;font-size:64px">{ic("play")}</div>'
    if st == "ad":
        cap = c.p("product")
        inner += f'<div style="position:absolute;left:14px;bottom:96px;background:rgba(255,255,255,.85);color:#111;padding:3px 8px;border-radius:4px;font-size:12px">{c.t("sponsored")}</div>'
        inner += f'<div style="position:absolute;left:14px;right:14px;bottom:20px;background:var(--acc);color:#fff;text-align:center;padding:10px;border-radius:6px;font-weight:600">{c.t("buy_now")}</div>'
    over = (f'<div style="position:absolute;left:14px;right:70px;bottom:{70 if st == "ad" else 24}px;color:#fff;text-shadow:0 1px 3px #000"><b>@{user}</b><div style="font-size:14px;margin-top:4px">{cap}</div>'
            f'<div style="font-size:12px;margin-top:6px">{ic("music")} {E(r.choice(["original sound", "Slow Tide", "Neon Rain", "Paper Lanterns"]))}</div></div>'
            f'<div class="col" style="position:absolute;right:10px;bottom:110px;gap:18px;color:#fff;align-items:center;font-size:12px;text-shadow:0 1px 3px #000">'
            f'{c.avatar(user, 44)}<div class="col" style="align-items:center">{ic("heart")}<span>{likes}</span></div><div class="col" style="align-items:center">{ic("comment")}<span>{cms}</span></div>'
            f'<div class="col" style="align-items:center">{ic("share")}<span>{c.t("share")}</span></div></div>'
            f'<div style="position:absolute;left:0;right:0;bottom:0;height:3px;background:rgba(255,255,255,.3)"><i data-prog style="display:block;height:100%;width:{r.randint(5, 95)}%;background:#fff"></i></div>')
    nav = "".join(f'<div class="it {"on" if i == 0 else ""}">{ic(n)} {c.t(k)}</div>' for i, (n, k) in enumerate([("homei", "for_you"), ("person", "following"), ("search", "explore"), ("msg", "messages"), ("person", "profile")]))
    side = ""
    if st == "comments_open":
        cl = "".join(f'<div class="cm">{c.avatar(nm, 32)}<div><div class="n">{nm}</div><div style="font-size:14px">{c.p("comment")}</div><div class="mut" style="font-size:12px">{c.ago()} &middot; {c.t("reply")}</div></div></div>' for nm in (c.nick() for _ in range(8)))
        side = f'<div style="width:380px;border-left:1px solid var(--bd);padding:16px;overflow:hidden;flex:none" data-r="3"><b>{c.t("comments_n", n=cms)}</b>{cl}<div class="inp" style="margin-top:10px">{c.t("add_comment")}</div></div>'
    body = (f'<div class="app"><div class="row f1" style="align-items:stretch;min-height:0"><div class="sb" style="width:220px" data-r="1"><div class="logo" style="padding:8px 12px 16px"><i></i>{E(c.app)}</div>{nav}</div>'
            f'<div class="f1" style="display:flex;justify-content:center;padding:16px 0;min-width:0" data-r="2"><div class="vp" style="height:100%;aspect-ratio:9/16;border-radius:14px">{inner}{over}</div></div>{side}</div></div>')
    act = {"playing": f"watching short vertical videos on {c.app}", "paused": f"paused a short video on {c.app}", "ad": "a sponsored short video is showing",
           "comments_open": "reading comments on a short video"}[st]
    det = [f"posted by @{U(user)}", f"{likes} likes", {"playing": "vertical video playing", "paused": "big play icon over the video", "ad": "'Sponsored' tag and buy button",
                                                    "comments_open": "comments panel open on the right"}[st]]
    return out(body=body, css=BASE_CSS + VID_CSS, frame="browser", title=f"{c.app}", url=f"{c.app.lower()}.app/@{U(user)}/video/{c.seed2()}", activity=act,
               details=det, text_hint=f"@{U(user)}: {U(cap)}", not_visible=r.sample(["the sound", "the previous video", "the poster's real name", "how long they've been scrolling"], 3),
               motion={"kind": "video", "pos": 3, "dur": 30} if st == "playing" else None)


def tpl_video_live(c):
    r, st = c.rng, c.state
    streamer = c.nick()
    gname = r.choice(["Ironveil Protocol", "Blockhollow", "Gem Cascade", "Nitro Ribbon", "Saltmarch", "Just Chatting", "Art"])
    genre = {"Ironveil Protocol": "shooter", "Blockhollow": "sandbox", "Gem Cascade": "puzzle", "Nitro Ribbon": "racing", "Saltmarch": "rpg"}.get(gname)
    inner = c.canvas("game", genre, anim=st != "paused") if genre else c.canvas("scene", "cam" if gname == "Just Chatting" else "abstract", anim=st != "paused")
    if genre:
        inner += f'<div style="position:absolute;right:12px;bottom:56px;width:22%;aspect-ratio:4/3;border:2px solid #fff;border-radius:6px;overflow:hidden">{c.canvas("scene", "cam", anim=True)}</div>'
    watching = c.num(30, 90000)
    inner += f'<div style="position:absolute;left:12px;top:12px" class="row"><span class="livebadge">{c.t("live")}</span><span style="color:#fff;margin-left:8px;font-size:13px;text-shadow:0 1px 2px #000">{c.t("watching", n=watching)}</span></div>'
    if st == "paused":
        inner += f'<div class="bigplay">{ic("play")}</div>' + _vctl(c, 0, 1, True).replace('<span><span data-time>0:00</span> / 0:00</span>', f'<span class="livebadge">{c.t("live")}</span>')
    elif st == "ad":
        inner += f'<div class="dim" style="background:rgba(0,0,0,.8)"></div><div class="center" style="position:absolute;left:0;right:0;top:40%;text-align:center;color:#fff"><div style="font-size:14px">{c.t("ad")} 0:{r.randint(5, 30):02d}</div><div style="font-size:22px;margin-top:8px">{c.p("product")}</div></div>'
    msgs = "".join(f'<div><b style="color:hsl({r.randint(0, 360)},70%,{45 if not c.dark else 65}%)">{c.nick()}</b>: {r.choice([c.p("chat"), "GG", "lol", "pog", "o7", "hi from " + r.choice(["Lisbon", "Hanoi", "Osaka", "Lyon", "Busan"])])}</div>' for _ in range(18))
    chat = f'<div class="lchat" data-r="3"><div style="padding:10px;border-bottom:1px solid var(--bd);text-align:center;font-weight:600">{c.t("live_chat")}</div><div class="msgs">{msgs}</div><div style="padding:10px"><div class="inp">{c.t("say_something")}</div></div></div>'
    title = c.p("video_title") if gname in ("Art", "Just Chatting") else E(r.choice([f"chill {gname} run, chat decides", f"ranked grind day {r.randint(2, 99)}", f"first time playing {gname}!", "late night stream"]))
    motion = {"kind": "video", "pos": 0, "dur": 1} if st == "playing" else None
    if st == "fullscreen":
        body = f'<div class="app" style="background:#000"><div class="vp" style="position:absolute;inset:0" data-r="1">{inner}</div></div>'
        return out(body=body, css=BASE_CSS + VID_CSS, frame="full", title=U(title), activity=f"watching {U(streamer)}'s livestream fullscreen",
                   details=[f"LIVE badge, {watching} watching", f"stream content: {gname}", "chat hidden"], text_hint=f"LIVE, {watching} watching",
                   not_visible=["the chat", "the stream title", "the streamer's name"], motion={"kind": "video", "pos": 0, "dur": 1})
    follows = "".join(f'<div class="it" style="padding:6px 10px">{c.avatar(n, 28)}<div class="col f1" style="min-width:0"><b style="font-size:13px" class="ell">{n}</b><span class="mut ell" style="font-size:12px">{E(r.choice(["Blockhollow", "Just Chatting", "Gem Cascade", "Music"]))}</span></div><span style="font-size:12px"><span style="color:#e91916">&#9679;</span> {c.num(10, 9000)}</span></div>' for n in (c.nick() for _ in range(7)))
    body = (f'<div class="app"><div class="hdr" data-r="1"><span class="logo"><i></i>{E(c.app)}</span><span>{c.t("following")}</span><span>{c.t("explore")}</span><span class="f1"></span><div class="inp" style="width:30%">{c.t("search")}</div><span class="f1"></span>{c.avatar("me", 30)}</div>'
            f'<div class="row f1" style="align-items:stretch;min-height:0"><div class="sb" style="width:250px;background:var(--s1)" data-r="4">{follows}</div>'
            f'<div class="f1 col" style="min-width:0;overflow:hidden" data-r="2"><div class="vp" style="aspect-ratio:16/9;width:100%">{inner}</div><div class="row" style="gap:12px;padding:12px 18px">{c.avatar(streamer, 56)}'
            f'<div class="col f1"><b style="font-size:18px">{streamer}</b><span style="font-weight:600">{title}</span><span class="blu" style="font-size:13px">{E(gname)}</span></div><span class="btnp">{c.t("following")}</span></div></div>{chat}</div></div>')
    act = {"playing": f"watching {U(streamer)}'s livestream of {gname}", "paused": f"paused {U(streamer)}'s livestream", "ad": f"an ad break on {U(streamer)}'s livestream"}[st]
    return out(body=body, css=BASE_CSS + VID_CSS, frame="browser", title=f"{U(streamer)} - {c.app}", url=f"{c.app.lower()}.tv/{U(streamer)}", activity=act,
               details=[f"LIVE, {watching} watching", f"category: {gname}", "live chat scrolling on the right"], text_hint=f"{U(streamer)}: {U(title)}",
               not_visible=r.sample(["the stream's sound", "the streamer's real name", "how long the stream has run", "past broadcasts"], 3), motion=motion)


def tpl_video_call(c):
    r, st = c.rng, c.state
    n = r.randint(2, 9)
    names = [c.nick() for _ in range(n - 1)] + [c.t("you")]
    spk = r.randrange(n)
    cols = 1 if n <= 1 else 2 if n <= 4 else 3
    tiles = []
    for i, nm in enumerate(names):
        cam = r.random() < 0.6
        content = c.canvas("scene", "cam", anim=True) if cam else f'<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center">{c.avatar(nm, 80)}</div>'
        mic = f'<span class="ic" style="margin-left:6px">&#x{I["micoff"]};</span>' if r.random() < 0.4 else ""
        tiles.append(f'<div class="tile {"spk" if i == spk else ""}">{content}<span class="nm">{nm}{mic}</span></div>')
    title = E(r.choice(["Weekly sync", "Design review", "Project kickoff", "Study group", "Family call", "1:1"]))
    tm = f"{r.randint(0, 1):02d}:{r.randint(0, 59):02d}:{r.randint(0, 59):02d}"
    top = f'<div class="row" style="padding:10px 16px;gap:12px;flex:none" data-r="1"><b>{title}</b><span class="mut">{tm}</span><span class="f1"></span><span>{ic("person")} {n}</span></div>'
    ctl = (f'<div class="cbar" data-r="9"><span>{ic("mic")}</span><span>{ic("video")}</span><span>{ic("upload")}</span><span>{ic("msg")}</span><span>{ic("more")}</span>'
           f'<span class="leave">{ic("phone")} {c.t("leave")}</span></div>')
    side = ""
    if st == "screen_share":
        pres = names[r.randrange(n - 1)]
        slide = (f'<div style="position:absolute;inset:6%;background:#fff;color:#222;padding:5%;"><div style="font-size:28px;font-weight:700;color:hsl({c.hue},50%,35%)">{c.p("slide_title")}</div>'
                 f'<ul style="margin:20px 0 0 24px;font-size:18px;line-height:1.8">' + "".join(f"<li>{b}</li>" for b in c.p("bullet", 3)) + "</ul></div>")
        main = (f'<div class="row f1" style="gap:10px;padding:0 12px;min-height:0;align-items:stretch" data-r="2"><div class="tile f1" style="background:#222">{slide}'
                f'<span class="nm">{c.t("is_presenting", name=U(pres))}</span></div><div class="col" style="width:220px;gap:8px">' + "".join(t.replace('class="tile', 'style="height:124px;flex:none" class="tile') for t in tiles[:4]) + "</div></div>")
        act, det = f"in a video call, {U(pres)} is sharing a slide", [f"{U(pres)} is presenting", f"{n} participants", "camera tiles on the right"]
    else:
        grid = f'<div class="f1" style="display:grid;grid-template-columns:repeat({cols},1fr);gap:10px;padding:0 12px;min-height:0" data-r="2">{"".join(tiles)}</div>'
        if st == "chat_open":
            msgs = "".join(f'<div style="margin-bottom:10px"><b style="font-size:12px">{c.nick()}</b> <span class="mut" style="font-size:11px">{c.clock()}</span><div>{c.p("chat")}</div></div>' for _ in range(6))
            side = f'<div style="width:300px;border-left:1px solid var(--bd);padding:12px;display:flex;flex-direction:column;flex:none" data-r="3"><b>{c.t("chat")}</b><div class="f1" style="margin-top:12px;overflow:hidden">{msgs}</div><div class="inp">{c.t("type_message")}</div></div>'
        main = f'<div class="row f1" style="align-items:stretch;min-height:0">{grid}{side}</div>'
        act = f"in a video call with {n - 1} other people" + (", chat panel open" if st == "chat_open" else "")
        det = [f"{n} participants in a grid", f"{U(names[spk])} is speaking (green outline)", "chat panel open" if st == "chat_open" else "control bar with a red leave button"]
    body = f'<div class="app" style="background:{"#1b1b1f" if c.dark else "#f0f0f3"}">{top}{main}{ctl}</div>'
    return out(body=body, css=BASE_CSS + VID_CSS, frame="app", title=f"{U(title)} | {c.app}", activity=act, details=det, text_hint=f"meeting '{U(title)}', {tm}",
               not_visible=r.sample(["what people are saying", "the meeting agenda", "participants' real names", "the recording status"], 3),
               motion={"kind": "video", "pos": 0, "dur": 1})


# ---------------------------------------------------------------- feeds

FEED_CSS = """
.post{display:flex;gap:12px;padding:14px 16px;border-bottom:1px solid var(--bd)}
.post .nm{font-weight:700}.post .hd{color:var(--mut)}
.post .acts{display:flex;gap:44px;margin-top:10px;color:var(--mut);font-size:13px}
.post .img{margin-top:10px;border-radius:14px;overflow:hidden;height:280px;border:1px solid var(--bd)}
.trend div{padding:10px 16px}.trend .k{font-size:12px;color:var(--mut)}
.modal{position:absolute;left:50%;top:10%;transform:translateX(-50%);width:600px;background:var(--bg);border-radius:16px;padding:16px;box-shadow:0 10px 40px rgba(0,0,0,.4);z-index:5}
.thr{display:flex;gap:14px;padding:12px 16px;border-bottom:1px solid var(--bd);align-items:center}
.thr .v{width:46px;text-align:center;font-weight:700;color:var(--mut);flex:none}
.tag{font-size:11px;padding:2px 8px;border-radius:10px;background:var(--hov);margin-left:6px}
.fpost{display:flex;border:1px solid var(--bd);border-radius:6px;margin:12px 0;background:var(--s1)}
.fpost .us{width:150px;padding:14px;border-right:1px solid var(--bd);display:flex;flex-direction:column;align-items:center;gap:6px;font-size:12px;flex:none}
.fpost .tx{padding:14px;line-height:1.6;flex:1}
.mast{font-family:var(--serif);font-size:40px;font-weight:700;text-align:center;padding:14px 0 6px}
.nnav{display:flex;justify-content:center;gap:26px;border-top:1px solid var(--fg);border-bottom:1px solid var(--bd);padding:8px 0;font-size:14px;font-weight:600}
.serif{font-family:var(--serif)}
.pcard{border:1px solid var(--bd);border-radius:8px;overflow:hidden;background:var(--s1)}
.pcard .im{height:180px}
.pcard .b{padding:10px;font-size:13.5px;display:flex;flex-direction:column;gap:4px}
.stars{color:#f5a623;letter-spacing:1px}
.pr2{font-size:20px;font-weight:700}
"""


def _feed_post(c, img=None):
    r = c.rng
    nm = c.nick()
    im = f'<div class="img">{c.canvas("scene", r.choice(["landscape", "food", "city", "interior", "abstract"]))}</div>' if (img or (img is None and r.random() < 0.4)) else ""
    return (f'<div class="post">{c.avatar(nm, 42)}<div class="f1"><div><span class="nm">{nm}</span> <span class="hd">@{nm.lower() if nm.isascii() else "u" + str(r.randint(100, 999))} &middot; {c.ago()}</span></div>'
            f'<div style="margin-top:4px;line-height:1.45">{c.p("post")}</div>{im}<div class="acts"><span>{ic("comment")} {r.randint(0, 300)}</span><span>{ic("sync")} {r.randint(0, 900)}</span>'
            f'<span>{ic("heart")} {c.num(0, 20000)}</span><span>{ic("share")}</span></div></div></div>')


def tpl_feed_social(c):
    r, st = c.rng, c.state
    nav = "".join(f'<div class="it {"on" if i == 0 else ""}" style="font-size:18px">{ic(n)} {c.t(k)}</div>' for i, (n, k) in enumerate([("homei", "home"), ("search", "explore"), ("bell", "notifications"), ("mail", "messages"), ("bookmark", "more"), ("person", "profile")]))
    left = f'<div class="sb" style="width:260px;padding-top:12px" data-r="1"><div class="logo" style="padding:6px 12px 16px"><i></i>{E(c.app)}</div>{nav}<div class="btnp pill" style="margin-top:16px;text-align:center;padding:12px">{c.t("post")}</div></div>'
    tags = ["#" + E(x) for x in r.sample(["BookshelfDay", "RiverWalk", "LentilSoup", "DrawingDaily", "NewBusLine", "RainyMorning", "WeekendBuild", "TeaTime"], 5)]
    trend = "".join(f'<div><div class="k">{c.t("trending")}</div><b>{t}</b><div class="k">{c.t("posts_n", n=c.num(1000, 200000))}</div></div>' for t in tags)
    right = f'<div style="width:330px;padding:12px 20px;flex:none" data-r="3"><div class="inp pill">{ic("search")} {c.t("search")}</div><div class="card trend" style="margin-top:14px;padding:6px 0"><b style="padding:10px 16px;display:block;font-size:18px">{c.t("trending")}</b>{trend}</div></div>'
    motion = None
    if st == "reading":
        nm = c.nick()
        main = (f'<div class="row" style="padding:12px 16px;gap:20px;font-size:18px;font-weight:700">{ic("back")} {c.t("post")}</div><div style="padding:12px 16px;border-bottom:1px solid var(--bd)"><div class="row" style="gap:10px">{c.avatar(nm, 46)}<b>{nm}</b></div>'
                f'<div style="font-size:20px;line-height:1.45;margin:12px 0">{c.p("post")}</div><div class="img" style="height:300px;border-radius:14px;overflow:hidden">{c.canvas("scene", r.choice(["landscape", "food", "city"]))}</div>'
                f'<div class="mut" style="margin:10px 0">{c.clock()} &middot; {date_str(c)} &middot; {c.t("views", n=c.num(1000, 900000))}</div></div>'
                + "".join(_feed_post(c, img=False) for _ in range(4)))
        act, det = f"reading one post and its replies on {c.app}", [f"post by {U(nm)} opened", "replies listed below", "trending list on the right"]
        hint = f"post by {U(nm)}"
    else:
        posts = "".join(_feed_post(c) for _ in range(14))
        tabs = f'<div class="row" style="border-bottom:1px solid var(--bd)"><div class="f1" style="text-align:center;padding:14px;font-weight:700;border-bottom:3px solid var(--acc)">{c.t("for_you")}</div><div class="f1 mut" style="text-align:center;padding:14px">{c.t("following")}</div></div>'
        comp = f'<div class="row" style="padding:14px 16px;gap:12px;border-bottom:1px solid var(--bd)">{c.avatar("me", 42)}<span class="mut f1" style="font-size:18px">{c.t("whats_new")}</span><span class="btnp pill">{c.t("post")}</span></div>'
        main = tabs + comp + posts
        act, det = f"scrolling the home feed on {c.app}", ["feed of short posts", "some posts with photos", "trending topics on the right"]
        hint = f"{U(c.t('for_you'))} feed"
        if st == "scrolling":
            motion = {"kind": "scroll"}
    modal = ""
    if st == "composing":
        txt = c.p("post")
        cut = r.randint(len(txt) // 3, len(txt))
        modal = (f'<div class="dim"></div><div class="modal" data-r="5"><div class="row" style="justify-content:space-between">{ic("x")}<span class="blu">{c.t("drafts")}</span></div>'
                 f'<div class="row" style="gap:12px;margin:16px 0;align-items:flex-start">{c.avatar("me", 42)}<div style="font-size:19px;line-height:1.4">{txt[:cut]}<span class="caret"></span></div></div>'
                 f'<div class="row" style="border-top:1px solid var(--bd);padding-top:12px;gap:14px;color:var(--acc)">{ic("photo")}{ic("globe")}{ic("pin")}<span class="f1"></span><span class="mut">{cut}/280</span><span class="btnp pill">{c.t("post")}</span></div></div>')
        act, det = f"writing a new post on {c.app}", ["compose box open over the feed", f"draft text: {U(txt[:cut])[:60]}", "post button ready"]
        hint = f"draft: {U(txt[:cut])}"
    body = (f'<div class="app"><div class="row f1" style="justify-content:center;align-items:stretch;min-height:0">{left}<div style="width:600px;border-left:1px solid var(--bd);border-right:1px solid var(--bd);flex:none" class="scrolly" data-scroll data-r="2">{main}</div>{right}</div>{modal}</div>')
    return out(body=body, css=BASE_CSS + FEED_CSS, frame="browser", title=f"{U(c.t('home'))} / {c.app}", url=f"{c.app.lower()}.social/home", activity=act, details=det, text_hint=hint,
               not_visible=r.sample(["direct messages", "who the user follows", "notifications content", "the user's own profile"], 3), motion=motion)


def tpl_feed_forum(c):
    r, st = c.rng, c.state
    board = E(r.choice(["Gardening", "PC Building", "Film Photography", "Beginners", "Cooking", "Cycling"]))
    hdr = (f'<div class="hdr" data-r="1"><span class="logo"><i></i>{E(c.app)}</span><span class="mut">/ {board}</span><span class="f1"></span><div class="inp" style="width:28%">{ic("search")} {c.t("search")}</div>'
           f'<span class="btnp">{c.t("new_thread")}</span>{c.avatar("me", 30)}</div>')
    motion = None
    if st == "scrolling":
        rows = "".join(f'<div class="thr"><div class="v">{r.randint(-3, 900)}</div><div class="f1"><b>{c.p("forum_title")}</b><span class="tag">{E(r.choice(["question", "discussion", "help", "showcase"]))}</span>'
                       f'<div class="mut" style="font-size:12px;margin-top:4px">{c.nick()} &middot; {c.ago()}</div></div><div class="mut" style="width:120px;font-size:13px">{c.t("replies_n", n=r.randint(0, 400))}</div></div>' for _ in range(22))
        main = f'<div class="row" style="padding:12px 16px;gap:12px"><b style="font-size:20px">{board}</b><span class="f1"></span><span class="btno">{c.t("sort_newest")}</span></div>{rows}'
        act, det, hint = f"scrolling the {U(board)} board on {c.app}", ["list of threads with vote counts", "reply counts per thread", "new thread button"], f"board {U(board)}"
        motion = {"kind": "scroll"}
    else:
        title = c.p("forum_title")
        op = c.nick()
        posts = [(op, c.p("post") + " " + c.p("doc"))] + [(c.nick(), c.p("post")) for _ in range(4)]
        ph = "".join(f'<div class="fpost"><div class="us">{c.avatar(u, 48)}<b>{u}</b><span class="mut">{c.t("joined", n=r.randint(2012, 2026))}</span></div>'
                     f'<div class="tx"><div class="mut" style="font-size:12px;margin-bottom:6px">{c.ago()} &middot; #{i + 1}</div>{t}<div class="mut" style="margin-top:10px;font-size:12px">{ic("like")} {r.randint(0, 99)} &nbsp; {c.t("reply")}</div></div></div>'
                     for i, (u, t) in enumerate(posts))
        main = f'<div style="padding:12px 24px"><div style="font-size:24px;font-weight:700">{title}</div><div class="mut">{board} &middot; {c.t("replies_n", n=len(posts) - 1 + r.randint(0, 50))}</div>{ph}'
        if st == "composing":
            txt = c.p("post")
            cut = r.randint(len(txt) // 3, len(txt))
            main += (f'<div class="card" style="padding:10px"><div class="row" style="gap:14px;border-bottom:1px solid var(--bd);padding-bottom:8px">{ic("bold")}{ic("italic")}{ic("underline")}{ic("photo")}{ic("code")}</div>'
                     f'<div style="min-height:90px;padding:10px 4px">{txt[:cut]}<span class="caret"></span></div><div class="row" style="gap:8px;justify-content:flex-end"><span class="btno">{c.t("cancel")}</span><span class="btnp">{c.t("submit")}</span></div></div>')
            act, det, hint = f"writing a reply in a forum thread on {c.app}", [f"thread: {U(title)}", "reply editor open at the bottom", f"draft: {U(txt[:cut])[:60]}"], f"thread '{U(title)}', reply draft"
        else:
            act, det, hint = f"reading a forum thread on {c.app}", [f"thread: {U(title)}", f"started by {U(op)}", f"{len(posts)} posts visible"], f"thread '{U(title)}'"
        main += "</div>"
        if st == "composing":
            main = main.replace('<div style="padding:12px 24px">', f'<div style="padding:12px 24px;margin-top:-{r.randint(200, 500)}px">', 1)
    body = f'<div class="app">{hdr}<div class="row f1" style="justify-content:center;align-items:stretch;min-height:0"><div style="width:min(1000px,100%)" class="scrolly" data-scroll data-r="2">{main}</div></div></div>'
    return out(body=body, css=BASE_CSS + FEED_CSS, frame="browser", title=f"{U(board)} - {c.app}", url=f"{c.app.lower().replace(' ', '')}.org/b/{U(board).lower().replace(' ', '-')}",
               activity=act, details=det, text_hint=hint, not_visible=r.sample(["private messages", "the user's own posts", "moderator tools", "the forum rules"], 3), motion=motion)


def tpl_feed_news(c):
    r, st = c.rng, c.state
    secs = "".join(f"<span>{c.t(k)}</span>" for k in ["world", "business", "tech", "science", "sport"])
    top = f'<div data-r="1"><div class="row" style="padding:6px 24px;font-size:12px" ><span>{weekday(c.lang, r.randint(0, 6))}, {date_str(c)}</span><span class="f1"></span><span>{ic("search")}</span></div><div class="mast">{E(c.app)}</div><div class="nnav">{secs}</div></div>'
    motion = None
    if st == "scrolling":
        lead = c.p("headline")
        side = "".join(f'<div style="padding:10px 0;border-bottom:1px solid var(--bd)"><div class="serif" style="font-size:17px;font-weight:700">{c.p("headline")}</div><div class="mut" style="font-size:13px;margin-top:4px">{c.p("doc")}</div></div>' for _ in range(4))
        grid = "".join(f'<div><div style="height:140px;border-radius:4px;overflow:hidden">{c.canvas("scene", r.choice(["landscape", "city", "interior", "food"]))}</div><div class="serif" style="font-weight:700;margin-top:8px">{c.p("headline")}</div><div class="mut" style="font-size:12px">{c.t("read_min", n=r.randint(2, 12))}</div></div>' for _ in range(8))
        main = (f'<div style="padding:16px 5%"><div class="row" style="gap:24px;align-items:flex-start"><div style="flex:2"><div style="height:340px;overflow:hidden">{c.canvas("scene", r.choice(["landscape", "city"]))}</div>'
                f'<div class="serif" style="font-size:30px;font-weight:700;margin-top:10px">{lead}</div><div style="margin-top:8px">{c.p("doc")} {c.p("doc")}</div></div><div style="flex:1"><b>{c.t("latest")}</b>{side}</div></div>'
                f'<div style="border-top:2px solid var(--fg);margin-top:20px;padding-top:10px"><b>{c.t("top_stories")}</b></div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:10px">{grid}</div></div>')
        act, det, hint = f"scrolling the front page of {c.app}", [f"lead story: {U(lead)}", "grid of more headlines", "latest news column"], f"lead: {U(lead)}"
        motion = {"kind": "scroll"}
    else:
        head = c.p("headline")
        paras = "".join(f'<p style="margin:14px 0">{" ".join(c.p("doc", 3))}</p>' for _ in range(5))
        author = E(r.choice(["Staff reporter", "Newsroom desk", "Science desk", "City desk"]))
        main = (f'<div style="max-width:760px;margin:0 auto;padding:20px 0" class="serif"><div style="color:hsl({c.hue},60%,40%);font-weight:700;font-family:sans-serif">{c.t(r.choice(["world", "business", "science", "tech"]))}</div>'
                f'<div style="font-size:38px;font-weight:700;line-height:1.2;margin:8px 0">{head}</div><div class="mut" style="font-family:sans-serif;font-size:13px">{author} &middot; {date_str(c)} &middot; {c.t("read_min", n=r.randint(3, 12))}</div>'
                f'<div style="height:360px;margin:16px 0;overflow:hidden">{c.canvas("scene", r.choice(["landscape", "city"]))}</div><div style="font-size:18px;line-height:1.65">{paras}</div>')
        if st == "composing":
            txt = c.p("comment")
            cut = r.randint(len(txt) // 3, len(txt))
            main += (f'<div style="font-family:sans-serif;border-top:1px solid var(--bd);padding-top:14px"><b>{c.t("comments_n", n=r.randint(3, 500))}</b><div class="inp" style="min-height:80px;margin-top:10px;color:var(--fg)">{txt[:cut]}<span class="caret"></span></div>'
                     f'<div style="text-align:right;margin-top:8px"><span class="btnp">{c.t("post")}</span></div></div>')
            act, det, hint = "writing a comment under a news article", [f"article: {U(head)}", "comment box being typed in", f"draft: {U(txt[:cut])[:60]}"], f"article '{U(head)}', comment draft"
        else:
            act, det, hint = f"reading a news article on {c.app}", [f"headline: {U(head)}", "long article text", "photo under the headline"], f"article '{U(head)}'"
        main += "</div>"
        if st == "composing":
            main = main.replace("padding:20px 0", f"padding:20px 0;margin-top:-{r.randint(700, 1100)}px", 1)
    body = f'<div class="app" style="background:{"#fbfaf7" if not c.dark else "#1c1c1c"}">{top}<div class="f1 scrolly" data-scroll data-r="2">{main}</div></div>'
    return out(body=body, css=BASE_CSS + FEED_CSS, frame="browser", title=c.app, url=f"{c.app.lower().replace(' ', '').replace('the', '', 1)}.news", activity=act, details=det,
               text_hint=hint, not_visible=r.sample(["the article's full text", "comments", "the user's subscription", "other tabs"], 3), motion=motion)


def tpl_feed_shop(c):
    r, st = c.rng, c.state
    ncart = r.randint(0, 5)
    hdr = (f'<div class="hdr" data-r="1"><span class="logo"><i></i>{E(c.app)}</span><div class="inp f1" style="max-width:640px;display:flex;justify-content:space-between"><span>{c.t("search")}</span>{ic("search")}</div>'
           f'<span class="f1"></span><span>{ic("person")}</span><span>{ic("cart")} {c.t("cart")} <span class="badge">{ncart}</span></span></div>')
    stars = lambda v: "&#9733;" * v + "&#9734;" * (5 - v)
    motion = None
    if st == "scrolling":
        cards = "".join(f'<div class="pcard"><div class="im">{c.canvas("scene", "product")}</div><div class="b"><span>{c.p("product")}</span><span class="stars">{stars(r.randint(3, 5))} <span class="mut">{c.num(5, 9000)}</span></span>'
                        f'<span class="pr2">{price(c)}</span><span class="mut" style="font-size:12px">{c.t("free_shipping")}</span></div></div>' for _ in range(16))
        filt = (f'<div style="width:220px;padding:16px;flex:none;font-size:13.5px" data-r="2"><b>{c.t("filters")}</b><div style="margin:12px 0 6px;font-weight:600">{c.t("price")}</div>'
                + "".join(f'<div>&#9744; {x}</div>' for x in ["< 20", "20 - 50", "50 - 100", "> 100"]) + f'<div style="margin:12px 0 6px;font-weight:600">{c.t("rating")}</div>'
                + "".join(f'<div class="stars">{stars(v)}</div>' for v in (4, 3, 2)) + "</div>")
        main = f'<div class="row f1" style="align-items:stretch;min-height:0">{filt}<div class="f1 scrolly" data-scroll data-r="3" style="padding:16px"><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:16px">{cards}</div></div></div>'
        act, det, hint = f"browsing products on {c.app}", ["grid of product cards with prices", "filters on the left", f"{ncart} items in cart"], "product grid"
        motion = {"kind": "scroll"}
    else:
        prod = c.p("product")
        pr = price(c)
        nrev = c.num(5, 9000)
        sv = r.randint(3, 5)
        thumbs = "".join(f'<div style="width:64px;height:64px;border:1px solid var(--bd);border-radius:6px;overflow:hidden">{c.canvas("scene", "product")}</div>' for _ in range(4))
        if st == "reading":
            rest = (f'<div style="margin-top:16px;font-size:14px;line-height:1.7"><ul style="margin-left:20px">' + "".join(f"<li>{x}</li>" for x in c.p("doc", 3)) + "</ul></div>"
                    f'<div style="margin-top:20px"><b>{c.t("reviews_n", n=nrev)}</b>' + "".join(f'<div style="margin:10px 0"><span class="stars">{stars(r.randint(2, 5))}</span> <b>{c.nick()}</b><div>{c.p("comment")}</div></div>' for _ in range(3)) + "</div>")
            act, det, hint = f"looking at a product page on {c.app}", [f"product: {U(prod)}", f"price {pr}", f"{sv} stars, {nrev} reviews"], f"{U(prod)}, {pr}"
        else:
            txt = c.p("comment")
            cut = r.randint(len(txt) // 3, len(txt))
            rest = (f'<div class="card" style="margin-top:20px;padding:16px"><b style="font-size:18px">{c.t("write_review_title")}</b><div class="stars" style="font-size:26px;margin:8px 0">{stars(r.randint(1, 5))}</div>'
                    f'<div class="inp" style="min-height:100px;color:var(--fg)">{txt[:cut]}<span class="caret"></span></div><div style="text-align:right;margin-top:10px"><span class="btnp">{c.t("submit")}</span></div></div>')
            act, det, hint = f"writing a product review on {c.app}", [f"product: {U(prod)}", "review form with star rating", f"draft: {U(txt[:cut])[:60]}"], f"review of {U(prod)}"
        main = (f'<div class="f1 scrolly" data-r="2" style="padding:24px 6%"><div class="row" style="gap:32px;align-items:flex-start"><div class="row" style="gap:12px;align-items:flex-start"><div class="col" style="gap:8px">{thumbs}</div>'
                f'<div style="width:420px;height:420px;border-radius:8px;overflow:hidden">{c.canvas("scene", "product")}</div></div><div class="f1"><div style="font-size:26px;font-weight:600">{prod}</div>'
                f'<div class="stars" style="margin:8px 0">{stars(sv)} <span class="blu">{c.t("reviews_n", n=nrev)}</span></div><div style="font-size:30px;font-weight:700">{pr}</div>'
                f'<div class="grn" style="margin:8px 0">{c.t("in_stock")} &middot; {c.t("free_shipping")}</div><div class="row" style="gap:10px;margin-top:14px"><span class="btnp" style="padding:12px 26px">{c.t("add_to_cart")}</span>'
                f'<span class="btno" style="padding:11px 26px">{c.t("buy_now")}</span></div>{rest}</div></div></div>')
    body = f'<div class="app">{hdr}{main}</div>'
    return out(body=body, css=BASE_CSS + FEED_CSS, frame="browser", title=f"{c.app}", url=f"{c.app.lower().replace(' ', '')}.shop/", activity=act, details=det, text_hint=hint,
               not_visible=r.sample(["payment details", "the order history", "the delivery address", "what is in the cart"], 3), motion=motion)
