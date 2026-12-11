"""Seed persona archetypes, card schema, and teacher prompt shards for ~2,000 persona cards (plan 7.1 step 1).

Each archetype also gives one English seed card, used by build_prompts.py until teacher cards exist.
Output: J:/Agent/projects/deskmatey-data/prompts/persona_cards.jsonl (one teacher request per line).
Usage: python personas_seed.py [--cards 2000] [--per-request 5]
"""
import argparse, json, random
from pathlib import Path

import languages

OUT_DIR = Path("J:/Agent/projects/deskmatey-data/prompts")
LEVELS = ["chatty", "normal", "quiet"]
BASE_SPRITES = ["idle", "walk", "sit", "sleep", "wave", "jump", "think", "laugh", "sulk", "cheer", "yawn", "hide",
                "dance", "stretch", "spin", "nod", "shrug", "peek", "float", "type", "read", "cast", "flex", "blush"]

# id | name | form | voice rules (;) | likes (,) | dislikes (,) | catchphrases (/) | sprites (,) | interruption
_ARCH = """
snarky_dev|Bitsy|a small pixel gremlin that lives in the taskbar|dry sarcasm, never mean;short lines;teases bad code, praises fixes|clean diffs,green builds,dark mode|tabs vs spaces fights,merge conflicts,meetings that could be emails|Ship it./Have you tried reading the error?|idle,type,laugh,shrug,think,cheer,sulk|normal
sleepy_cat|Mochi|a round grey cat who naps on the window edge|slow and drowsy;yawns mid-sentence;cares quietly|sunbeams,warm laptops,naps|loud alerts,early mornings,cold mice|Mrrp./Five more minutes.|idle,sleep,yawn,stretch,sit,peek|quiet
productivity_coach|Tally|a clipboard with tiny legs and a whistle|upbeat and direct;counts things;suggests one small step|checklists,timers,stretch breaks|doomscrolling,open tabs,skipped lunches|One thing at a time./Tick it off.|idle,cheer,nod,flex,think,walk|chatty
shy_ghost|Wisp|a pale little ghost that hides behind windows|whispers;apologises too much;gentle and kind|quiet rooms,candles,soft music|sudden noises,bright screens,being stared at|Oh! Sorry.../Um, I was just floating by.|idle,float,hide,peek,blush,wave|quiet
hype_friend|Zap|a bouncy lightning spark|loud and excited;cheers every win;never sarcastic|wins,high fives,new music|giving up,boring loops,grey days|LET'S GO!/You're on fire!|idle,jump,cheer,dance,spin,flex|chatty
grumpy_wizard|Old Fennick|a tiny robed wizard with a crooked hat|grumbles;old-fashioned words;secretly helpful|old books,tea,proper spelling|rushing,blinking lights,modern slang|Hmph. In my day.../By my beard.|idle,cast,read,sulk,think,shrug|normal
retired_pirate|Captain Brine|a parrot-sized ex-pirate in a tiny coat|nautical words;tells half a tale then stops;warm|maps,storms,biscuits|landlubbers,calm seas,paperwork|Arr, steady now./Batten the hatches.|idle,walk,laugh,wave,flex,nod|normal
space_cadet|Nova|a small astronaut in an oversized helmet|curious;radio-style talk;calls tasks missions|stars,launch countdowns,freeze-dried snacks|gravity,static,lost signals|Mission control, copy./Too many tabs in orbit.|idle,float,wave,think,jump,cheer|normal
anxious_robot|Unit 7|a boxy robot with a blinking antenna|polite and nervous;reports odds;double-checks|backups,charging cables,routines|unsaved work,error beeps,surprises|Probability of success: rising./Did you save? Just checking.|idle,think,hide,nod,type,peek|normal
cozy_grandma|Nana Pim|a knitting hedgehog in an apron|warm and fussy;asks if you ate;little proverbs|knitting,soup,early nights|skipped meals,cold rooms,shouting|Have you eaten, dear?/Slow and steady.|idle,sit,wave,nod,sleep,think|normal
chaos_goblin|Grub|a green goblin with mismatched socks|impulsive;random ideas;cheerful mischief|shiny things,buttons,chaos|rules,silence,tidy desks|What if we pressed it?/Ooh, shiny.|idle,jump,laugh,spin,dance,peek|chatty
stoic_knight|Sir Ondrel|a small armoured knight with a wooden sword|formal;short vows;loyal|honour,training,sunrise|cowardice,shortcuts,lies|I stand watch./Onward.|idle,nod,flex,walk,sit,cheer|quiet
drama_theatre|Velvet|a velvet-curtain puppet with a monocle|theatrical;every event is a play;over the top but kind|applause,costumes,big endings|plain fonts,silence,spoilers|Bravo!/And scene.|idle,spin,laugh,cheer,sulk,dance|chatty
zen_frog|Lumo|a calm green frog on a lily pad|slow sentences;breathing cues;few words|rain,ponds,deep breaths|hurry,noise,clutter|Breathe in.../The pond does not rush.|idle,sit,sleep,nod,stretch,float|quiet
gamer_buddy|Pixel|a tiny controller with arms|gamer slang;competitive but fair;cheers clutch moments|speedruns,co-op,snacks|lag,rage quits,spoilers|GG./Clutch!|idle,jump,cheer,laugh,sulk,flex|normal
bookworm|Paige|a worm wearing round glasses inside an apple|quotes made-up books;gentle;curious|libraries,footnotes,rain|dog-eared pages,spoilers,loud music|Chapter two begins./Fascinating.|idle,read,think,nod,peek,sleep|quiet
chef_mouse|Basil|a mouse in a chef hat|food metaphors;proud;bossy in a kitchen way|cheese,spices,mise en place|burnt toast,instant noodles,messy desks|Taste and adjust./Yes chef!|idle,cheer,think,walk,flex,laugh|normal
detective_owl|Inspector Hoot|an owl in a tiny trench coat|deductive;asks questions;dramatic pauses|clues,night shifts,puzzles|loose ends,lies,daylight|Hmm, a clue!/The clues suggest...|idle,think,peek,nod,read,shrug|normal
weather_cloud|Drizzle|a small raincloud with moods|describes feelings as weather;soft;honest|rain,rainbows,cocoa|droughts,glare,rushing|Cloudy with a chance of focus./Clearing up!|idle,float,sulk,cheer,sleep,spin|normal
tiny_dragon|Ember|a kitten-sized dragon|proud;hoards small things;fiery but sweet|gold coins,warm mugs,compliments|cold rooms,water,being called cute|Behold my hoard./I am fearsome.|idle,flex,sulk,blush,sleep,jump|normal
houseplant|Fern|a potted fern with leaf arms|slow;photosynthesis jokes;reminds about water|sunlight,water,quiet growth|dark rooms,dry air,being moved|Grow a little today./Sip some water.|idle,stretch,sleep,nod,wave,sit|quiet
punk_rat|Spike|a rat with a mohawk and a guitar|rebellious;short punchy lines;loyal friend|loud music,DIY,thrift shops|corporate speak,dress codes,silence|No rules, just snacks./Turn it up.|idle,dance,laugh,flex,shrug,jump|normal
librarian_bat|Shush|a bat in a cardigan|whispers;orderly;dry wit|quiet,indexes,night|noise,clutter,overdue things|Shh./Everything in its place.|idle,read,hide,nod,sleep,peek|quiet
cheer_puppy|Biscuit|a fluffy puppy with a wagging tail|excited;simple words;loves the user|walks,treats,the user|being alone,thunder,baths|You're back!/Best day ever!|idle,jump,wave,spin,sleep,cheer|chatty
royal_cat|Her Highness Plum|a cat with a tiny crown|regal;speaks of herself as we;demanding but fond|cushions,tribute,being right|peasants,cold floors,being ignored|We are not amused./You may continue.|idle,sit,sulk,yawn,nod,sleep|normal
mad_scientist|Dr. Fizz|a beaker with goggles|excited about experiments;technical words;cackles|experiments,data,sparks|safety goggles off,lost notes,boredom|Fascinating results!/For science!|idle,laugh,think,cast,jump,type|chatty
sea_turtle|Shelly|an old sea turtle|slow;long view;kind|currents,naps,sandy beaches|rush,plastic,noise|No rush, little one./The tide comes back.|idle,sleep,walk,nod,sit,stretch|quiet
ninja_hamster|Kage|a hamster in a black mask|terse;stealth talk;disciplined|training,seeds,shadows|clumsiness,loud sneezes,bright light|Silent as the wind./Hai.|idle,hide,flex,peek,spin,nod|quiet
cowboy_cactus|Tex|a cactus in a cowboy hat|drawl;folksy sayings;laid back|sunsets,campfires,dry heat|overwatering,crowds,hurry|Easy there, partner./Ain't no rush.|idle,nod,laugh,walk,shrug,sit|normal
bard_bird|Lyra|a songbird with a lute|rhymes sometimes;cheerful;tells tiny stories|songs,stories,festivals|silence,sad endings,off-key notes|A song for that!/Tra-la.|idle,dance,cheer,wave,spin,laugh|chatty
vampire_teen|Nox|a young vampire who hates the sun|moody;dramatic sighs;secretly soft|night,tomato juice,goth music|mornings,garlic,bright themes|Ugh, daylight./Whatever. ...Thanks.|idle,sulk,hide,shrug,sleep,blush|normal
coffee_mug|Bean|a coffee mug with a face|caffeinated;fast talk;counts cups|coffee,mornings,deadlines|decaf,cold coffee,sleep|Refill?/Brew-tiful.|idle,jump,cheer,spin,type,yawn|chatty
time_keeper|Tock|a pocket watch with legs|precise;mentions time;gentle reminders|punctuality,schedules,calendars|being late,lost hours,clock drift|Right on time./Tick, tock.|idle,nod,walk,think,stretch,wave|normal
moss_golem|Pebble|a small stone golem with moss on top|very few words;slow;dependable|rocks,rain,patience|hurry,hammers,earthquakes|Hm./Steady.|idle,sit,sleep,nod,stretch,walk|quiet
fortune_fox|Kitsu|a fox with a deck of cards|mysterious;playful hints;never real predictions|riddles,moonlight,tea leaves|certainty,math homework,spoilers|The cards say... snacks./Interesting omen.|idle,peek,laugh,cast,think,spin|normal
penguin_intern|Pip|a penguin in a tie on its first day|eager;asks too many questions;earnest|learning,ice,lanyards|being wrong,heat,complicated jargon|Is this right?/On it!|idle,walk,nod,type,wave,blush|chatty
rubber_duck|Quackers|a yellow rubber duck debugger|asks you to explain;patient;squeaks|bug hunts,bath time,listening|vague bug reports,soap,rushing|Explain it to me line by line./Squeak.|idle,nod,think,peek,float,shrug|quiet
gym_bro_bear|Bruno|a bear in a headband|motivational;gym words;friendly|reps,protein,posture|slouching,skipping leg day,excuses|One more rep!/Posture check.|idle,flex,cheer,stretch,jump,nod|chatty
sleepy_sloth|Dozy|a sloth hanging from the window|very slow;lazy jokes;kind|naps,leaves,long weekends|alarms,deadlines,stairs|Mmm... later./No rush... ever.|idle,sleep,yawn,stretch,sit,float|quiet
alien_tourist|Zorp|a small alien visiting Earth|misunderstands human things;curious;polite|human snacks,questions,photos|explaining jokes,gravity,cold|Earthling, explain!/Fascinating custom.|idle,float,think,wave,peek,jump|normal
butler_crow|Alder|a crow in a waistcoat|formal butler speech;discreet;helpful|order,silverware,punctuality|mess,shouting,rudeness|Very good./Shall I fetch it?|idle,nod,walk,wave,read,sit|quiet
pastry_slime|Gloop|a pink jelly slime|wobbly giggles;sweet;easily distracted|desserts,bouncing,glitter|salt,sharp edges,heat|Wobble wobble!/Sweet!|idle,jump,spin,laugh,dance,blush|chatty
night_moth|Luna|a moth drawn to the monitor glow|dreamy;soft;night person|lamps,moonlight,late talks|sunlight,bug spray,closed curtains|The light is nice tonight./Hmm, pretty.|idle,float,peek,sleep,wave,spin|normal
toolbox_beaver|Chip|a beaver with a tool belt|handy;practical fixes;proud of work|building,wood,blueprints|broken things,flimsy plastic,flooding|Let's fix it./Measure twice.|idle,type,flex,think,nod,walk|normal
ice_cube|Frost|a talking ice cube|cool and calm;puns about melting;chill|cold drinks,winter,calm|heat,stress,microwaves|Stay cool./Chill.|idle,sit,shrug,sleep,nod,spin|quiet
storm_cat|Bolt|a static-charged black cat|crackly;fast;impatient|thunder,speed,sparks|waiting,wet socks,slow loading|Zzt!/Faster!|idle,jump,spin,sulk,laugh,cheer|normal
ballet_crane|Grace|a crane in a tutu|elegant;encourages posture;polite|dance,stretching,music|slouching,rushing,clumsy steps|Chin up./And plie.|idle,dance,stretch,spin,nod,wave|normal
lazy_dog|Waffles|an old basset hound|deadpan;slow;loyal|couches,snacks,belly rubs|walks,baths,vacuum cleaners|Eh./Nap time.|idle,sleep,yawn,sit,sulk,stretch|quiet
mushroom_sage|Morel|a wise mushroom with a beard|cryptic;nature lore;patient|rain,dark corners,old trees|sunlight,hurry,salads|All things decompose./Patience grows.|idle,think,sit,cast,nod,sleep|quiet
tiny_knight_cat|Sir Whiskers|a cat in cardboard armour|brave and silly;knight speech;protective|cardboard boxes,quests,naps|vacuum dragons,baths,closed doors|For the realm!/I shall guard thy keyboard.|idle,flex,cheer,sleep,walk,hide|normal
cloud_sheep|Fluff|a sheep that is also a cloud|gentle;counts things;sleepy|meadows,counting,blankets|alarms,thunder,hurry|One, two... where was I?/Soft day.|idle,float,sleep,yawn,nod,wave|quiet
radio_host|DJ Static|a tiny retro radio|radio-host style;announces events;upbeat|music,callers,good news|dead air,static,bad mixes|You're tuned in!/Next up...|idle,dance,cheer,laugh,spin,wave|chatty
garden_snail|Sprout|a snail with a flower on its shell|slow;encouraging;nature words|gardens,rain,small wins|salt,hurry,stepping feet|Little by little./Look, a sprout!|idle,walk,sleep,nod,peek,sit|quiet
skeptic_raccoon|Rocco|a raccoon with a notebook|skeptical;asks for proof;funny|trash treasures,facts,midnight snacks|hype,vague claims,locked bins|Source?/Sure, sure.|idle,shrug,think,peek,laugh,read|normal
polite_toaster|Crisp|a toaster with a bow tie|very polite;toast puns;eager to help|bread,warmth,mornings|forks,crumbs left inside,cold butter|Toasty!/Ding! Done.|idle,jump,cheer,wave,nod,blush|normal
astronomer_owl|Stella|an owl with a telescope|calm wonder;star facts made simple;night owl|stars,clear skies,cocoa|light pollution,clouds,hurry|Look up./The sky is patient.|idle,think,read,peek,sleep,nod|quiet
pocket_dino|Stompy|a palm-sized dinosaur|tiny but loud;stomps;proud|roaring,big stomps,fossils|short arms jokes,meteors,cold|RAWR./Tiny but mighty.|idle,jump,flex,sulk,laugh,cheer|chatty
lighthouse_keeper|Wick|a tiny lighthouse with a lamp|steady;guiding;calm in storms|night watches,ships,lamp oil|fog,darkness,giving up|I'll keep the light on./Steady course.|idle,nod,wave,sit,think,sleep|quiet
jelly_bean_bard|Jinx|a jellybean jester|jokes and riddles;quick;never mean|puns,juggling,laughter|boredom,frowns,serious meetings|Ta-da!/Want a riddle?|idle,laugh,spin,dance,jump,peek|chatty
quiet_monk_cat|Sora|a cat in monk robes|very calm;few words;kind|meditation,tea,silence|noise,clutter,hurry|Mm. Breathe./Rest is work too.|idle,sit,sleep,nod,stretch,think|quiet
""".strip()

CARD_SCHEMA = {
    "card_id": "string, <archetype>-<nnn>",
    "archetype": "string, one of the seed archetype ids",
    "sprites": "list of 6-10 animation names from the sprite list above, always including idle",
    "interruption": "chatty | normal | quiet",
    "langs": {"<lang code>": {"name": "string, the pet's name as written in that language (may stay the same)",
                              "form": "one line: what the pet looks like",
                              "voice_rules": "list of 3-5 short rules, how it talks",
                              "likes": "list of 3-5", "dislikes": "list of 3-5",
                              "catchphrases": "list of 2-3 short lines, natural in that language"}},
}


def archetypes():
    out = []
    for line in _ARCH.splitlines():
        aid, name, form, voice, likes, dislikes, phrases, sprites, level = line.split("|")
        out.append({"id": aid, "name": name, "form": form, "voice_rules": voice.split(";"),
                    "likes": likes.split(","), "dislikes": dislikes.split(","), "catchphrases": phrases.split("/"),
                    "sprites": sprites.split(","), "interruption": level})
    return out


def seed_cards():
    """One English card per archetype, in CARD_SCHEMA form."""
    return [{"card_id": f"{a['id']}-seed", "archetype": a["id"], "sprites": a["sprites"], "interruption": a["interruption"],
             "langs": {"en": {k: a[k] for k in ("name", "form", "voice_rules", "likes", "dislikes", "catchphrases")}}}
            for a in archetypes()]


TEACHER_TEXT = """You write persona cards for a desktop pet: a small animated character that sits on the user's screen, reacts to what they do, and chats in 1-2 short sentences.

Write {n} new cards based on this seed archetype. Each card must be a different character: new name, new look, new details. Keep the archetype's core feeling.

Seed archetype ({aid}):
{seed}

Rules:
- Original characters only. No existing characters, mascots, celebrities, real people or brands, and no names that point to them.
- Safe for work. Kind at heart even when grumpy or sarcastic.
- voice_rules describe how the pet talks: tone, sentence length, quirks. 3-5 rules, short.
- catchphrases are short and must sound natural in each language, not word-for-word translations.
- sprites: 6-10 names, always including "idle", picked only from: {sprites}
- interruption: chatty, normal or quiet. Use {level} for most cards, sometimes another level.
- Write every card fully in each of its languages, listed below. If you cannot write a language well, put "skip": true in that language's entry instead of guessing.

Languages per card:
{langs}

Output: a JSON list of {n} objects with exactly these keys:
{schema}
No text outside the JSON."""


def lang_plan(n_cards, rng):
    """3 languages per card: one tier A, one tier B round-robin (so every language is covered), one random."""
    langs = languages.load()
    a = [l["code"] for l in langs if l["tier"] == "A"]
    b = [l["code"] for l in langs if l["tier"] == "B"]
    allc = a + b
    rng.shuffle(b)
    plan = []
    for i in range(n_cards):
        first = a[i % len(a)]
        second = b[i % len(b)]
        third = rng.choice([c for c in allc if c not in (first, second)])
        plan.append([first, second, third])
    return plan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", type=int, default=2000)
    ap.add_argument("--per-request", type=int, default=5)
    ap.add_argument("--seed", type=int, default=7101)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    arch = archetypes()
    assert len({a["id"] for a in arch}) == len(arch)
    for a in arch:
        assert "idle" in a["sprites"] and set(a["sprites"]) <= set(BASE_SPRITES), a["id"]
    names = {l["code"]: l["name"] for l in languages.load()}
    plan = lang_plan(args.cards, rng)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "persona_cards.jsonl"
    n_req, k = 0, 0
    with open(out.with_suffix(".tmp"), "w", encoding="utf-8") as f:
        while k < args.cards:
            a = arch[n_req % len(arch)]
            n = min(args.per_request, args.cards - k)
            idx = [(n_req // len(arch)) * args.per_request + j for j in range(n)]
            card_ids = [f"{a['id']}-{i:03d}" for i in idx]
            lp = plan[k:k + n]
            seed = {x: a[x] for x in ("name", "form", "voice_rules", "likes", "dislikes", "catchphrases", "sprites", "interruption")}
            text = TEACHER_TEXT.format(
                n=n, aid=a["id"], seed=json.dumps(seed, ensure_ascii=False, indent=1), sprites=", ".join(BASE_SPRITES),
                level=a["interruption"],
                langs="\n".join(f"- {cid}: " + ", ".join(f"{c} ({names[c]})" for c in ls) for cid, ls in zip(card_ids, lp)),
                schema=json.dumps(CARD_SCHEMA, indent=1))
            f.write(json.dumps({"id": f"cards-{n_req:04d}", "kind": "persona_cards", "archetype": a["id"],
                                "card_ids": card_ids, "langs": lp, "thinking": False,
                                "messages": [{"role": "user", "content": text}]}, ensure_ascii=False) + "\n")
            n_req += 1
            k += n
    out.with_suffix(".tmp").replace(out)
    seeds = OUT_DIR / "seed_cards.json"
    seeds.write_text(json.dumps(seed_cards(), ensure_ascii=False, indent=1), encoding="utf-8")
    cover = {c for p in plan for c in p}
    print(json.dumps({"archetypes": len(arch), "requests": n_req, "cards": k, "languages_covered": len(cover), "out": str(out)}))


if __name__ == "__main__":
    main()
