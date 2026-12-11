"""App templates part 2: chat, work, other."""
import html
from screens_html import out, ic, E, I
from screens_text import weekday
from screens_apps import BASE_CSS, price, date_str

U = html.unescape

CHAT_CSS = """
.srv{width:72px;background:var(--s3);display:flex;flex-direction:column;align-items:center;gap:8px;padding-top:12px;flex:none}
.srv span{width:48px;height:48px;border-radius:16px;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700}
.chs{width:240px;background:var(--s2);display:flex;flex-direction:column;flex:none}
.chs .sv{height:48px;display:flex;align-items:center;padding:0 16px;font-weight:700;border-bottom:1px solid var(--bd)}
.chs .cat{font-size:11.5px;text-transform:uppercase;font-weight:700;color:var(--mut);padding:16px 8px 4px 16px}
.chs .ch{padding:6px 10px;margin:1px 8px;border-radius:4px;color:var(--mut);white-space:nowrap}
.chs .ch.on{background:var(--hov);color:var(--fg)}
.uarea{margin-top:auto;height:54px;background:var(--s3);display:flex;align-items:center;gap:8px;padding:0 8px;font-size:13px}
.msg{display:flex;gap:14px;padding:6px 16px}.msg .nm{font-weight:600}.msg .tm{font-size:11px;color:var(--mut);margin-left:6px}
.mem{width:240px;background:var(--s2);padding:16px 8px;flex:none;overflow:hidden}
.mem div{display:flex;align-items:center;gap:10px;padding:5px 8px;font-size:14px}
.bub{max-width:62%;padding:8px 12px;border-radius:14px;margin:4px 0;line-height:1.4}
.bub.me{align-self:flex-end;background:var(--acc);color:#fff;border-bottom-right-radius:4px}
.bub.them{align-self:flex-start;background:var(--s2);border-bottom-left-radius:4px}
.bub .tm{font-size:10.5px;opacity:.7;margin-left:8px}
.clist div.c{display:flex;gap:10px;padding:10px 12px;align-items:center;border-radius:8px}
.clist div.c.on{background:var(--hov)}
.vt{background:#2b2d31;border-radius:10px;display:flex;align-items:center;justify-content:center;position:relative}
.vt.spk .av{box-shadow:0 0 0 4px #23a55a}
.vt .nm{position:absolute;left:10px;bottom:10px;color:#fff;background:rgba(0,0,0,.5);padding:2px 8px;border-radius:4px;font-size:13px}
.comm{border-radius:10px;overflow:hidden;background:var(--s1);border:1px solid var(--bd)}
"""

COMMUNITIES = ["Weekend Gardeners", "Pixel Art Corner", "Night Owl Gamers", "Study Hall", "Retro Synth Club", "Board Game Night", "Trail Runners", "Indie Devs Lounge",
               "Sourdough Society", "Lo-fi Listening Room", "Speedrun Practice", "Language Exchange"]


def _chat_vars(c):
    if c.dark:
        return "--s2:#2b2d31;--s3:#1e1f22;--bg:#313338"
    return "--s2:#f2f3f5;--s3:#e3e5e8;--bg:#ffffff"


def _servers(c):
    r = c.rng
    s = "".join(f'<span style="background:hsl({r.randint(0, 360)},45%,45%)">{E(x[:2])}</span>' for x in r.sample(COMMUNITIES, r.randint(4, 8)))
    return f'<div class="srv" data-r="1" data-noocr><span style="background:var(--acc)">{ic("msg")}</span>{s}</div>'


def _channels(c, server, active, voice_members=None):
    r = c.rng
    tch = ["general", "announcements", "screenshots", "help", "off-topic", "music", "memes", "clips"]
    vch = ["Lounge", "Gaming", "Study room", "AFK"]
    t = "".join(f'<div class="ch {"on" if x == active else ""}"># {x}</div>' for x in tch[:r.randint(4, 8)])
    v = ""
    for x in vch[:3]:
        v += f'<div class="ch {"on" if x == active else ""}">{ic("vol")} {x}</div>'
        if voice_members and x == active:
            v += "".join(f'<div class="ch" style="padding-left:34px;display:flex;gap:6px;align-items:center">{c.avatar(m, 20)} {m}</div>' for m in voice_members)
    me = c.nick()
    vc = f'<div style="padding:8px 12px;border-top:1px solid var(--bd);font-size:12.5px"><div style="color:#23a55a;font-weight:700">{c.t("voice_connected")}</div><div class="mut">{active} / {server}</div></div>' if voice_members else ""
    return (f'<div class="chs" data-r="2"><div class="sv">{server}</div><div class="cat">{c.t("text_channels")}</div>{t}<div class="cat">{c.t("voice_channels")}</div>{v}'
            f'{vc}<div class="uarea">{c.avatar(me, 32)}<div class="col f1"><b>{me}</b><span class="mut" style="font-size:11px">{c.t("online")}</span></div>{ic("mic")}{ic("headset")}{ic("gear")}</div></div>'), me


def tpl_chat_text(c):
    r, st = c.rng, c.state
    server = E(r.choice(COMMUNITIES))
    chan = r.choice(["general", "off-topic", "help", "screenshots"])
    chs, me = _channels(c, server, chan)
    msgs = ""
    people = [c.nick() for _ in range(5)]
    for _ in range(r.randint(7, 11)):
        p = r.choice(people)
        img = f'<div style="width:320px;height:180px;border-radius:8px;overflow:hidden;margin-top:6px">{c.canvas("scene", r.choice(["landscape", "food", "abstract"]))}</div>' if r.random() < 0.12 else ""
        msgs += f'<div class="msg">{c.avatar(p, 40)}<div><span class="nm" style="color:hsl({(sum(map(ord, p)) * 53) % 360},55%,{55 if c.dark else 40}%)">{p}</span><span class="tm">{c.t("today")} {c.clock()}</span><div>{c.p("chat")}</div>{img}</div></div>'
    inp = c.t("message_to", name=f"#{chan}")
    typing = ""
    if st == "typing":
        txt = c.p("chat")
        inp = f'<span style="color:var(--fg)">{txt}</span><span class="caret"></span>'
        other = r.choice(people)
        typing = f'<div style="font-size:12px;padding:2px 16px;height:18px"><b>{other}</b> {c.t("typing", name="").strip()}</div>' if r.random() < 0.5 else '<div style="height:18px"></div>'
    on = r.randint(3, 60)
    mem = f'<div class="mem" data-r="4"><div class="mut" style="font-size:11.5px;font-weight:700">{c.t("online").upper()} — {on}</div>' + "".join(f'<div>{c.avatar(p, 32)}{p}</div>' for p in people + [c.nick() for _ in range(6)]) + "</div>"
    main = (f'<div class="col f1" style="min-width:0;background:var(--bg)" data-r="3"><div class="row" style="height:48px;padding:0 16px;gap:8px;border-bottom:1px solid var(--bd);flex:none"><b># {chan}</b><span class="mut" style="font-size:13px">| {c.p("doc")}</span></div>'
            f'<div class="f1" style="overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;padding-bottom:8px">{msgs}</div>'
            f'<div style="padding:0 16px"><div class="inp" style="background:var(--s2);border:0;padding:11px 14px;display:flex;gap:12px">{ic("add")}<span class="f1">{inp}</span>{ic("photo")}</div></div>{typing}</div>')
    body = f'<div class="app" style="{_chat_vars(c)}"><div class="row f1" style="align-items:stretch;min-height:0">{_servers(c)}{chs}{main}{mem}</div></div>'
    if st == "typing":
        act, det, hint = f"typing a message in #{chan} on {c.app}", [f"channel #{chan} in {U(server)}", f"draft: {U(txt)}", "recent messages above"], f"#{chan}, draft '{U(txt)}'"
    else:
        act, det, hint = f"reading #{chan} in the {U(server)} community on {c.app}", [f"channel #{chan}", f"{on} members online", "messages from several people"], f"#{chan} in {U(server)}"
    return out(body=body, css=BASE_CSS + CHAT_CSS, frame=r.choice(["app", "app", "browser"]), title=f"#{chan} | {U(server)} - {c.app}", url=f"{c.app.lower()}.chat/channels/{c.seed2()}",
               activity=act, details=det, text_hint=hint, not_visible=r.sample(["direct messages", "older messages", "voice channel audio", "other servers' channels"], 3))


def tpl_chat_call(c):
    r = c.rng
    server = E(r.choice(COMMUNITIES))
    room = r.choice(["Lounge", "Gaming", "Study room"])
    members = [c.nick() for _ in range(r.randint(2, 6))]
    chs, me = _channels(c, server, room, voice_members=members)
    spk = r.randrange(len(members))
    n = len(members)
    cols = 2 if n <= 4 else 3
    tiles = "".join(f'<div class="vt {"spk" if i == spk else ""}">{c.avatar(m, 84)}<span class="nm">{m}{" " + ic("micoff") if r.random() < 0.3 else ""}</span></div>' for i, m in enumerate(members))
    ctl = f'<div class="cbar" style="display:flex;justify-content:center;gap:12px;padding:14px"><span class="btno pill">{ic("video")}</span><span class="btno pill">{ic("upload")}</span><span class="btno pill">{ic("mic")}</span><span class="btno pill" style="background:#da373c;color:#fff;border:0">{ic("phone")}</span></div>'
    main = (f'<div class="col f1" style="background:#000;min-width:0" data-r="3"><div class="row" style="height:48px;padding:0 16px;gap:8px;color:#fff;flex:none">{ic("vol")} <b>{room}</b></div>'
            f'<div class="f1" style="display:grid;grid-template-columns:repeat({cols},1fr);gap:8px;padding:8px 16px;min-height:0">{tiles}</div>{ctl}</div>')
    body = f'<div class="app" style="{_chat_vars(c)}"><div class="row f1" style="align-items:stretch;min-height:0">{_servers(c)}{chs}{main}</div></div>'
    return out(body=body, css=BASE_CSS + CHAT_CSS, frame="app", title=f"{room} | {U(server)} - {c.app}", activity=f"in a voice call in {room} on {c.app} with {n - 1} others",
               details=[f"{n} people in voice channel {room}", f"{U(members[spk])} speaking (green ring)", "'Voice Connected' shown in the sidebar"], text_hint=f"Voice Connected, {room} / {U(server)}",
               not_visible=r.sample(["what is being said", "people's faces", "the text chat", "how long the call has lasted"], 3))


def tpl_chat_dms(c):
    r, st = c.rng, c.state
    contacts = [c.nick() for _ in range(9)]
    who = contacts[0]
    cl = "".join(f'<div class="c {"on" if i == 0 else ""}">{c.avatar(p, 44)}<div class="col f1" style="min-width:0"><div class="row"><b class="f1 ell">{p}</b><span class="mut" style="font-size:11px">{c.clock()}</span></div>'
                 f'<span class="mut ell" style="font-size:13px">{c.p("chat")}</span></div>{"<span class=badge>%d</span>" % r.randint(1, 9) if r.random() < 0.25 and i else ""}</div>' for i, p in enumerate(contacts))
    bubbles = "".join(f'<div class="bub {s}">{c.p("chat")}<span class="tm">{c.clock()}</span></div>' for s in (r.choice(["me", "them"]) for _ in range(r.randint(6, 10))))
    status = c.t("online")
    inp = c.t("type_message")
    if st == "typing":
        txt = c.p("chat")
        cut = r.randint(max(1, len(txt) // 2), len(txt))
        inp = f'<span style="color:var(--fg)">{txt[:cut]}</span><span class="caret"></span>'
        if r.random() < 0.5:
            status = c.t("typing", name="").strip()
    body = (f'<div class="app" style="{_chat_vars(c)}"><div class="row f1" style="align-items:stretch;min-height:0"><div style="width:340px;border-right:1px solid var(--bd);display:flex;flex-direction:column;flex:none" data-r="1">'
            f'<div class="row" style="padding:14px;gap:10px"><b style="font-size:20px" class="f1">{E(c.app)}</b>{ic("edit")}{ic("more")}</div><div style="padding:0 12px 8px"><div class="inp pill">{ic("search")} {c.t("search_chats")}</div></div>'
            f'<div class="clist f1" style="overflow:hidden;padding:0 6px">{cl}</div></div><div class="col f1" style="min-width:0" data-r="2"><div class="row" style="height:60px;padding:0 16px;gap:12px;border-bottom:1px solid var(--bd);flex:none">{c.avatar(who, 40)}'
            f'<div class="col f1"><b>{who}</b><span class="mut" style="font-size:12px">{status}</span></div>{ic("phone")}{ic("video")}{ic("more")}</div><div class="f1" style="display:flex;flex-direction:column;justify-content:flex-end;padding:12px 20px;overflow:hidden;background:var(--bg)">{bubbles}</div>'
            f'<div class="row" style="padding:10px 16px;gap:12px;flex:none">{ic("add")}<div class="inp pill f1" style="background:var(--s2);border:0">{inp}</div>{ic("mic")}</div></div></div></div>')
    if st == "typing":
        act, det, hint = f"typing a direct message to {U(who)} on {c.app}", [f"chat with {U(who)} open", f"draft: {U(txt[:cut])}", "message bubbles above"], f"DM with {U(who)}, draft '{U(txt[:cut])}'"
    else:
        act, det, hint = f"reading a direct message chat with {U(who)} on {c.app}", [f"chat with {U(who)}", "list of conversations on the left", "message bubbles, own messages on the right"], f"DM with {U(who)}"
    return out(body=body, css=BASE_CSS + CHAT_CSS, frame="app", title=c.app, activity=act, details=det, text_hint=hint,
               not_visible=r.sample(["older messages", "other chats' contents", "the contact's phone number", "shared media"], 3))


def tpl_chat_servers(c):
    r = c.rng
    cards = "".join(f'<div class="comm"><div style="height:110px">{c.canvas("scene", r.choice(["landscape", "abstract", "city"]))}</div><div style="padding:12px"><b>{E(n)}</b>'
                    f'<div class="mut" style="font-size:12.5px;margin:6px 0">&#9679; {c.num(20, 9000)} {c.t("online")} &nbsp; {c.t("members_n", n=c.num(200, 300000))}</div><span class="btnp" style="display:inline-block;padding:4px 12px">{c.t("join")}</span></div></div>'
                    for n in r.sample(COMMUNITIES, 9))
    body = (f'<div class="app" style="{_chat_vars(c)}"><div class="row f1" style="align-items:stretch;min-height:0">{_servers(c)}<div class="f1" style="padding:24px 32px;overflow:hidden;background:var(--bg)" data-r="2">'
            f'<div style="height:170px;border-radius:12px;overflow:hidden;position:relative">{c.canvas("scene", "abstract")}<div style="position:absolute;left:0;right:0;top:40px;text-align:center;color:#fff">'
            f'<div style="font-size:28px;font-weight:800">{c.t("discover")}</div><div class="inp" style="width:50%;margin:14px auto 0;background:#fff;color:#555">{ic("search")} {c.t("search")}</div></div></div>'
            f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:20px">{cards}</div></div></div></div>')
    return out(body=body, css=BASE_CSS + CHAT_CSS, frame="app", title=f"{U(c.t('discover'))} - {c.app}", activity=f"browsing the community list on {c.app}",
               details=["grid of community cards", "member counts and join buttons", "search box at top"], text_hint=U(c.t("discover")),
               not_visible=["messages in any channel", "the user's own servers' content", "voice chat"])


# ---------------------------------------------------------------- work

WORK_CSS = """
.ribbon{background:var(--s1);border-bottom:1px solid var(--bd);flex:none}
.ribbon .rt{display:flex;gap:18px;padding:6px 14px 0;font-size:13px}.ribbon .rt span{padding-bottom:6px}.ribbon .rt .on{border-bottom:2px solid var(--acc);font-weight:600;color:var(--acc)}
.ribbon .rb{display:flex;gap:6px;align-items:center;padding:8px 14px;font-size:13px}
.ribbon .grp{display:flex;gap:10px;align-items:center;padding:0 12px;border-right:1px solid var(--bd);font-size:15px}
.fbox{border:1px solid var(--bd);background:var(--bg);padding:2px 8px;font-size:12.5px;border-radius:3px}
.page{background:#fff;color:#1f1f1f;box-shadow:0 1px 4px rgba(0,0,0,.25)}
.stbar{height:26px;display:flex;align-items:center;gap:18px;padding:0 14px;font-size:12px;background:var(--s1);border-top:1px solid var(--bd);flex:none;white-space:nowrap}
.sheet{border-collapse:collapse;font-size:13px;background:var(--bg)}
.sheet td,.sheet th{border:1px solid var(--bd);padding:3px 8px;height:24px;white-space:nowrap;text-align:right;min-width:90px}
.sheet th{background:var(--s2);font-weight:400;color:var(--mut);text-align:center;min-width:0}
.sheet td.t{text-align:left}.sheet td.sel{outline:2px solid #1a7f37;outline-offset:-2px}
.sheet tr.h td{font-weight:700}
.mlist div.m{padding:10px 14px;border-bottom:1px solid var(--bd);display:flex;flex-direction:column;gap:2px}
.mlist div.m.on{background:var(--hov);border-left:3px solid var(--acc)}
.mlist div.m.unread .s{font-weight:700}
.files td{padding:5px 12px;white-space:nowrap;font-size:13px}.files th{padding:6px 12px;text-align:left;font-weight:400;font-size:12.5px;color:var(--mut);border-bottom:1px solid var(--bd);white-space:nowrap}
.files tr.on td{background:var(--hov)}
.tgl{width:40px;height:20px;border-radius:10px;background:var(--acc);position:relative;flex:none}.tgl::after{content:'';position:absolute;right:3px;top:3px;width:14px;height:14px;border-radius:50%;background:#fff}
.tgl.off{background:transparent;border:1px solid var(--mut)}.tgl.off::after{left:3px;right:auto;background:var(--mut);top:2px}
.srow{display:flex;align-items:center;gap:14px;background:var(--s1);border:1px solid var(--bd);border-radius:6px;padding:14px 18px;margin-bottom:4px}
.slider{width:200px;height:4px;background:var(--bd);border-radius:2px;position:relative}.slider i{position:absolute;left:0;top:0;bottom:0;background:var(--acc);border-radius:2px}
"""


def _ribbon(c, tabs, on=1, tools=True):
    t = "".join(f'<span class="{"on" if i == on else ""}">{c.t(k)}</span>' for i, k in enumerate(tabs))
    font = E(c.rng.choice(["Noto Sans", "Source Serif", "Inter", "Lato", "Merriweather"]))
    tl = (f'<div class="rb"><div class="grp">{ic("paste")}{ic("cut")}{ic("copy")}</div><div class="grp"><span class="fbox">{font}</span><span class="fbox">{c.rng.choice([10, 11, 12, 14])}</span>'
          f'{ic("bold")}{ic("italic")}{ic("underline")}</div><div class="grp">{ic("menu")}{ic("sort")}</div><div class="grp">{ic("search")}{ic("edit")}</div></div>') if tools else ""
    return f'<div class="ribbon" data-r="1"><div class="rt">{t}</div>{tl}</div>'


def tpl_work_doc(c):
    r, st = c.rng, c.state
    title = c.p("doc_title")
    paras = []
    for _ in range(r.randint(4, 7)):
        paras.append(" ".join(c.p("doc", r.randint(2, 4))))
    caret_at = r.randrange(len(paras)) if st == "editing" else -1
    ph = ""
    for i, p in enumerate(paras):
        if i == 2 and r.random() < 0.5:
            ph += f'<h2 style="font-size:17px;margin:18px 0 6px;color:hsl({c.hue},50%,35%)">{c.p("slide_title")}</h2>'
        ph += f'<p style="margin:0 0 12px">{p}{"<span class=caret style=background:#111></span>" if i == caret_at else ""}</p>'
    words = r.randint(300, 4000)
    pg, pages = r.randint(1, 3), r.randint(3, 12)
    page = (f'<div class="page" style="width:760px;margin:24px auto;padding:72px 84px;min-height:1000px;font-size:15px;line-height:1.6"><div style="font-size:28px;font-weight:600;margin-bottom:16px">{title}</div>'
            f'<div style="color:#666;font-size:13px;margin-bottom:16px">{date_str(c)}</div>{ph}</div>')
    body = (f'<div class="app">{_ribbon(c, ["file", "home", "insert", "layout", "review", "view"], tools=st == "editing")}<div class="f1" style="background:var(--s3);overflow:hidden" data-scroll data-r="2">{page}</div>'
            f'<div class="stbar" data-r="9"><span>{c.t("page_of", n=f"{pg} / {pages}")}</span><span>{c.t("words_n", n=words)}</span><span class="f1"></span><span>100%</span></div></div>')
    act = f"writing a document: {U(title)}" if st == "editing" else f"reading a document: {U(title)}"
    return out(body=body, css=BASE_CSS + WORK_CSS, title=f"{U(title)} - {c.app}", activity=act,
               details=[f"title: {U(title)}", f"page {pg} of {pages}, {words} words", "cursor in the text" if st == "editing" else "no editing tools open"],
               text_hint=f"{U(title)}: {U(paras[0])[:80]}", not_visible=r.sample(["the rest of the document", "who else is editing", "track changes", "the file location"], 3),
               motion={"kind": "scroll"} if st == "reading" else None)


def tpl_work_sheet(c):
    r = c.rng
    cols = "ABCDEFGHIJKL"
    prods = c.p("product", 6)
    hdr = [c.t("name"), "Q1", "Q2", "Q3", "Q4", c.t("total")]
    rows = [f'<tr class="h"><th>1</th>' + "".join(f'<td class="{"t" if i == 0 else ""}">{h}</td>' for i, h in enumerate(hdr)) + "<td></td>" * 6 + "</tr>"]
    nrow = r.randint(8, 14)
    sel = (r.randint(2, nrow), r.randint(1, 5))
    for i in range(2, nrow + 2):
        vals = [r.randint(100, 9999) for _ in range(4)]
        name = prods[(i - 2) % len(prods)]
        cells = [name] + [f"{v:,}" for v in vals] + [f"{sum(vals):,}"]
        rows.append(f"<tr><th>{i}</th>" + "".join(f'<td class="{"t" if j == 0 else ""} {"sel" if (i, j) == sel else ""}">{v}</td>' for j, v in enumerate(cells)) + "<td></td>" * 6 + "</tr>")
    for i in range(nrow + 2, 40):
        rows.append(f"<tr><th>{i}</th>" + "<td></td>" * 12 + "</tr>")
    ref = f"{cols[sel[1]]}{sel[0]}"
    formula = f"=SUM(B{sel[0]}:E{sel[0]})" if sel[1] == 5 else str(r.randint(100, 9999))
    chart = f'<div style="position:absolute;left:58%;top:60px;width:36%;height:280px;border:1px solid var(--bd);background:#fff">{c.canvas("chart", r.choice(["bar", "line"]))}</div>' if r.random() < 0.5 else ""
    tabs = "".join(f'<span style="padding:4px 14px;{"border-bottom:2px solid #1a7f37;font-weight:600" if i == 0 else ""}">{c.t("sheet")}{i + 1}</span>' for i in range(r.randint(1, 4)))
    body = (f'<div class="app">{_ribbon(c, ["file", "home", "insert", "layout", "view"])}<div class="row" style="gap:10px;padding:4px 10px;border-bottom:1px solid var(--bd);font-size:13px;flex:none" data-r="2">'
            f'<span class="fbox" style="width:70px">{ref}</span><i style="font-style:italic;color:var(--mut)">fx</i><span class="f1 fbox">{formula}</span></div>'
            f'<div class="f1" style="overflow:hidden;position:relative" data-r="3"><table class="sheet"><tr><th></th>' + "".join(f"<th>{x}</th>" for x in cols) + "</tr>" + "".join(rows) + f"</table>{chart}</div>"
            f'<div class="stbar" data-r="9">{tabs}<span>{ic("add")}</span><span class="f1"></span><span>100%</span></div></div>')
    title = c.p("doc_title")
    return out(body=body, css=BASE_CSS + WORK_CSS, title=f"{U(title)}.xlsx - {c.app}", activity=f"working in a spreadsheet: {U(title)}",
               details=[f"cell {ref} selected", f"formula bar: {formula}", "quarterly figures per product" + (" with a chart" if chart else "")],
               text_hint=f"{U(title)}, {ref} = {formula}", not_visible=r.sample(["other sheets' data", "who shared the file", "the file's edit history", "macros"], 3))


def _slide(c, big=False, vh=False):
    r = c.rng
    fs = 1.0 if big else 0.42
    if vh:  # fullscreen presenting: scale with the screen height
        fs = 1 / 7
    title = c.p("slide_title")
    kind = r.random()
    if kind < 0.5:
        content = f'<ul style="margin:{24 * fs}px 0 0 {30 * fs}px;font-size:{26 * fs}px;line-height:1.7">' + "".join(f"<li>{b}</li>" for b in c.p("bullet", 3)) + "</ul>"
    else:
        content = f'<div class="row" style="gap:{24 * fs}px;margin-top:{20 * fs}px;align-items:flex-start"><ul style="flex:1;margin-left:{26 * fs}px;font-size:{22 * fs}px;line-height:1.7">' + "".join(f"<li>{b}</li>" for b in c.p("bullet", 2)) + f'</ul><div style="flex:1.2;aspect-ratio:16/10">{c.canvas("chart", r.choice(["bar", "line"]))}</div></div>'
    return (f'<div style="position:absolute;inset:0;background:#fff;color:#222;padding:{50 * fs}px {60 * fs}px"><div style="position:absolute;left:0;top:0;bottom:0;width:{14 * fs}px;background:hsl({c.hue},55%,45%)"></div>'
            f'<div style="font-size:{44 * fs}px;font-weight:700;color:hsl({c.hue},50%,30%)">{title}</div>{content}</div>'), title


def tpl_work_slides(c):
    r, st = c.rng, c.state
    n = r.randint(4, 14)
    cur = r.randint(1, min(n, 5))
    if st == "presenting":
        sl, title = _slide(c, vh=True)
        sl = sl.replace("px", "vh")
        body = f'<div class="app" style="background:#000;align-items:center;justify-content:center"><div style="position:relative;height:100%;aspect-ratio:16/9;max-width:100%" data-r="1">{sl}</div></div>'
        return out(body=body, css=BASE_CSS + WORK_CSS, frame="full", title="", activity=f"presenting slides fullscreen: {U(title)}",
                   details=[f"slide title: {U(title)}", "slide fills the screen", "no editing tools visible"], text_hint=U(title),
                   not_visible=["speaker notes", "the slide number", "the audience"])
    thumbs = ""
    for i in range(1, min(n, 6) + 1):
        s, _ = _slide(c)
        thumbs += f'<div class="row" style="gap:6px;align-items:flex-start;margin-bottom:10px"><span style="font-size:12px;width:14px">{i}</span><div style="position:relative;width:180px;aspect-ratio:16/9;border:2px solid {"var(--acc)" if i == cur else "var(--bd)"};overflow:hidden;font-size:0">' \
                  f'<div style="position:absolute;inset:0;transform:scale(.4);transform-origin:0 0;width:250%;height:250%">{s}</div></div></div>'
    main, title = _slide(c, big=True)
    body = (f'<div class="app">{_ribbon(c, ["file", "home", "insert", "layout", "view"])}<div class="row f1" style="align-items:stretch;min-height:0"><div style="width:220px;padding:12px;overflow:hidden;border-right:1px solid var(--bd);flex:none" data-noocr>{thumbs}</div>'
            f'<div class="col f1" style="background:var(--s3);padding:28px;min-width:0;gap:12px"><div style="position:relative;width:100%;max-height:78%;aspect-ratio:16/9;box-shadow:0 1px 6px rgba(0,0,0,.3);overflow:hidden;align-self:center" data-r="2">{main}</div>'
            f'<div class="inp" style="flex:none">{c.t("notes_click")}</div></div></div><div class="stbar" data-r="9"><span>{c.t("slide_n", n=f"{cur} / {n}")}</span><span class="f1"></span><span>{c.t("present")}</span><span>80%</span></div></div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, title=f"{c.p('doc_title')} - {c.app}", activity=f"editing a slide deck, slide {cur}: {U(title)}",
               details=[f"slide {cur} of {n}", f"slide title: {U(title)}", "slide thumbnails on the left"], text_hint=f"slide '{U(title)}'",
               not_visible=r.sample(["the other slides' text", "speaker notes", "who the deck is for", "comments"], 3))


def _addr(c):
    return f"{c.nick().lower() if c.nick().isascii() else 'user' + str(c.rng.randint(10, 99))}@{c.rng.choice(['mail.example', 'post.example', 'inbox.example'])}"


def tpl_work_email(c):
    r, st = c.rng, c.state
    nin = r.randint(0, 120)
    folders = "".join(f'<div class="it {"on" if i == 0 else ""}">{ic(n)} <span class="f1">{c.t(k)}</span>{f"<b>{nin}</b>" if i == 0 and nin else ""}</div>' for i, (n, k) in enumerate([("mail", "inbox"), ("upload", "sent"), ("edit", "drafts"), ("folder", "archive"), ("trash", "recycle_bin")]))
    mails = []
    for i in range(14):
        frm = E(r.choice([c.nick(), "Northwind Team", "Billing", "Project Bot", "Library Desk", "Hiking Club", "Calendar"]))
        mails.append((frm, c.p("email_subject"), c.p("doc"), c.clock() if i < 4 else date_str(c), r.random() < 0.3))
    sel = 0 if st != "inbox" else -1
    ml = "".join(f'<div class="m {"on" if i == sel else ""} {"unread" if u else ""}"><div class="row"><span class="s f1 ell">{f}</span><span class="mut" style="font-size:12px">{t}</span></div>'
                 f'<span class="s ell" style="font-size:13.5px">{s}</span><span class="mut ell" style="font-size:12.5px">{p}</span></div>' for i, (f, s, p, t, u) in enumerate(mails))
    if st == "composing":
        to = _addr(c)
        subj = c.p("email_subject")
        txt = " ".join(c.p("doc", 2))
        cut = r.randint(len(txt) // 3, len(txt))
        pane = (f'<div class="f1 col" style="padding:16px 22px;gap:10px;min-width:0" data-r="3"><div class="row" style="gap:10px"><span class="btnp">{ic("upload")} {c.t("send")}</span><span class="mut">{ic("photo")} {ic("pin")}</span></div>'
                f'<div style="border-bottom:1px solid var(--bd);padding:6px 0">{c.t("to")}: <span class="pill" style="background:var(--hov);padding:2px 10px">{E(to)}</span></div>'
                f'<div style="border-bottom:1px solid var(--bd);padding:6px 0">{c.t("subject")}: {subj}</div><div style="line-height:1.6">{txt[:cut]}<span class="caret"></span></div></div>')
        act, det, hint = f"writing an email in {c.app}", [f"to {to}", f"subject: {U(subj)}", "send button ready"], f"new mail: {U(subj)}"
    elif st == "reading":
        f, s, p, t, u = mails[0]
        paras = "".join(f'<p style="margin-bottom:12px">{" ".join(c.p("doc", 2))}</p>' for _ in range(3))
        pane = (f'<div class="f1" style="padding:18px 24px;overflow:hidden;min-width:0" data-r="3"><div style="font-size:20px;font-weight:600">{s}</div><div class="row" style="gap:10px;margin:14px 0">{c.avatar(f, 40)}'
                f'<div class="col"><b>{f}</b><span class="mut" style="font-size:12px">{c.t("to")}: {E(_addr(c))}</span></div><span class="f1"></span><span class="mut" style="font-size:12px">{t}</span></div>'
                f'<div style="line-height:1.6">{paras}</div><div class="row" style="gap:8px"><span class="btno">{c.t("reply")}</span><span class="btno">{c.t("share")}</span></div></div>')
        act, det, hint = f"reading an email from {U(f)}", [f"subject: {U(s)}", f"from {U(f)}", f"{nin} unread in inbox"], f"email '{U(s)}' from {U(f)}"
    else:
        pane = f'<div class="f1" style="display:flex;align-items:center;justify-content:center;color:var(--mut)" data-r="3">{ic("mail", "big")}</div>'
        act, det, hint = f"looking through the inbox in {c.app}", [f"{nin} unread", f"newest: {U(mails[0][1])}", "no message open"], f"inbox, newest '{U(mails[0][1])}'"
    body = (f'<div class="app"><div class="row f1" style="align-items:stretch;min-height:0"><div class="sb" style="width:210px;background:var(--s1)" data-r="1"><div class="btnp" style="margin:4px 4px 12px;text-align:center;padding:10px">{ic("edit")} {c.t("compose")}</div>{folders}</div>'
            f'<div class="mlist" style="width:380px;border-right:1px solid var(--bd);overflow:hidden;flex:none" data-r="2"><div class="row" style="padding:10px 14px;gap:10px"><b class="f1" style="font-size:18px">{c.t("inbox")}</b>{ic("filter")}</div>{ml}</div>{pane}</div></div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, frame=r.choice(["app", "browser"]), title=f"{U(c.t('inbox'))} - {c.app}", url=f"{c.app.lower()}.mail/inbox",
               activity=act, details=det, text_hint=hint, not_visible=r.sample(["attachments", "the full address book", "spam folder", "older emails"], 3))


def tpl_work_pdf(c):
    r = c.rng
    title = c.p("doc_title")
    pages, pg = r.randint(3, 60), 0
    pg = r.randint(1, pages)
    cols = r.random() < 0.4
    paras = "".join(f'<p style="margin-bottom:10px;text-align:justify">{" ".join(c.p("doc", 3))}</p>' for _ in range(6))
    fig = f'<div style="height:200px;margin:12px 0">{c.canvas("chart", r.choice(["bar", "line"]))}</div>' if r.random() < 0.5 else ""
    page = (f'<div class="page" style="width:720px;margin:20px auto;padding:60px 70px;min-height:980px;font-size:13.5px;line-height:1.55;font-family:var(--serif)">'
            f'<div style="font-size:24px;font-weight:700;margin-bottom:6px">{pg}. {title}</div><div style="{"column-count:2;column-gap:28px" if cols else ""}">{paras}{fig}</div></div>')
    thumbs = "".join(f'<div style="width:110px;height:150px;background:#fff;margin:10px auto;border:{"2px solid var(--acc)" if i == 1 else "1px solid var(--bd)"}"></div><div style="text-align:center;font-size:11px">{pg - 1 + i}</div>' for i in range(4))
    body = (f'<div class="app"><div class="row" style="height:44px;gap:16px;padding:0 14px;border-bottom:1px solid var(--bd);background:var(--s1);flex:none;font-size:13px" data-r="1">{ic("menu")}<b>{title}.pdf</b><span class="f1"></span>'
            f'<span class="fbox">{pg}</span><span>/ {pages}</span><span>{ic("search")}</span><span>- 125% +</span><span>{ic("edit")}</span><span>{ic("download")}</span></div>'
            f'<div class="row f1" style="align-items:stretch;min-height:0"><div style="width:150px;background:var(--s2);overflow:hidden;flex:none" data-noocr>{thumbs}</div><div class="f1" style="background:var(--s3);overflow:hidden" data-scroll data-r="2">{page}</div></div></div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, frame=r.choice(["app", "browser"]), title=f"{U(title)}.pdf - {c.app}", url=f"file:///C:/Users/user/Documents/{U(title).replace(' ', '_')}.pdf",
               activity=f"reading a PDF: {U(title)}", details=[f"page {pg} of {pages}", "zoom 125%", "two-column text" if cols else "single column text"],
               text_hint=f"{U(title)}.pdf, page {pg}/{pages}", not_visible=r.sample(["other pages", "the author", "annotations", "the table of contents"], 3), motion={"kind": "scroll"})


def tpl_work_design(c):
    r = c.rng
    layers = ["Frame 1", "Header", "Title", "Button", "Image", "Card", "Icon", "Background"]
    sel = r.randrange(1, len(layers))
    lh = "".join(f'<div style="padding:4px {12 + (0 if i == 0 else 14)}px;{"background:var(--acc);color:#fff" if i == sel else ""}">{ic("grid" if i == 0 else "edit")} {x}</div>' for i, x in enumerate(layers))
    x, y, w, h = r.randint(0, 300), r.randint(0, 600), r.randint(80, 360), r.randint(40, 300)
    hexc = f"#{r.randint(0, 0xFFFFFF):06X}"
    props = (f'<div style="width:250px;border-left:1px solid var(--bd);background:var(--s1);padding:12px;font-size:12.5px;flex:none" data-r="3"><b>{E(layers[sel])}</b>'
             f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0"><span class="fbox">X {x}</span><span class="fbox">Y {y}</span><span class="fbox">W {w}</span><span class="fbox">H {h}</span></div>'
             f'<b>{c.t("fill")}</b><div class="row" style="gap:8px;margin:8px 0 14px"><span style="width:18px;height:18px;background:{hexc};border:1px solid var(--bd)"></span>{hexc} 100%</div><b>{c.t("stroke")}</b><div class="mut" style="margin:8px 0">-</div>'
             f'<b>{c.t("export")}</b><div class="mut" style="margin-top:8px">1x PNG</div></div>')
    title = c.p("slide_title")
    art = (f'<div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:360px;height:720px;background:#fff;color:#222;box-shadow:0 2px 10px rgba(0,0,0,.3)">'
           f'<div style="height:200px">{c.canvas("scene", r.choice(["landscape", "abstract", "product"]))}</div><div style="padding:20px"><div style="font-size:24px;font-weight:700">{title}</div>'
           f'<div style="margin:10px 0;color:#666;font-size:14px">{c.p("doc")}</div><div style="background:{hexc};color:#fff;text-align:center;padding:12px;border-radius:8px;outline:2px solid #0d99ff;outline-offset:3px">{c.t("buy_now")}</div></div></div>'
           f'<div style="position:absolute;left:calc(50% - 180px);top:calc(50% - 382px);font-size:12px;color:var(--mut)">{c.t("frame")} 1 / Phone</div>')
    tools = "".join(ic(n) for n in ["up", "grid", "edit", "pen", "bold", "hand", "comment"])
    body = (f'<div class="app"><div class="row" style="height:44px;gap:20px;padding:0 14px;background:#2c2c2c;color:#fff;font-size:16px;flex:none" data-r="1">{tools}<span class="f1"></span>'
            f'<span style="font-size:13px">{E(c.app)}</span><span class="f1"></span><span class="btnp" style="font-size:13px">{c.t("share")}</span></div><div class="row f1" style="align-items:stretch;min-height:0">'
            f'<div style="width:230px;border-right:1px solid var(--bd);background:var(--s1);font-size:12.5px;padding-top:8px;flex:none" data-r="2"><b style="padding:0 12px">{c.t("layers")}</b><div style="margin-top:8px">{lh}</div></div>'
            f'<div class="f1" style="position:relative;background:{"#1e1e1e" if c.dark else "#e5e5e5"};overflow:hidden" data-r="4">{art}</div>{props}</div></div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, title=f"Mobile mockup - {c.app}", activity=f"designing a mobile screen mockup in {c.app}",
               details=[f"layer '{layers[sel]}' selected", f"fill {hexc}", f"size {w} x {h}"], text_hint=f"artboard with heading '{U(title)}'",
               not_visible=r.sample(["other pages of the file", "comments", "the version history", "who else is viewing"], 3))


def tpl_work_files(c):
    r, st = c.rng, c.state
    loc = r.choice(["documents", "downloads", "pictures", "desktop"])
    files = [(c.t("folder"), n, "") for n in r.sample([E("Project files"), E("Backup"), E("Receipts"), E("Holiday 2026"), E("Old drafts")], 2)]
    for n in r.sample(["report_q2.docx", "IMG_2041.jpg", "budget-2026.xlsx", "notes.txt", "setup_v3.exe", "holiday.mp4", "slides_final.pptx", "scan_0012.pdf", "song_demo.mp3", "archive.zip", "map.png", "invoice_4471.pdf"], r.randint(6, 10)):
        ext = n.rsplit(".", 1)[1].upper()
        files.append((f"{ext} file", n, f"{r.randint(1, 9000):,} KB"))
    sel = r.randrange(len(files))
    rows = "".join(f'<tr class="{"on" if i == sel else ""}"><td>{ic("folder" if not s else "doc")} {E(n)}</td><td>{date_str(c)} {c.clock()}</td><td>{t}</td><td style="text-align:right">{s}</td></tr>' for i, (t, n, s) in enumerate(files))
    nav = "".join(f'<div class="it {"on" if k == loc else ""}">{ic(i_)} {c.t(k)}</div>' for i_, k in [("homei", "home"), ("photo", "desktop"), ("download", "downloads"), ("doc", "documents"), ("photo", "pictures"), ("music", "music"), ("video", "videos"), ("grid", "this_pc")])
    dlg = ""
    if st == "copying":
        n = r.randint(5, 900)
        pct = r.randint(3, 95)
        dlg = (f'<div class="card" style="position:absolute;left:50%;top:30%;transform:translateX(-50%);width:460px;padding:18px;box-shadow:0 8px 30px rgba(0,0,0,.35);background:var(--bg);z-index:4" data-r="6">'
               f'<b>{c.t("copying", n=n)}</b><div class="mut" style="font-size:12.5px;margin:6px 0 10px">{c.t(loc)} &rarr; {E("Backup")}</div><div style="font-size:20px"><span data-pct>{pct}%</span></div>'
               f'<div style="height:6px;background:var(--bd);border-radius:3px;margin:8px 0"><i data-load style="display:block;height:100%;width:{pct}%;background:#1a7f37;border-radius:3px"></i></div>'
               f'<div class="mut" style="font-size:12.5px">{c.t("time_remaining", n=r.randint(5, 300))}</div></div>')
    crumbs = f'{c.t("this_pc")} &rsaquo; {c.t(loc)}'
    body = (f'<div class="app"><div class="row" style="height:46px;gap:16px;padding:0 14px;border-bottom:1px solid var(--bd);background:var(--s1);flex:none;font-size:13px" data-r="1">'
            f'<span>{ic("add")} {c.t("new")}</span>{ic("cut")}{ic("copy")}{ic("paste")}{ic("trash")}<span>{ic("sort")}</span><span>{ic("grid")}</span></div>'
            f'<div class="row" style="height:40px;gap:10px;padding:0 12px;flex:none;font-size:13px" data-r="2">{ic("back")}{ic("fwd")}{ic("up")}<div class="inp f1" style="color:var(--fg);padding:5px 10px">{crumbs}</div><div class="inp" style="width:220px;padding:5px 10px">{c.t("search")}</div></div>'
            f'<div class="row f1" style="align-items:stretch;min-height:0;position:relative"><div class="sb" style="width:210px;font-size:13px" data-r="3">{nav}</div><div class="f1" style="overflow:hidden" data-r="4">'
            f'<table class="files" style="border-collapse:collapse;width:100%"><tr><th>{c.t("name")}</th><th>{c.t("date_modified")}</th><th>{c.t("type")}</th><th style="text-align:right">{c.t("size")}</th></tr>{rows}</table></div>{dlg}</div>'
            f'<div class="stbar" data-r="9">{c.t("items_n", n=len(files))}</div></div>')
    if st == "copying":
        act, det, hint = f"copying files in {c.app}", ["copy progress dialog open", f"progress {pct}%", f"folder {U(c.t(loc))}"], f"{U(c.t('copying', n=n))}"
    else:
        act, det, hint = f"browsing the {U(c.t(loc))} folder", [f"{len(files)} items", f"selected: {U(files[sel][1])}", "details view with dates and sizes"], f"{U(c.t(loc))} folder"
    return out(body=body, css=BASE_CSS + WORK_CSS, title=U(c.t(loc)), activity=act, details=det, text_hint=hint,
               not_visible=r.sample(["file contents", "other drives", "hidden files", "the recycle bin"], 3),
               motion={"kind": "loading", "pct": pct, "speed": r.uniform(1, 5)} if st == "copying" else None)


def tpl_work_settings(c):
    r = c.rng
    cats = [("gear", "system"), ("bluetooth", "bluetooth"), ("wifi", "network"), ("edit", "personalization"), ("grid", "apps"), ("person", "accounts"), ("lock", "privacy")]
    on = r.choice([0, 0, 1, 2, 3])
    nav = "".join(f'<div class="it {"on" if i == on else ""}">{ic(n if n in I else "gear")} {c.t(k)}</div>' for i, (n, k) in enumerate(cats))
    if on == 0:
        page = r.choice(["display", "sound"])
        if page == "display":
            b = r.randint(10, 100)
            rows = (f'<div class="srow">{ic("sun")}<div class="f1">{c.t("brightness")}</div><div class="slider"><i style="width:{b}%"></i></div><span>{b}</span></div>'
                    f'<div class="srow">{ic("sun")}<div class="f1">{c.t("night_light")}</div><span>{c.t("off")}</span><div class="tgl off"></div></div>'
                    f'<div class="srow">{ic("grid")}<div class="f1">{c.t("scale")}</div><span class="fbox">{r.choice(["100%", "125%", "150%"])}</span></div>'
                    f'<div class="srow">{ic("grid")}<div class="f1">{c.t("resolution")}</div><span class="fbox">{r.choice(["1920 x 1080", "2560 x 1440", "1366 x 768"])}</span></div>')
        else:
            v = r.randint(0, 100)
            rows = (f'<div class="srow">{ic("vol")}<div class="f1">{c.t("volume")}</div><div class="slider"><i style="width:{v}%"></i></div><span>{v}</span></div>'
                    f'<div class="srow">{ic("headset")}<div class="f1">{c.t("output")}</div><span class="fbox">Speakers (High Definition Audio)</span></div>'
                    f'<div class="srow">{ic("mic")}<div class="f1">{c.t("mute")}</div><div class="tgl off"></div></div>')
        heading = f'{c.t("system")} &rsaquo; {c.t(page)}'
        sub = page
    else:
        k = cats[on][1]
        tg = "".join(f'<div class="srow">{ic("gear")}<div class="f1">{E(x)}</div><span>{c.t("on" if t else "off")}</span><div class="tgl {"" if t else "off"}"></div></div>'
                     for x, t in ((x, r.random() < 0.6) for x in r.sample(["Bluetooth", "Wi-Fi", "Airplane mode", "Dark mode", "Transparency effects", "Location", "Notifications", "Auto sync"], 4)))
        rows = tg
        heading = c.t(k)
        sub = k
    me = c.nick()
    body = (f'<div class="app"><div class="row f1" style="align-items:stretch;min-height:0"><div style="width:300px;padding:12px;flex:none" data-r="1"><div class="row" style="gap:12px;padding:8px">{c.avatar(me, 60)}'
            f'<div class="col"><b>{me}</b><span class="mut" style="font-size:12px">Local account</span></div></div><div class="inp" style="margin:10px 4px">{c.t("search")}</div><div class="sb" style="padding:0">{nav}</div></div>'
            f'<div class="f1" style="padding:24px 36px;overflow:hidden" data-r="2"><div style="font-size:28px;font-weight:600;margin-bottom:20px">{heading}</div>{rows}</div></div></div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, title=c.app, activity=f"changing system settings: {U(heading)}", details=[f"page: {U(heading)}", "toggles and sliders", "category list on the left"],
               text_hint=U(heading), not_visible=r.sample(["other settings pages", "the Wi-Fi password", "installed updates", "admin rights"], 3), extra={"settings_page": sub})


# ---------------------------------------------------------------- other

ARTISTS = ["Velvet Harbor", "Juniper Static", "Moss & Echo", "Low Lantern", "Cobalt Avenue", "Paper Satellites", "The Quiet Ferns", "Solenne Drift"]


def tpl_music(c):
    r, st = c.rng, c.state
    pl = E(r.choice(["Morning Focus", "Rainy Day", "Late Night Drive", "Weekend Mix", "Deep Work", "Gym Set"]))
    songs = [(c.p("song"), E(r.choice(ARTISTS)), f"{r.randint(2, 5)}:{r.randint(0, 59):02d}") for _ in range(12)]
    cur = r.randrange(len(songs))
    rows = "".join(f'<tr style="{"color:var(--acc)" if i == cur else ""}"><td style="width:30px">{ic("music") if i == cur and st == "playing" else i + 1}</td><td><b>{s}</b><div class="mut" style="font-size:12px">{a}</div></td>'
                   f'<td class="mut">{E(r.choice(["Single", "Field Notes", "Glass Garden", "Night Bus"]))}</td><td class="mut">{d}</td></tr>' for i, (s, a, d) in enumerate(songs))
    nav = "".join(f'<div class="it">{ic(n)} {c.t(k)}</div>' for n, k in [("homei", "home"), ("search", "search"), ("music", "library")])
    pls = "".join(f'<div class="it" style="font-size:13px">{E(x)}</div>' for x in ["Morning Focus", "Rainy Day", "Late Night Drive", "Weekend Mix", "Deep Work"])
    s, a, d = songs[cur]
    dm, ds = map(int, d.split(":"))
    dur = dm * 60 + ds
    pos = r.randint(1, dur - 1)
    play = st == "playing"
    bar = (f'<div class="row" style="height:84px;padding:0 18px;gap:14px;border-top:1px solid var(--bd);background:var(--s1);flex:none" data-r="9"><div style="width:56px;height:56px;border-radius:6px;overflow:hidden">{c.canvas("scene", "abstract")}</div>'
           f'<div class="col" style="width:240px"><b>{s}</b><span class="mut" style="font-size:12px">{a}</span></div><div class="f1 col" style="align-items:center;gap:6px"><div class="row" style="gap:22px;font-size:18px">{ic("shuffle")}{ic("prev")}'
           f'<span style="width:38px;height:38px;border-radius:50%;background:var(--fg);color:var(--bg);display:flex;align-items:center;justify-content:center">{ic("pause" if play else "play")}</span>{ic("next")}{ic("repeat")}</div>'
           f'<div class="row" style="gap:8px;width:70%;font-size:11.5px"><span data-time>{pos // 60}:{pos % 60:02d}</span><div class="f1" style="height:4px;background:var(--bd);border-radius:2px"><i data-prog style="display:block;height:100%;width:{pos / dur * 100:.1f}%;background:var(--fg);border-radius:2px"></i></div><span>{d}</span></div></div>'
           f'<div class="row" style="gap:8px;width:200px">{ic("vol")}<div class="f1" style="height:4px;background:var(--fg);border-radius:2px;opacity:.6"></div></div></div>')
    body = (f'<div class="app"><div class="row f1" style="align-items:stretch;min-height:0"><div class="sb" style="width:230px;background:var(--s2)" data-r="1"><div class="logo" style="padding:8px 12px 14px"><i></i>{E(c.app)}</div>{nav}'
            f'<div class="mut" style="padding:16px 12px 6px;font-size:12px">{c.t("playlists").upper()}</div>{pls}</div><div class="f1" style="overflow:hidden;padding:24px" data-r="2"><div class="row" style="gap:22px;align-items:flex-end">'
            f'<div style="width:200px;height:200px;border-radius:8px;overflow:hidden;flex:none">{c.canvas("scene", r.choice(["abstract", "landscape", "city"]))}</div><div><div class="mut" style="font-size:12px">{c.t("playlists")}</div>'
            f'<div style="font-size:44px;font-weight:800">{pl}</div><div class="mut">{c.t("songs_n", n=len(songs))}</div></div></div>'
            f'<table style="width:100%;margin-top:18px;border-collapse:collapse;font-size:14px"><tr class="mut" style="font-size:12px"><td>#</td><td>{c.t("title_col")}</td><td>{c.t("album")}</td><td></td></tr>{rows}</table></div></div>{bar}</div>')
    return out(body=body, css=BASE_CSS + WORK_CSS, title=f"{U(s)} - {U(a)}" if play else c.app,
               activity=f"listening to {U(s)} by {U(a)}" if play else f"music paused on {U(s)} by {U(a)}",
               details=[f"playlist {U(pl)}", f"track: {U(s)} - {U(a)}", "pause button shown, music playing" if play else "play button shown, music paused"],
               text_hint=f"{U(s)} - {U(a)}, {pos // 60}:{pos % 60:02d} / {d}", not_visible=r.sample(["the lyrics", "the volume level heard", "listening history", "who else is listening"], 3),
               motion={"kind": "video", "pos": pos, "dur": dur} if play else None)


DESK_CSS = """
.dicons{position:absolute;left:8px;top:8px;display:grid;grid-auto-flow:column;grid-template-rows:repeat(auto-fill,96px);gap:4px;height:calc(100% - 70px)}
.dicon{width:84px;display:flex;flex-direction:column;align-items:center;gap:4px;color:#fff;font-size:12px;text-align:center;text-shadow:0 1px 3px #000}
.dicon b{width:44px;height:40px;border-radius:6px;display:block}
"""


def tpl_desktop(c):
    r, st = c.rng, c.state
    wall = c.canvas("scene", r.choice(["landscape", "abstract", "city"]))
    if st == "lock_screen":
        tm = c.clock()
        dt = f"{weekday(c.lang, r.randint(0, 6))}, {date_str(c)}"
        body = (f'<div class="app" style="background:#000">{wall}<div style="position:absolute;left:0;right:0;top:12%;text-align:center;color:#fff;text-shadow:0 2px 8px rgba(0,0,0,.5)" data-r="1">'
                f'<div style="font-size:120px;font-weight:600">{tm}</div><div style="font-size:24px">{E(dt)}</div></div>'
                f'<div style="position:absolute;right:28px;bottom:24px;color:#fff;font-size:20px" class="row">{ic("wifi")}&nbsp;&nbsp;{ic("battery")}</div>'
                f'<div style="position:absolute;left:28px;bottom:24px;color:#fff;text-shadow:0 1px 4px #000" data-r="2">{r.randint(-5, 33)}&deg; &nbsp;{E(r.choice(["Cloudy", "Sunny", "Rain", "Clear"]))}</div></div>')
        return out(body=body.replace("<canvas", '<canvas style="position:absolute;inset:0"', 1), css=BASE_CSS + DESK_CSS, frame="full", title="", activity="the PC is on the lock screen",
                   details=[f"clock shows {tm}", "date under the clock", "no apps visible"], text_hint=f"{tm}, {dt}", not_visible=["any open apps", "notifications' content", "the user"])
    icons = [(c.t("recycle_bin"), "#8aa"), (c.t("this_pc"), "#69c")] + [(E(x), col) for x, col in r.sample([("Project files", "#e8b84a"), ("Photos", "#e8b84a"), ("notes.txt", "#ddd"), ("budget-2026.xlsx", "#3a8"),
                                                                                                         ("Screenshots", "#e8b84a"), ("setup_v3.exe", "#77a"), ("Games", "#e8b84a"), ("report_q2.docx", "#47c")], r.randint(2, 7))]
    ih = "".join(f'<div class="dicon"><b style="background:{col}"></b><span>{n}</span></div>' for n, col in icons)
    body = f'<div class="app" style="background:#000"><div style="position:absolute;inset:0">{wall}</div><div class="dicons" data-r="1">{ih}</div></div>'
    return out(body=body, css=BASE_CSS + DESK_CSS, frame="desktop", title="", activity="looking at the empty desktop, no app open",
               details=[f"{len(icons)} desktop icons", "wallpaper visible", "taskbar at the bottom"], text_hint="desktop icons: " + ", ".join(U(n) for n, _ in icons[:4]),
               not_visible=r.sample(["any open window", "file contents", "the browser", "notifications"], 3))


def tpl_installer(c):
    r, st = c.rng, c.state
    name = E(c.app)
    if st == "update_ready":
        pct = 100
        dlg = (f'<div style="padding:28px 30px" data-r="1"><div class="row" style="gap:14px"><span style="width:46px;height:46px;border-radius:10px;background:var(--acc);display:inline-block"></span>'
               f'<div><b style="font-size:18px">{c.t("update_ready")}</b><div class="mut">{name} {r.randint(2, 9)}.{r.randint(0, 20)}.{r.randint(0, 9)}</div></div></div>'
               f'<div style="margin:18px 0">{c.t("update_restart")}</div><div class="row" style="gap:10px;justify-content:flex-end"><span class="btno">{c.t("later")}</span><span class="btnp">{c.t("restart_now")}</span></div></div>')
        act, det, hint = f"an update for {c.app} is ready and asks to restart", ["restart now / later buttons", "update dialog over the desktop", "download finished"], U(c.t("update_ready"))
        motion = None
    elif st == "complete":
        dlg = (f'<div class="row" style="height:100%;align-items:stretch" data-r="1"><div style="width:160px;background:linear-gradient(hsl({c.hue},55%,40%),hsl({c.hue + 40},55%,30%));flex:none"></div><div class="col f1" style="padding:24px">'
               f'<b style="font-size:20px">{c.t("setup_complete", name=c.app)}</b><div style="margin:18px 0">&#9745; {c.t("launch_now")}</div><span class="f1"></span>'
               f'<div class="row" style="gap:10px;justify-content:flex-end"><span class="btno" style="opacity:.5">{c.t("back")}</span><span class="btnp">{c.t("finish")}</span></div></div></div>')
        act, det, hint = f"finished installing {c.app}", ["setup complete page", "'launch now' checkbox ticked", "Finish button"], U(c.t("setup_complete", name=c.app))
        motion = None
    else:
        pct = r.randint(2, 96)
        path = E(f"C:\\Program Files\\{c.app}\\" + r.choice(["lib\\core.dll", "resources\\app.pak", "bin\\helper.exe", "locales\\fr.pak", "assets\\icons.dat"]))
        steps = "".join(f'<div style="padding:6px 0;{"font-weight:700" if i == 3 else "opacity:.7"}">{c.t(k)}</div>' for i, k in enumerate(["welcome_setup", "license", "location", "installing", "finish"]))
        dlg = (f'<div class="row" style="height:100%;align-items:stretch" data-r="1"><div style="width:170px;padding:18px;background:var(--s2);font-size:13px;flex:none">{steps}</div><div class="col f1" style="padding:22px">'
               f'<b style="font-size:18px">{c.t("installing")} {name}</b><div class="mut" style="margin:10px 0">{c.t("extracting")}</div><div style="height:8px;background:var(--bd);border-radius:4px"><i data-load style="display:block;height:100%;width:{pct}%;background:var(--acc);border-radius:4px"></i></div>'
               f'<div class="row" style="margin-top:6px;font-size:12px"><span class="mut f1 ell">{path}</span><span data-pct>{pct}%</span></div><span class="f1"></span>'
               f'<div class="row" style="gap:10px;justify-content:flex-end"><span class="btno" style="opacity:.5">{c.t("back")}</span><span class="btno" style="opacity:.5">{c.t("next")}</span><span class="btno">{c.t("cancel")}</span></div></div></div>')
        act, det, hint = f"installing {c.app}, progress {pct}%", [f"progress bar at {pct}%", "extracting files", "Next button disabled"], f"{U(c.t('installing'))} {c.app} {pct}%"
        motion = {"kind": "loading", "pct": pct, "speed": r.uniform(1, 6)}
    return out(body=f'<div class="app">{dlg}</div>', css=BASE_CSS + WORK_CSS, frame="dialog", title=f"{c.app} Setup", activity=act, details=det, text_hint=hint,
               not_visible=["the app's features", "the download size", "other open windows' content"], motion=motion)


def tpl_search(c):
    r, st = c.rng, c.state
    q = c.p("search_query")
    letters = "".join(f'<span style="color:hsl({(i * 70 + c.hue) % 360},65%,48%)">{ch}</span>' for i, ch in enumerate(E(c.app)))
    if st == "typing":
        cut = r.randint(max(2, len(q) // 3), len(q))
        sugg = "".join(f'<div style="padding:8px 18px">{ic("search")} <b>{q[:cut]}</b>{E(x)}</div>' for x in ["", " 2026", " " + U(c.t("news")).lower(), " " + U(c.t("videos")).lower()])
        body = (f'<div class="app"><div class="f1" style="display:flex;flex-direction:column;align-items:center;padding-top:16vh" data-r="1"><div style="font-size:72px;font-weight:700;letter-spacing:-2px">{letters}</div>'
                f'<div class="card" style="width:600px;margin-top:26px;border-radius:24px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,.15)"><div style="padding:12px 18px">{ic("search")} {q[:cut]}<span class="caret"></span></div>'
                f'<div style="border-top:1px solid var(--bd);padding:6px 0">{sugg}</div></div></div></div>')
        return out(body=body, css=BASE_CSS, frame="browser", title=c.app, url=f"{c.app.lower()}.search", activity=f"typing a web search: {U(q[:cut])}",
                   details=[f"partial query: {U(q[:cut])}", "suggestion dropdown open", "no results yet"], text_hint=f"search box '{U(q[:cut])}'",
                   not_visible=["search results", "search history", "other tabs"])
    sites = ["fieldnotes.example", "askwell.org", "pinewoodherald.news", "howto.example", "recipes.example", "devdocs.example", "cartwell.shop"]
    res = []
    for _ in range(6):
        s = r.choice(sites)
        t = r.choice([c.p("forum_title"), c.p("headline"), c.p("video_title"), q + " - " + E(s.split(".")[0].capitalize())])
        res.append(f'<div style="margin-bottom:26px;max-width:640px"><div class="row" style="gap:8px;font-size:13px">{c.avatar(s, 26)}<div class="col"><span>{E(s)}</span><span class="mut" style="font-size:12px">https://{E(s)} &rsaquo; {E(r.choice(["guide", "post", "article", "q"]))}</span></div></div>'
                f'<div style="color:{"#8ab4f8" if c.dark else "#1a0dab"};font-size:20px;margin:4px 0">{t}</div><div class="mut" style="font-size:14px;line-height:1.5">{date_str(c)} — {" ".join(c.p("doc", 2))}</div></div>')
    paa = "".join(f'<div style="padding:12px 0;border-bottom:1px solid var(--bd)" class="row"><span class="f1">{c.p("forum_title")}</span>{ic("down")}</div>' for _ in range(3))
    tabs = "".join(f'<span style="{"border-bottom:3px solid var(--acc);color:var(--acc)" if i == 0 else ""};padding-bottom:8px">{c.t(k)}</span>' for i, k in enumerate(["all", "images", "videos", "news", "more"]))
    nres = f"{r.randint(1, 900):,},{r.randint(100, 999)},000"
    body = (f'<div class="app"><div class="row" style="gap:28px;padding:18px 28px 0;align-items:center" data-r="1"><div style="font-size:28px;font-weight:700">{letters}</div><div class="card" style="width:640px;border-radius:24px;padding:10px 18px" class="row">{q} <span style="float:right">{ic("search")}</span></div></div>'
            f'<div class="row" style="gap:26px;padding:16px 0 0 190px;border-bottom:1px solid var(--bd);font-size:14px" data-r="2">{tabs}</div><div class="scrolly f1" data-scroll style="padding:14px 0 0 190px" data-r="3">'
            f'<div class="mut" style="font-size:13px;margin-bottom:18px">{c.t("about_results", n=nres)}</div>{"".join(res[:3])}<div style="max-width:640px;margin-bottom:26px"><b style="font-size:20px">{c.t("people_ask")}</b>{paa}</div>{"".join(res[3:])}</div></div>')
    body = body.replace('<div class="card" style="width:640px;border-radius:24px;padding:10px 18px" class="row">', '<div class="card" style="width:640px;border-radius:24px;padding:10px 18px">')
    return out(body=body, css=BASE_CSS, frame="browser", title=f"{U(q)} - {c.app}", url=f"{c.app.lower()}.search/?q=" + U(q).replace(" ", "+"), activity=f"looking at web search results for '{U(q)}'",
               details=[f"query: {U(q)}", "list of result links", "'people also ask' box"], text_hint=f"search '{U(q)}'", not_visible=r.sample(["the pages behind the links", "search history", "ads", "other tabs"], 3),
               motion={"kind": "scroll"})
