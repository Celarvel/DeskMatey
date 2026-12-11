"""HTML templates for rendered screens, one per taxonomy class (plan section 7.3).

Every template returns a dict: body, css, frame ('full' | 'app' | 'browser'), title, url,
activity, details, text_hint, not_visible, motion. All app names are invented.
"""
import html
from screens_text import ui, pool, nick, weekday, LANGS, POOLS
from screens_code import SNIPPETS, highlight

E = html.escape

# Taxonomy: group -> class -> states.
GAME_GENRES = ["shooter", "moba", "rpg", "strategy", "sandbox", "racing", "sports", "card", "puzzle", "visual_novel"]
GAME_STATES = ["menu", "loading", "gameplay", "inventory_map", "cutscene", "defeat", "victory", "lobby", "pause"]
TAXONOMY = {
    "games": {g: GAME_STATES for g in GAME_GENRES},
    "code": {"editor": ["writing", "error", "failing_test", "build_running", "reading_docs"],
             "terminal": ["writing", "error", "failing_test", "build_running", "reading_docs"],
             "diff": ["reviewing", "failing_test", "build_running", "writing"],
             "debugger": ["breakpoint", "error"],
             "notebook": ["writing", "error", "running"]},
    "video": {"long": ["playing", "paused", "ad", "fullscreen", "comments_open"],
              "short": ["playing", "paused", "ad", "comments_open"],
              "livestream": ["playing", "paused", "ad", "fullscreen"],
              "video_call": ["in_call", "screen_share", "chat_open"]},
    "feeds": {k: ["scrolling", "reading", "composing"] for k in ["social", "forum", "news", "shopping"]},
    "chat": {"text_chat": ["reading", "typing"], "call": ["in_call"], "dms": ["reading", "typing"], "server_list": ["browsing"]},
    "work": {"document": ["editing", "reading"], "spreadsheet": ["editing"], "slides": ["editing", "presenting"],
             "email": ["inbox", "reading", "composing"], "pdf": ["reading"], "design": ["editing"],
             "file_manager": ["browsing", "copying"], "settings": ["browsing"]},
    "other": {"music_player": ["playing", "paused"], "desktop": ["desktop", "lock_screen"],
              "installer": ["installing", "update_ready", "complete"], "search": ["results", "typing"]},
}

# Invented app, game and site names. No real products.
APPS = {
    "shooter": ["Ironveil Protocol", "Static Front", "Hollowpoint Drift", "Vanta Squad", "Cinder Line", "Redshift Ops", "Grayfield", "Brasswire Siege"],
    "moba": ["Lanes of Aether", "Quarrel Tide", "Crownbreak Arena", "Seven Spires", "Glyphwar", "Ember Lanes", "Thornkeep Clash"],
    "rpg": ["Ashen Lantern", "Thornwake", "Mirefall Chronicles", "Saltmarch", "Emberveil", "Wyrdmoor", "Lanternfall", "Cobalt Pilgrim"],
    "strategy": ["Kingdoms of Brine", "Hexfold", "Cartographer's War", "Dominion of Reeds", "Steelmeadow", "Banner & Brick", "Frontier Ledger"],
    "sandbox": ["Blockhollow", "Cubewild", "Terraloom", "Voxel Valley", "Deepdig", "Mossworks", "Pebblestack"],
    "racing": ["Nitro Ribbon", "Apex Drift Club", "Gravel Kings", "Circuit Bloom", "Redline Coast", "Turbo Lantern", "Slipstream 77"],
    "sports": ["Goalline Pro 26", "Courtside Kings", "Striker Union", "Fieldday Football", "Rally Point Tennis", "Pitchside Manager"],
    "card": ["Deckspire", "Arcane Ledger", "Spellfold", "Tavern Gambit", "Cardinal Clash", "Inkbound"],
    "puzzle": ["Gem Cascade", "Tilt & Tumble", "Bubble Orchard", "Matchwick", "Sugar Grid", "Prism Pop"],
    "visual_novel": ["Summer at Kiriya Station", "Lantern Letters", "After the Rain Club", "Paper Moon Diary", "Seaside Promise", "Clocktower Days"],
    "editor": ["Quillcode", "Lumen IDE", "Fernwrite", "Bramble Studio", "Codeloft", "Patchwork Editor"],
    "debugger": ["Quillcode", "Lumen IDE", "Fernwrite", "Bramble Studio", "Codeloft"],
    "terminal": ["Shellwise", "Tide Terminal", "Conch", "Kiln Shell", "Ferry Term"],
    "diff": ["Mergeway", "Patchyard", "Branchly", "Revuedeck", "Codeharbor"],
    "notebook": ["Inkwell Notebook", "Cellbook", "Scratchlab", "Datapad"],
    "long": ["Vidora", "Tubeloom", "Clipstead", "Reelhaven", "Watchfold"],
    "short": ["Snapreel", "Loopsy", "Flicklet", "Quickcut"],
    "livestream": ["Streamhollow", "Liveloft", "Castbloom", "Beamyard"],
    "video_call": ["Meetwell", "Huddleroom", "Talkpane", "Circlecall"],
    "social": ["Chirpline", "Murmurly", "Echofeed", "Bluefinch", "Plazanote"],
    "forum": ["Threadbare", "Campfire Boards", "Askwell", "Porchlight Forum", "Nookboard"],
    "news": ["The Lantern Gazette", "Pinewood Herald", "Northgate Post", "Daily Ledgerline", "City Wireframe"],
    "shopping": ["Cartwell", "Bazaarly", "Shelfmart", "Pebble Market", "Trovebox"],
    "text_chat": ["Guildhall", "Burrow", "Chattern", "Nestchat", "Parlorly"],
    "call": ["Guildhall", "Burrow", "Chattern", "Nestchat", "Parlorly"],
    "dms": ["Pingly", "Whisperbox", "Linkle", "Guildhall", "Burrow"],
    "server_list": ["Guildhall", "Burrow", "Chattern", "Nestchat"],
    "document": ["Pagewright", "Scribewell", "Leafdoc", "Inkdesk"],
    "spreadsheet": ["Gridwell", "Tallybook", "Cellar Sheets", "Ledgerly"],
    "slides": ["Deckhand", "Stagepoint", "Pitchboard", "Slidewell"],
    "email": ["Mailwick", "Lettermill", "Inkpost", "Owlmail"],
    "pdf": ["Folio Reader", "Pagefold", "Paperlens"],
    "design": ["Penumbra Draw", "Kitebrush", "Gridsmith", "Shapeyard"],
    "file_manager": ["Folders", "Cabinet", "Filebay"],
    "settings": ["Settings", "Control Center", "Preferences"],
    "music_player": ["Tunewell", "Groovehouse", "Melodeck", "Lullwave"],
    "desktop": ["Desktop"],
    "installer": ["Pixelorchard", "Cloudnote", "Voxbridge", "Sketchmoor", "Tidepool Sync"],
    "search": ["Seekly", "Findwell", "Querio", "Wayfind"],
}

# Fluent icon code points (Segoe Fluent Icons).
I = dict(menu="E700", search="E721", gear="E713", back="E72B", fwd="E72A", reload="E72C", minimize="E921", maximize="E922",
         close="E8BB", play="E768", pause="E769", prev="E892", next="E893", shuffle="E8B1", repeat="E8EE", vol="E767",
         full="E740", msg="E8BD", mic="E720", video="E714", phone="E717", folder="E8B7", doc="E8A5", photo="E91B",
         homei="E80F", star="E735", like="E8E1", share="E72D", add="E710", x="E711", warn="E7BA", err="E783", check="E73E",
         wifi="E701", battery="E850", person="E77B", more="E712", down="E70D", right="E76C", bug="EBE8", code="E943",
         mail="E715", cart="E7BF", lock="E72E", bell="EA8F", heart="EB51", bookmark="E8A4", comment="E90A", save="E74E",
         undo="E7A7", redo="E7A6", bold="E8DD", italic="E8DB", underline="E8DC", grid="E80A", headset="E95B", game="E7FC",
         globe="E774", trash="E74D", copy="E8C8", cut="E8C6", paste="E77F", sort="E8CB", filter="E71C", upload="E898",
         download="E896", refresh="E72C", edit="E70F", up="E70E", left="E76B", hand="E768", camoff="E8AA", micoff="EC54",
         flag="E7C1", pin="E718", info="E946", sync="E895", sun="E706", music="E8D6", stop="E71A", step="E7F7", pen="E76D")


def ic(name, extra=""):
    return f'<span class="ic {extra}">&#x{I[name]};</span>'


class Ctx:
    def __init__(self, rng, lang, theme, group, cls, state, app, variant, W, H, seed):
        self.rng, self.lang, self.theme, self.group, self.cls = rng, lang, theme, group, cls
        self.state, self.app, self.variant, self.W, self.H, self.seed = state, app, variant, W, H, seed
        self.hue = rng.randint(0, 359)
        self.dark = theme == "dark"
        self._used = {}

    def t(self, key, **kw):
        return E(ui(key, self.lang, **kw))

    def p(self, name, k=None):
        """Pick from a content pool, avoiding repeats on one page until the pool runs out."""
        if k:
            return [E(x) for x in pool(name, self.lang, self.rng, k)]
        used = self._used.setdefault(name, set())
        rows = POOLS[name]
        free = [i for i in range(len(rows)) if i not in used]
        if not free:
            used.clear()
            free = list(range(len(rows)))
        i = self.rng.choice(free)
        used.add(i)
        return E(rows[i][LANGS.index(self.lang)])

    def nick(self):
        return E(nick(self.lang, self.rng))

    def seed2(self):
        return self.rng.randint(1, 2**31 - 1)

    def num(self, lo, hi):
        """Compact count like 12K, 1.2M."""
        n = self.rng.randint(lo, hi)
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M"
        if n >= 1000:
            return f"{n // 1000}K"
        return str(n)

    def ago(self):
        r = self.rng.random()
        return self.t("min_ago", n=self.rng.randint(1, 59)) if r < 0.5 else self.t("h_ago", n=self.rng.randint(1, 23))

    def canvas(self, kind, v, anim=False, cls="k", style=""):
        a = ' data-anim="1"' if anim else ""
        return f'<canvas class="{cls}" data-k="{kind}" data-v="{v}" data-seed="{self.seed2()}"{a} style="{style}"></canvas>'

    def avatar(self, name, size=32):
        h = (sum(map(ord, name)) * 37) % 360
        ch = E(html.unescape(name)[:1].upper())
        return f'<span class="av" style="width:{size}px;height:{size}px;background:hsl({h},45%,45%);font-size:{size * 0.45:.0f}px" data-noocr>{ch}</span>'

    def clock(self):
        return f"{self.rng.randint(0, 23):02d}:{self.rng.randint(0, 59):02d}"


def out(**kw):
    d = dict(body="", css="", frame="app", title="", url="", activity="", details=[], text_hint="", not_visible=[], motion=None, extra={})
    d.update(kw)
    return d


# ---------------------------------------------------------------- games

GAME_NV = ["the player's real name", "the player's face", "voice chat audio", "the game's price", "how long they have played today"]


def _game_hud(c, g):
    """Gameplay HUD per genre. Returns (html, details, hint)."""
    r = c.rng
    hp = r.randint(8, 100)
    det, hint = [], ""
    vh = "vh"
    bar = lambda pct, col, w=22: f'<div class="hbar" style="width:{w}{vh}"><i style="width:{pct}%;background:{col}"></i></div>'
    if g == "shooter":
        ammo, res = r.randint(0, 30), r.randint(0, 180)
        a, b = r.randint(0, 15), r.randint(0, 15)
        kills = "".join(f'<div>{c.nick()} <span class="ic">&#x{I["right"]};</span> {c.nick()}</div>' for _ in range(r.randint(1, 3)))
        h = (f'<div class="xhair"></div><div class="hud bl">{hp} {bar(hp, "#e44" if hp < 30 else "#eee")}</div>'
             f'<div class="hud br big">{ammo} <span class="sm">/ {res}</span></div><div class="hud tc big">{a} - {b}<div class="sm">{r.randint(0, 4)}:{r.randint(0, 59):02d}</div></div>'
             f'<div class="hud tr killfeed">{kills}</div><div class="hud tl mini"></div>')
        det = [f"health {hp}", f"ammo {ammo}/{res}", f"score {a}-{b}"]
        if ammo == 0:
            det[1] = "magazine empty"
        hint = f"HUD: {hp} health, {ammo}/{res} ammo, score {a}-{b}"
    elif g == "moba":
        k1, k2 = r.randint(0, 40), r.randint(0, 40)
        cds = "".join(f'<div class="abil">{"" if r.random() < 0.5 else r.randint(1, 12)}<span class="key">{k}</span></div>' for k in "QWER")
        h = (f'<div class="hud tc big">{k1} <span class="sm">vs</span> {k2}<div class="sm">{r.randint(5, 40)}:{r.randint(0, 59):02d}</div></div>'
             f'<div class="hud bc col" style="align-items:center"><div class="row">{cds}</div>{bar(hp, "#3c3")}{bar(r.randint(10, 100), "#38f")}</div>'
             f'<div class="hud br mini sq"></div><div class="hud bl">{c.t("gold")} {r.randint(200, 9000)}</div>')
        det = [f"team kills {k1} vs {k2}", f"health {hp}%", "ability bar with cooldowns"]
        hint = f"kills {k1} vs {k2}, gold counter"
    elif g == "rpg":
        q = c.p("quest")
        slots = "".join(f'<div class="slot">{i + 1}</div>' for i in range(8))
        h = (f'<div class="hud tl col"><div class="row" style="gap:1vh">{c.avatar(c.app, 48)}<div class="col">'
             f'<b>{c.t("level")} {r.randint(1, 60)}</b>{bar(hp, "#d33", 18)}{bar(r.randint(10, 100), "#36d", 18)}</div></div></div>'
             f'<div class="hud tr col qlog"><b>{c.t("quest")}</b><span>{q}</span></div><div class="hud bc row">{slots}</div>')
        det = [f"health {hp}%", f"quest: {html.unescape(q)}", "hotbar with 8 slots"]
        hint = f"quest tracker: {html.unescape(q)}"
    elif g == "strategy":
        res = [("wood", "#a8743a"), ("stone", "#999"), ("food", "#d9b13b"), ("gold", "#f2d046")]
        rs = "".join(f'<span class="res"><i style="background:{col}"></i>{r.randint(50, 9999)}</span>' for _, col in res)
        turn = r.randint(1, 180)
        cmd = "".join(f'<div class="slot">{ic(n)}</div>' for n in ["flag", "x", "pin", "gear", "add", "check"])
        h = (f'<div class="hud topbar row">{rs}<span class="f1"></span><span>{c.t("turn")} {turn}</span></div>'
             f'<div class="hud bl mini sq"></div><div class="hud bc panel row">{cmd}</div><div class="hud br"><div class="btn big-btn">{c.t("end_turn")}</div></div>')
        det = [f"turn {turn}", "resource bar at top", "unit selected"]
        hint = f"resources bar, turn {turn}, end turn button"
    elif g == "sandbox":
        slots = "".join(f'<div class="slot" style="background:hsl({r.randint(0, 360)},30%,40%)">{r.choice(["", r.randint(1, 64)])}</div>' for _ in range(9))
        hearts = "".join(f'<span style="color:{"#e33" if i < hp // 10 else "#444"}">&#9829;</span>' for i in range(10))
        h = f'<div class="xhair small"></div><div class="hud bc col" style="align-items:center"><div class="hearts">{hearts}</div><div class="row">{slots}</div></div>'
        det = [f"{hp // 10} of 10 hearts", "9-slot hotbar", "block terrain"]
        hint = "hotbar and hearts, no text"
    elif g == "racing":
        pos, n = r.randint(1, 8), 8
        lap, laps = r.randint(1, 3), 3
        spd = r.randint(60, 310)
        h = (f'<div class="hud tl big">{c.t("position")} {pos}/{n}<div class="sm">{c.t("lap")} {lap}/{laps}</div><div class="sm">{r.randint(0, 2)}:{r.randint(10, 59)}.{r.randint(100, 999)}</div></div>'
             f'<div class="hud br big">{spd}<span class="sm"> km/h</span></div><div class="hud tr mini"></div>')
        det = [f"position {pos} of {n}", f"lap {lap}/{laps}", f"{spd} km/h"]
        hint = f"position {pos}/{n}, lap {lap}/{laps}, speed {spd}"
    elif g == "sports":
        a, b = r.randint(0, 4), r.randint(0, 4)
        tm = f"{r.randint(1, 90)}:{r.randint(0, 59):02d}"
        h = (f'<div class="hud tl score row"><span class="tm" style="background:#c33">HOM</span><b>{a} - {b}</b><span class="tm" style="background:#33c">AWY</span><span>{tm}</span></div>'
             f'<div class="hud bl col"><b>{c.nick()}</b>{bar(r.randint(20, 100), "#3c3", 16)}</div>')
        det = [f"score {a}-{b}", f"match clock {tm}", "top-down pitch"]
        hint = f"scoreboard {a}-{b} at {tm}"
    elif g == "card":
        mana = r.randint(0, 10)
        h = (f'<div class="hud bl col"><div class="row" style="gap:1vh">{c.avatar(c.nick(), 56)}<b>{r.randint(1, 30)} &#9829;</b></div><div>{mana}/10</div></div>'
             f'<div class="hud tl row" style="gap:1vh">{c.avatar(c.nick(), 44)}<b>{r.randint(1, 30)} &#9829;</b></div>'
             f'<div class="hud cr"><div class="btn big-btn">{c.t("end_turn")}</div></div>')
        det = [f"{mana}/10 mana", "cards in hand", "board with played cards"]
        hint = "end turn button, health and mana numbers"
    elif g == "puzzle":
        sc, mv, lv = r.randint(0, 99999), r.randint(0, 30), r.randint(1, 900)
        h = (f'<div class="hud tl col"><span class="sm">{c.t("level")} {lv}</span><b class="big">{sc}</b></div>'
             f'<div class="hud tr col" style="align-items:center"><span class="sm">{c.t("moves")}</span><b class="big">{mv}</b></div>')
        det = [f"level {lv}", f"score {sc}", f"{mv} moves left"]
        hint = f"level {lv}, score {sc}, moves {mv}"
    else:  # visual_novel
        who = c.nick()
        line = c.p("vn_line")
        btns = "".join(f"<span>{x}</span>" for x in [c.t("auto"), c.t("skip"), c.t("save"), c.t("load"), c.t("log")])
        h = f'<div class="vnbox"><div class="vnname">{who}</div><div class="vntext">{line}</div><div class="vnbtns row">{btns}</div></div>'
        det = [f"speaker: {html.unescape(who)}", "dialogue box at bottom", "character portrait"]
        hint = f"dialogue: {html.unescape(line)}"
    return h, det, hint


GAME_CSS = """
.game{position:absolute;inset:0;overflow:hidden;background:#000;color:#fff;font-size:2.2vh;text-shadow:0 1px 3px rgba(0,0,0,.8)}
.game canvas.k{position:absolute;inset:0}
.hud{position:absolute;font-weight:600}
.tl{left:2.5vh;top:2.5vh}.tr{right:2.5vh;top:2.5vh}.bl{left:2.5vh;bottom:2.5vh}.br{right:3vh;bottom:2.5vh}.tc{left:50%;top:2vh;transform:translateX(-50%);text-align:center}.bc{left:50%;bottom:2vh;transform:translateX(-50%)}.cr{right:3vh;top:50%}
.big{font-size:4.2vh}.sm{font-size:1.8vh;opacity:.9}
.hbar{height:1.2vh;background:rgba(0,0,0,.5);margin:.4vh 0;border:1px solid rgba(255,255,255,.3)}.hbar i{display:block;height:100%}
.xhair{position:absolute;left:50%;top:50%;width:3vh;height:3vh;margin:-1.5vh;border:2px solid rgba(255,255,255,.8);border-radius:50%}.xhair.small{width:1.4vh;height:1.4vh;margin:-.7vh;border-radius:0;border-width:0 0 0 0;background:linear-gradient(#fff,#fff) center/2px 100% no-repeat,linear-gradient(#fff,#fff) center/100% 2px no-repeat}
.mini{width:20vh;height:20vh;border-radius:50%;background:rgba(20,30,20,.6);border:2px solid rgba(255,255,255,.5)}.mini.sq{border-radius:4px}
.killfeed div{font-size:1.7vh;background:rgba(0,0,0,.4);padding:.3vh .8vh;margin-bottom:.4vh}
.abil{width:6vh;height:6vh;margin:0 .4vh;background:rgba(30,30,50,.85);border:2px solid #b9a25a;display:flex;align-items:center;justify-content:center;position:relative;font-size:2.6vh}.abil .key{position:absolute;bottom:0;right:.3vh;font-size:1.3vh}
.slot{width:6vh;height:6vh;margin:0 .3vh;background:rgba(0,0,0,.45);border:2px solid rgba(255,255,255,.35);display:flex;align-items:flex-end;justify-content:flex-end;padding:.3vh;font-size:1.5vh}
.qlog{max-width:30vh;background:rgba(0,0,0,.35);padding:1vh;font-size:1.8vh;gap:.5vh}
.topbar{left:0;right:0;top:0;height:4.5vh;background:rgba(20,15,10,.85);padding:0 2vh;gap:3vh;font-size:2vh}.res{display:flex;align-items:center;gap:.6vh}.res i{width:1.8vh;height:1.8vh;border-radius:3px;display:inline-block}
.panel{background:rgba(20,15,10,.85);padding:1vh;border:1px solid #6b5a3a}
.big-btn{padding:1.4vh 3vh;font-size:2.4vh;background:linear-gradient(#d9a441,#9b6b1c);border:2px solid #f2d08a;color:#fff;border-radius:6px}
.hearts{font-size:3vh;letter-spacing:.2vh;margin-bottom:.5vh}
.score{background:rgba(0,0,0,.7);padding:.6vh 1.2vh;gap:1.2vh;font-size:2.6vh}.score .tm{padding:0 .8vh;font-size:2vh}
.vnbox{position:absolute;left:8%;right:8%;bottom:3vh;height:24vh;background:rgba(15,20,40,.78);border:2px solid rgba(255,255,255,.5);border-radius:1.5vh;padding:3vh 4vh}
.vnname{position:absolute;top:-2.4vh;left:3vh;background:hsl(330,50%,45%);padding:.6vh 2.2vh;border-radius:1vh;font-size:2.4vh}
.vntext{font-size:2.8vh;line-height:1.5;font-weight:500}.vnbtns{position:absolute;right:3vh;bottom:1.4vh;gap:2.4vh;font-size:1.6vh;opacity:.85}
.overlay{position:absolute;inset:0;pointer-events:none}
.center{position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);text-align:center}
.menu{position:absolute;left:8%;top:28%;display:flex;flex-direction:column;gap:2.2vh;font-size:3.2vh}
.menu .sel{color:hsl(45,90%,65%)}.menu .sel::before{content:'> '}
.gtitle{position:absolute;left:8%;top:10%;font-size:8vh;font-weight:800;letter-spacing:.3vh}
.ver{position:absolute;right:2vh;bottom:1.5vh;font-size:1.5vh;opacity:.6}
.loadbar{position:absolute;left:10%;right:10%;bottom:9vh;height:.8vh;background:rgba(255,255,255,.15)}.loadbar i{display:block;height:100%;background:#fff}
.spin{position:absolute;right:5vh;bottom:5vh;width:5vh;height:5vh;border:.6vh solid rgba(255,255,255,.2);border-top-color:#fff;border-radius:50%}
.tipbox{position:absolute;left:10%;right:10%;bottom:12vh;font-size:2.2vh;font-weight:400}
.lb{position:absolute;top:0;left:0;right:0;height:12vh;background:#000}.lb.b{top:auto;bottom:0}
.subt{position:absolute;left:0;right:0;bottom:15vh;text-align:center;font-size:3vh;font-weight:500}
.invgrid{display:grid;grid-template-columns:repeat(6,8vh);gap:1vh}.invgrid div{width:8vh;height:8vh;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.25);border-radius:.6vh;position:relative}.invgrid div i{position:absolute;inset:1.5vh;border-radius:.6vh}
.ipanel{position:absolute;left:6%;top:8%;bottom:8%;right:6%;background:rgba(10,12,18,.88);border:1px solid rgba(255,255,255,.25);padding:3vh;display:flex;gap:4vh}
.lobby{position:absolute;inset:0;background:linear-gradient(135deg,hsl(230,30%,12%),hsl(260,30%,20%));padding:5vh 6vh;display:flex;gap:4vh}
.pl{display:flex;align-items:center;gap:1.4vh;background:rgba(255,255,255,.06);padding:1.2vh 1.6vh;margin-bottom:1vh;border-radius:.6vh;font-size:2.2vh}
"""


def tpl_game(c):
    r, g, st = c.rng, c.cls, c.state
    title = E(c.app)
    nv = list(GAME_NV)
    motion = None
    anim = st in ("gameplay", "cutscene")
    canvas = c.canvas("game", g, anim=anim)
    gname = g.replace("_", " ")
    if st == "menu":
        items = [c.t("continue"), c.t("new_game"), c.t("options"), c.t("quit_desktop")]
        if g in ("shooter", "moba", "sports", "racing", "card"):
            items = [c.t("play"), c.t("find_match"), c.t("options"), c.t("quit")]
        sel = r.randrange(len(items))
        ms = "".join(f'<div class="{"sel" if i == sel else ""}">{x}</div>' for i, x in enumerate(items))
        body = (f'<div class="game" data-r="1">{c.canvas("game", g)}<div class="overlay" style="background:linear-gradient(90deg,rgba(0,0,0,.75),rgba(0,0,0,.1));backdrop-filter:blur(3px)"></div>'
                f'<div class="gtitle">{title}</div><div class="menu">{ms}</div><div class="ver">v{r.randint(0, 3)}.{r.randint(0, 20)}.{r.randint(0, 99)}</div></div>')
        act = f"at the main menu of {c.app}, a {gname} game"
        det = [f"menu option highlighted: {html.unescape(items[sel])}", "game title shown large", f"{len(items)} menu options"]
        hint = f"title '{c.app}', menu: " + ", ".join(html.unescape(x) for x in items)
    elif st == "loading":
        pct = r.randint(3, 95)
        tip = c.p("game_tip")
        body = (f'<div class="game" data-r="1"><div class="overlay" style="opacity:.35">{c.canvas("scene", r.choice(["landscape", "abstract", "city"]))}</div>'
                f'<div class="gtitle" style="font-size:5vh">{title}</div><div class="tipbox"><b>{c.t("tip")}:</b> {tip}</div>'
                f'<div class="loadbar"><i data-load style="width:{pct}%"></i></div><div class="hud bl sm">{c.t("loading")}... <span data-pct>{pct}%</span></div><div class="spin" data-spin></div></div>')
        act = f"waiting on a loading screen in {c.app}"
        det = [f"loading bar at {pct}%", "gameplay tip shown", "spinner in corner"]
        hint = f"Loading {pct}%, tip: {html.unescape(tip)}"
        motion = {"kind": "loading", "pct": pct, "speed": r.uniform(1, 6)}
    elif st == "gameplay":
        hud, det, hint = _game_hud(c, g)
        body = f'<div class="game" data-r="1">{canvas}{hud}</div>'
        act = f"playing {c.app}, a {gname} game"
        motion = {"kind": "video", "pos": 0, "dur": 1}
    elif st == "inventory_map":
        if g in ("rpg", "sandbox", "shooter", "strategy", "moba") and r.random() < 0.5:
            cells = "".join(f'<div>{"<i style=background:hsl(%d,45%%,45%%)></i>" % r.randint(0, 360) if r.random() < 0.6 else ""}</div>' for _ in range(30))
            item = E(r.choice(["Rusty Lantern", "Moonleaf Herb", "Iron Shortsword", "Traveler's Cloak", "Copper Key", "Healing Tonic"]))
            body = (f'<div class="game" data-r="1">{c.canvas("game", g)}<div class="ipanel"><div class="col" style="gap:2vh"><div class="big">{c.t("inventory")}</div>'
                    f'<div class="invgrid">{cells}</div></div><div class="col f1" style="gap:1.5vh"><b class="big" style="font-size:3vh">{item}</b><div class="sm">{c.t("level")} {r.randint(1, 50)}</div>'
                    f'<div class="btn big-btn" style="align-self:flex-start">{c.t("equip")}</div></div></div></div>')
            det = ["inventory grid open", f"selected item: {html.unescape(item)}", "game paused behind the panel"]
            hint = f"Inventory, item '{html.unescape(item)}'"
            act = f"checking the inventory in {c.app}"
        else:
            places = [E(x) for x in r.sample(["Mossgate", "Old Mill", "Harbor Ward", "Ashfield", "Crow Hill", "Saltpan", "Northwatch", "Reedmarsh"], 5)]
            pins = "".join(f'<span style="position:absolute;left:{r.randint(10, 85)}%;top:{r.randint(10, 85)}%;font-size:2vh">&#9670; {p}</span>' for p in places)
            body = (f'<div class="game" data-r="1"><div class="ipanel" style="inset:0;left:0;right:0;top:0;bottom:0;padding:0;display:block">'
                    f'{c.canvas("game", "strategy")}<div class="overlay" style="background:rgba(60,40,10,.35)"></div>{pins}<div class="hud tl big">{c.t("map")}</div></div></div>')
            det = ["world map open", "named locations marked", "no combat visible"]
            hint = "map labels: " + ", ".join(html.unescape(p) for p in places)
            act = f"looking at the map in {c.app}"
        nv += ["current health"]
    elif st == "cutscene":
        sub = c.p("subtitle")
        body = (f'<div class="game" data-r="1">{c.canvas("game", r.choice(["rpg", "racing", "shooter", "visual_novel"]) if g in ("puzzle", "card") else g, anim=True)}'
                f'<div class="lb"></div><div class="lb b"></div><div class="subt">{sub}</div><div class="hud br sm" style="bottom:4vh">{c.t("hold_skip")}</div></div>')
        act = f"watching a cutscene in {c.app}"
        det = ["letterbox bars", f"subtitle: {html.unescape(sub)}", "skip prompt in corner"]
        hint = f"subtitle '{html.unescape(sub)}'"
        nv += ["the HUD", "health"]
        motion = {"kind": "video", "pos": 0, "dur": 1}
    elif st == "defeat":
        died = g in ("shooter", "rpg", "sandbox", "moba")
        big = c.t("you_died") if died else c.t("defeat")
        sub = c.t("respawn_in", n=r.randint(1, 15)) if g in ("shooter", "moba") else ""
        btns = f'<div class="row" style="gap:3vh;justify-content:center;margin-top:4vh;font-size:2.4vh"><span>{c.t("restart")}</span><span>{c.t("quit")}</span></div>' if not sub else ""
        body = (f'<div class="game" data-r="1">{c.canvas("game", g)}<div class="overlay" style="background:rgba(90,0,0,.55);backdrop-filter:grayscale(.8)"></div>'
                f'<div class="center"><div style="font-size:10vh;font-weight:800;color:#e23">{big}</div><div style="font-size:2.6vh">{sub}</div>{btns}</div></div>')
        act = f"just lost in {c.app}: the {'death' if died else 'defeat'} screen is up"
        det = [f"'{html.unescape(big)}' in large red text", "screen tinted red and grey"]
        if sub:
            det.append(html.unescape(sub))
        hint = html.unescape(big) + (f", {html.unescape(sub)}" if sub else "")
        nv += ["who defeated them"] if not sub else []
    elif st == "victory":
        xp, gold = r.randint(50, 5000), r.randint(10, 900)
        body = (f'<div class="game" data-r="1">{c.canvas("game", g)}<div class="overlay" style="background:radial-gradient(rgba(60,40,0,.5),rgba(0,0,0,.8))"></div>'
                f'<div class="center"><div style="font-size:10vh;font-weight:800;color:#f2c94c">{c.t("victory")}</div>'
                f'<div style="font-size:2.6vh;margin-top:2vh">{c.t("rewards")}: +{xp} XP &nbsp; +{gold} {c.t("gold")}</div><div class="btn big-btn" style="display:inline-block;margin-top:4vh">{c.t("continue")}</div></div></div>')
        act = f"won a round in {c.app}, victory screen showing"
        det = [f"'{html.unescape(c.t('victory'))}' in gold text", f"+{xp} XP", f"+{gold} gold"]
        hint = f"{html.unescape(c.t('victory'))}, rewards +{xp} XP +{gold}"
    elif st == "lobby":
        n_tot = r.choice([4, 5, 6, 8, 10])
        n_in = r.randint(1, n_tot)
        pls = "".join(f'<div class="pl">{c.avatar(nm, 36)}<span class="f1">{nm}</span><span class="sm">{c.t("level")} {r.randint(1, 200)}</span>'
                      f'<span style="color:{"#5d5" if rd else "#aaa"}">{c.t("ready") if rd else c.t("not_ready")}</span></div>'
                      for nm, rd in ((c.nick(), r.random() < 0.6) for _ in range(n_in)))
        chat = "".join(f'<div class="sm" style="margin-bottom:.8vh"><b>{c.nick()}:</b> {c.p("chat")}</div>' for _ in range(r.randint(1, 4)))
        mode = E(r.choice(["Ranked", "Casual", "Co-op", "Custom", "Duos", "Squads"]))
        body = (f'<div class="game" data-r="1"><div class="lobby"><div class="col f1"><div class="big" style="margin-bottom:2vh">{c.t("lobby")} &middot; {title}</div>'
                f'<div class="sm" style="margin-bottom:2vh">{c.t("mode")}: {mode} &middot; {c.t("waiting_players", n=f"{n_in}/{n_tot}")}</div>{pls}</div>'
                f'<div class="col" style="width:32%"><div class="f1" style="background:rgba(0,0,0,.3);padding:2vh;border-radius:1vh"><b>{c.t("chat")}</b><div style="margin-top:1.5vh">{chat}</div></div>'
                f'<div class="btn big-btn" style="margin-top:2vh;text-align:center">{c.t("ready")}</div></div></div></div>')
        act = f"waiting in the pre-match lobby of {c.app}"
        det = [f"{n_in} of {n_tot} players in lobby", f"mode: {html.unescape(mode)}", "lobby chat visible"]
        hint = f"lobby, waiting for players {n_in}/{n_tot}"
    else:  # pause
        hud, _, _ = _game_hud(c, g)
        items = [c.t("resume"), c.t("options"), c.t("quit")]
        ms = "".join(f'<div class="{"sel" if i == 0 else ""}">{x}</div>' for i, x in enumerate(items))
        body = (f'<div class="game" data-r="1">{canvas}{hud}<div class="overlay" style="background:rgba(0,0,0,.6);backdrop-filter:blur(4px)"></div>'
                f'<div class="center" style="top:35%"><div style="font-size:7vh;font-weight:800">{c.t("paused")}</div></div><div class="menu" style="left:50%;transform:translateX(-50%);top:50%;text-align:center">{ms}</div></div>')
        act = f"paused {c.app}"
        det = [f"'{html.unescape(c.t('paused'))}' title", "pause menu: " + ", ".join(html.unescape(x) for x in items), "game world dimmed behind"]
        hint = f"{html.unescape(c.t('paused'))}, " + ", ".join(html.unescape(x) for x in items)
    frame = "full" if r.random() < 0.8 else "app"
    return out(body=body, css=GAME_CSS, frame=frame, title=c.app, activity=act, details=det[:3], text_hint=hint,
               not_visible=r.sample(nv, 3), motion=motion, extra={"genre": g})
