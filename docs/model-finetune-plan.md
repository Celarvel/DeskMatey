# DeskMatey model fine-tune plan (version 1)

Written 2026-12-11. Status: **plan, nothing trained yet**. Every decision lives in section 2; everything still open is in section 13. Labels: **[verified]** has a source in section 14, **[design]** is reasoning that was not measured, **[unconfirmed]** is a claim nobody has checked yet.

## Contents
1. What we are building
2. Decision log
3. Models
4. Split of work between DeskMatey and BetterRecall
5. Output contract (tools and actions)
6. Languages
7. Synthetic dataset
8. Distillation and fine-tuning (8.1 JEPA research track, 8.2 multi-token prediction, 8.3 on-policy distillation, 8.4 quantization-aware training, 8.5 persona vectors)
9. Export and runtime
10. Gates
11. Compute and budget
12. Phases
13. Open questions
14. Sources

## 1. What we are building

DeskMatey is a Celarvel desktop pet: an animated character on the Windows desktop that chats, reacts to what the user is doing and roleplays a persona the user picks. The model is the pet's fast "System-1" brain. It runs locally, always on, in under 1 GB of RAM. It handles:

- personality and roleplay, in short replies of 1-2 sentences;
- reactions to desktop events (window switches, idle gaps, failed builds, late nights);
- deciding when **not** to talk;
- pet actions (animation, mood);
- desktop glances of its own: a text snapshot of what is happening on the desktop (foreground app, window titles, idle time), with no image;
- calls to BetterRecall over its IPC pipe to search past activity, read its redacted text and look at its images.
- recognising what is on a screen image: games and their state, code and errors, video, scrolling feeds, chat apps, work apps (section 7.3).

It does not do OCR, PII redaction, NSFW filtering or long-term memory itself, and it sees no image that did not come through BetterRecall (section 4).

## 2. Decision log

| When | Decision |
|---|---|
| 2026-12-11 | New repo `Celarvel/DeskMatey`, separate from BetterRecall and the Celarvel site; made public the same day |
| 2026-12-11 | Repo licence AGPL-3.0 (`LICENSE`). The base models stay Apache 2.0 |
| 2026-12-11 | Teacher **Qwen4-35B-A3B**, student **Qwen3.5-0.8B** |
| 2026-12-11 | The student keeps vision; vision is part of the fine-tune, not an afterthought |
| 2026-12-11 | Fine-tune targets: roleplay and desktop-pet behaviour |
| 2026-12-11 | Many languages, not only English and Vietnamese (section 6) |
| 2026-12-11 (from the brief) | bf16 LoRA or full fine-tune with Unsloth; no 4-bit QLoRA on Qwen3.5 |
| 2026-12-11 (from the brief) | Response-only loss masking |
| 2026-12-11 (from the brief) | Thinking off by default; GGUF Q4_K_M and Q4_0 export; quantized KV cache; append-only prompt layout |
| 2026-12-11 [design] | Tool calls use Qwen's own chat-template tool format, so llama.cpp's tool parser reads them without custom code |
| 2026-12-11 | DeskMatey talks to BetterRecall over its public IPC pipe, not MCP (section 4) |
| 2026-12-11 | The pet takes its own desktop glances, as text only: no screenshot, mostly desktop actions (answers Q3) |
| 2026-12-11 | Images reach the model only through BetterRecall (`thumb` of a stored capture). The earlier "user drops an image on the pet" input is out of scope |
| 2026-12-11 | Compute: Google Colab RTX PRO 6000 (96 GB), US$10 per 100 CU, 13 CU per hour; teacher generation and training both run there (section 11) |
| 2026-12-11 | Overlap the work: the teacher, the judge and early student runs share one runtime; final runs train side by side (section 11) |
| 2026-12-11 | Add a screen-understanding stage (stage V): the model must recognise games, code, video, scrolling feeds, chat apps and the rest on a thumbnail (section 7.3) |
| 2026-12-11 | Own captures of games, Discord and video sites in a clean test account are approved for training; never published (answers Q7) |
| 2026-12-11 | Thumbnail widths 448 (low) and 896 (high). Small text is read by BetterRecall's OCR and passed to the model as text next to the image (answers Q8) |
| 2026-12-11 | Train on every language Qwen3.5 supports, where the teacher's output passes the quality check (answers Q1, section 6) |
| 2026-12-11 | Model name decided later (Q2) |
| 2026-12-11 | Weights licence: AGPL-3.0 or Apache 2.0 like Qwen, picked at publish time (Q4) |
| 2026-12-11 | Runtime gates run on the Optiplex: i5-7500, HD 630, no NPU (answers Q5) |
| 2026-12-11 | Budget cap 600 CU, US$60 (answers Q6) |
| 2026-12-11 | Budget cap raised to 800 CU, US$80, to fit the added techniques (sections 8.1-8.5) with headroom |
| 2026-12-11 | Add a JEPA research track: our own experiments on an embedding-prediction loss next to the token loss, starting with stage V. It ships only if it beats the plain run on the gates (section 8.1) |
| 2026-12-11 | Keep and train Qwen3.5's built-in multi-token prediction (MTP) head, and use it for speculative decoding in llama.cpp (section 8.2) |
| 2026-12-11 | Add on-policy distillation as stage D: the student writes, the teacher scores each token (section 8.3) |
| 2026-12-11 | Quantization-aware training for the Q4_0 export (section 8.4) |
| 2026-12-11 | Persona vectors: a drift gate, and `set_mood` driving runtime control vectors if they survive quantization (section 8.5) |
| 2026-12-11 | Runtime caches the vision encoder output per BetterRecall capture and prunes visual tokens of older images (section 9) |

## 3. Models

| Role | Model | Licence | Notes |
|---|---|---|---|
| Student | `Qwen/Qwen3.5-0.8B` | Apache 2.0 | Causal LM with a vision encoder; hybrid Gated DeltaNet and attention layers; 201 languages [verified] |
| Teacher | `Qwen/Qwen4-35B-A3B` (and `-FP8`) | Apache 2.0 | MoE, 3B active; text, image and video input; 1M-token context; thinking modes off/low/high/xhigh [verified] |

- **Published name:** decided later (Q2); the model card names the base ("a fine-tune of Qwen/Qwen3.5-0.8B, distilled from Qwen4-35B-A3B"). Upload only after the user approves the gate results, the same rule as BetterRecall.
- **Tokenizer [unconfirmed]:** whether Qwen4 and Qwen3.5 share one vocabulary is not checked. Phase 0 checks it. Same vocabulary allows logit distillation (section 8, stage B); different vocabulary means sequence-level distillation only.
- **MTP head [verified]:** Qwen3.5-0.8B ships one multi-token prediction layer (`mtp_num_hidden_layers: 1`) that drafts the token after next; it shares the embeddings and output head (section 8.2).
- **Only the hybrid layers' attention layers grow a KV cache.** The Gated DeltaNet layers keep a fixed-size state, so a 32-64K context costs less than in a pure-attention model [design, measure in phase 4].

## 4. Split of work between DeskMatey and BetterRecall

```mermaid
flowchart LR
  Hooks[Desktop hooks: windows, idle, input rate, media] --> App[DeskMatey app]
  User[User chat] --> App
  App -- prompt, image only from BetterRecall --> Model[DeskMatey 0.8B in llama.cpp]
  Model -- say / set_animation / set_mood / stay_silent --> App
  Model -- glance_desktop --> App
  Model -- search_memory / open_memory / view_memory --> App
  App -- one request per line --> BR[BetterRecall agent, public IPC pipe]
  BR -- redacted text, WebP thumbnail --> App
```

**Desktop glances (own, text only).** `glance_desktop` returns a short text snapshot the app builds from its own Windows hooks: foreground app and window title, the last few window switches, idle seconds, typing and mouse rate, whether media is playing, local time. No screenshot is taken. Titles stay in RAM and are never logged [design].

**BetterRecall public pipe** [verified: BetterRecall architecture doc, section 2.2]:
- Pipe `<ipc.pipeName>.<user SID>`, base name `BetterRecall` by default. **Off by default**: the user turns on `ipc.enabled` (Settings > IPC and MCP > Allow scripts). `ipc.allowClients` can restrict it to the DeskMatey executable.
- Line protocol: one UTF-8 request per line, at most 4096 bytes; reply `{"ok":true,"data":...}` or `{"ok":false,"error":"..."}`.
- The client checks the server the way BetterRecall's own CLI does: the server image is the BetterRecall agent in its install folder, in the same session, started before the connect. BetterRecall's `br-core` `PipeClient` does this and is AGPL like DeskMatey, so reusing it is an option for phase 5.
- Data verbs answer `Store is locked.` while BetterRecall is locked. The app turns that into a `locked` tool result, and the model learns to say so in one line or stay silent.

| Model tool | Pipe verb | BetterRecall setting | Returns |
|---|---|---|---|
| `search_memory` | `search <json>` | `ipc.enabled` | hits with ids, times, apps (redacted) |
| `open_memory` | `get <id>` | `ipc.enabled` | redacted OCR text or transcript of one capture |
| `view_memory` | `thumb <id> [w]` | `ipc.allowThumbnails` | WebP, 64-1280 px wide (default 320); the image goes to the model next turn |

App-side only, never a model tool: `ping` and `version` at connect, `status` for lock and pause state, optionally `subscribe captures` as a second event feed.

- Captures are OCR-read and redacted before BetterRecall stores them, so thumbnails come with on-screen PII already blanked [verified: BetterRecall System Capabilities, keyframe OCR and redaction].
- **Without BetterRecall** (not installed, IPC off, or thumbnails off) the pet still works: desktop glances and chat run as normal, and memory tools return `unavailable`. The model learns all three results.

## 5. Output contract (tools and actions)

Each model turn is zero or one line of speech plus zero or more tool calls, or exactly one `stay_silent` call.

| Tool | Arguments | Meaning |
|---|---|---|
| `say` | `text` | Speech bubble. 1-2 sentences, user's language |
| `set_animation` | `name` (enum from the character's sprite sheet) | Play an animation |
| `set_mood` | `mood` (enum), `intensity` 0-1 | Change persistent mood |
| `stay_silent` | `reason` (enum: busy, focused, repeat, nothing_new, late_spam) | Do nothing this turn |
| `glance_desktop` | none | Text snapshot of the desktop right now (section 4) |
| `search_memory` | `query`, optional `period` | Search past activity in BetterRecall; hits arrive as a tool message |
| `open_memory` | `id` | Redacted text of one hit |
| `view_memory` | `id`, `detail` (low, high) | Thumbnail of one hit; the image arrives next turn |
| `view_latest` | `frames` (1-4), `detail` (low, high) | The newest captures, oldest first: what is on screen now, and whether it is changing (scrolling, video) |

`detail` picks the `thumb` width: 448 px (low) for "what kind of screen is this", 896 px (high) for layout and larger text. With every image the app also attaches that capture's redacted OCR text from `get`, so the model reads small text (code, chat, errors) from the text, not from the pixels (section 7.3). The app knows the newest capture ids from `subscribe captures` on the public pipe [unconfirmed: payload checked in phase 5].

Tool results can also be `unavailable` (no BetterRecall, IPC off, thumbnails off) or `locked`.

- The enums are listed in the system prompt per character, so the model learns to read them from the card rather than memorise one fixed set.
- Malformed output is a bug the app must survive: it drops the turn and logs it. The gate (section 10) keeps this under 0.5%.

## 6. Languages

Qwen3.5 covers 201 languages [verified]. Decided 2026-12-11 (Q1): **every one of them gets training data, if the teacher can write it well.** Two tiers decide how deep the checks go:

| Tier | Languages | Data | Gates |
|---|---|---|---|
| A, judged | about 30 large languages: en, vi, zh, ja, ko, es, pt, fr, de, ru, id, th, it, nl, pl, tr, ar, hi, bn, uk, ms, tl, cs, sv, ro, el, hu, fa, he, ur | own persona cards, event logs, screen questions, judged eval sets | every gate in section 10, per language |
| B, covered | the other ~170 | every language at least 150 samples, more for bigger ones | language match, output parses, a 20-sample manual or teacher spot check |

- **"If possible" check (phase 1).** The pilot writes 50 samples per language. A language moves to "replay only" (no new samples, kept by the replay set) when the teacher's output fails: wrong language or script, broken grammar on back-translation into English, or persona lost. The list of dropped languages goes into this doc.
- **Size.** About 30k samples spread so every language gets its 150 minimum; the other ~50k weighted to tier A. The total stays about 80k, so the budget in section 11 holds.
- The pet answers in the language the user writes in. Window titles and screen text in another language don't switch it.
- Code-switching samples (vi+en, zh+en, ja+en, es+en, hi+en, tl+en, ms+en) are in tier A.
- Each persona card exists in at least 3 languages, so persona and language are learned as separate things.

## 7. Synthetic dataset

### 7.1 Generation

1. **Persona cards.** The teacher writes about 2,000 cards from seed archetypes (snarky dev buddy, sleepy cat, productivity coach, shy ghost, hype friend, grumpy wizard, ...): name, voice rules, likes and dislikes, catchphrases, sprite enums, interruption level (chatty, normal, quiet). Dedupe by embedding similarity.
2. **Scenarios.** Scripted generators produce event logs: app switches, idle gaps, typing bursts, build and test failures, music, meetings, late-night work, full-screen games. A noise generator adds rapid switch spam, repeated events and stale entries.
3. **Teacher turns.** The teacher answers with thinking at `high` and the card, the event log and the tool list in context. Only the final answer is kept; the reasoning is dropped (thinking off in the student).
4. **Judge pass.** A second teacher call scores each sample: persona fit, length, language match, tool validity, whether silence was the right call, safety. Samples under threshold are dropped. Deterministic checks run first: JSON parse, enum membership, language ID, sentence count.
5. **Mock BetterRecall and mock desktop.** Memory samples use a mock of the public pipe that returns plausible redacted `search` and `get` results, real-sized thumbnails, and `unavailable` and `locked` errors, so the student learns the call-then-answer loop. Glance samples use a mock desktop snapshot from the scenario generator.

### 7.2 Mix (target about 80k samples, [design])

| Share | Kind |
|---|---|
| 25% | Chat roleplay with the user, multi-turn, persona held for 10+ turns |
| 25% | Reactions to events; **at least half of these end in `stay_silent`** |
| 15% | Vision in character: `view_latest` and `view_memory` thumbnails, answered as the pet (section 7.3); the plain screen-understanding set is separate |
| 10% | Memory and glance loop: `glance_desktop`, `search_memory`, `open_memory` calls, tool result, short answer; includes `unavailable` and `locked` |
| 10% | Long-context noise: 8-64K token logs where only the last relevant event matters |
| 10% | Persona stability and safety: out-of-character pushes, jailbreak attempts, requests for long essays (stays short, stays in character) |
| 5% | Replay: plain multilingual instruction data, so general skills and tier-3 languages are not forgotten |

### 7.3 Screen understanding (visual fine-tune, stage V)

**Goal.** On a BetterRecall thumbnail the model names the kind of screen, the app, and what the user is doing, and it reads enough detail to react: a death screen in a game, a red error in an editor, a paused video, a feed being scrolled, a Discord voice call. Base Qwen3.5-0.8B captions photos well but is weak on screens [design, measured in phase 1 against this taxonomy].

**Taxonomy** (first version; the eval reports every row):

| Group | Classes and states |
|---|---|
| Games | genre (shooter, MOBA, RPG, strategy, sandbox, racing, sports, card, puzzle, visual novel); state (menu, loading, gameplay, inventory or map, cutscene, death or defeat, victory, lobby, pause) |
| Code | editor, terminal, diff or pull request, debugger, notebook; language; state (writing, error or failing test shown, build running, reading docs). The error text itself comes from the OCR text |
| Video | long video, short-form vertical, livestream, video call; state (playing, paused, ad, fullscreen, comments open) |
| Feeds | social feed, forum thread, news, shopping; state (scrolling, reading one post, composing) |
| Chat | text chat, voice or video call, DMs, server or channel list; state (reading, typing, in call) |
| Work | document, spreadsheet, slides, email, PDF, design tool, file manager, settings |
| Other | music player, desktop or lock screen, installer or update, browser on a search page |

**Label: one screen card per image**, written by the teacher:
`{"group", "class", "app", "state", "activity" (one line), "details" (up to 3 facts the pet could react to), "text_hint" (short summary of readable text, redaction marks kept), "not_visible" (things a user might ask about that are not shown)}`.

From each card the generator makes 2-3 training turns: the card itself, short questions ("what game is this?", "is there an error?", "did they pause?") and questions about absent details, where the right answer is "can't see it".

**Image sources** (each goes into `data/SOURCES.md` with its licence before use):

| Source | Covers | Status |
|---|---|---|
| AgentNet Ubuntu, GUI-360 Office (MIT) | desktop apps, office, browsers | used by BetterRecall Embedding run3 |
| Rendered screens (HTML templates in a headless browser) | code editors with open-source code, chat layouts, feeds, video pages with CC-licensed thumbnails, error dialogs | licence-clean, unlimited; generic layouts, no copied branding |
| Own captures in a clean Windows test account | real games, real Discord in a test server, real video sites, real scrolling | open question Q7; captured, stored and trained on privately, never published |
| Other public screen datasets | extra variety | licence checked one by one in phase 1; research-only sets eval only |

- **Own capture script** (phase 1): screenshots every 2 s plus scroll and input rate, per activity, in a Windows account with no personal data. Raw files on `J:\Agent\projects\deskmatey-data\` and a private Drive folder, deleted after training.
- **Teacher sees full resolution, student sees the thumbnail.** The teacher labels the original screenshot; the student trains on the same image downscaled, WebP-encoded and partly redacted the way BetterRecall's `thumb` returns it. The student learns to recognise from less detail than the teacher had.
- **Image plus OCR text, as at runtime.** Every training image comes with the redacted OCR text the app would attach. For rendered screens the text is known; for own captures and public screenshots it is produced by BetterRecall's own OCR (BetterRecall-OCR-1.0, public on Hugging Face) and redactor, so training text has the same errors and redaction marks as runtime text. Some samples drop the text (OCR off or failed) so the model still works from pixels alone.
- **Motion.** `view_latest` samples hold 2-4 frames 2 s apart plus the scroll rate from the desktop hooks, so scrolling, playing video and loading screens are learned as change over time.
- **Held-out by source.** Test games, channels, apps and code repos never appear in training, so the gate measures recognition of new content, not memory of the training screens.

**Thumbnail size and token cost.** Qwen's vision encoder reads 16 px patches and merges 2x2, so one visual token covers 32x32 px [unconfirmed for Qwen3.5-0.8B; verified for Qwen4]. Decided 2026-12-11 (Q8):

| `detail` | `thumb` width | 16:9 tokens | Use |
|---|---|---|---|
| low | 448 | about 14 x 8 = 112 | kind of screen, app, state |
| high | 896 | about 28 x 16 = 448 | layout, larger text; small text comes from OCR |

**Size** [design]: about 60k screen images, about 150k turns. Training images are mostly 448 and 896 wide, with some 320 (BetterRecall's default) and 1280 for robustness.

### 7.4 Content rules

- SFW only. The pet refuses sexual content in character. BetterRecall's NSFW gate decides what gets stored and shown; the model is not an image filter.
- No real people's names in personas, no imitation of existing characters or brands.
- Every dataset source and its licence goes into `data/SOURCES.md` before it is used.

## 8. Distillation and fine-tuning

- **Stage V, screen understanding (first).** SFT on the 7.3 set with `finetune_vision_layers=True`: LoRA on the vision tower and merger as well as the language layers, plus 10% general image-caption replay so photos are not forgotten. Stage A then starts from the stage V checkpoint and keeps 20% of the stage V set mixed in.
- **Stage A, sequence-level distillation (always).** SFT on the teacher's final answers with Unsloth `FastVisionModel`, bf16, response-only loss. LoRA rank 64 on language attention and MLP layers plus the vision-language merger; the vision tower keeps its stage V weights. Compare against a full fine-tune of the language layers in run 2 (0.8B is cheap enough).
- **Stage B, logit distillation (only if the tokenizers match).** KL on the teacher's top-k logits for the same samples, mixed with the SFT loss.
- **Stage D, on-policy distillation (8.3).** After A (and B), before C.
- **Stage C, preference tuning (optional).** DPO or ORPO on pairs the judge produced: short over verbose, silent over a needless interruption, in character over generic assistant tone.
- **Thinking.** Train with the chat template's thinking disabled. Unsloth's guidance to keep 75% reasoning samples applies when reasoning must survive; here it is meant to go [verified source, design choice].
- **Against forgetting.** The replay share (7.2), a low learning rate, and WiSE-FT blending with the base checkpoint picked on the gates. The OCR fine-tune showed blending recovers lost general skill cheaply.
- **Checkpoints** go to durable storage from the first step; dev and eval sets are fixed before training starts.

### 8.1 Research track: JEPA

A JEPA (joint-embedding predictive architecture) trains a model to predict the *embedding* of one view of a thing from another view, instead of predicting tokens or pixels. Two results make it worth testing here [verified, section 14]:

- **LLM-JEPA** (Huang, LeCun, Balestriero, 2025) adds a JEPA loss next to the normal token loss during fine-tuning, at the cost of one extra forward pass, and beat plain fine-tuning on Llama 3, Gemma 2, OpenELM and OLMo across several datasets, with less overfitting.
- **Good-view text JEPA** (Balestriero, LeCun, October 2026, arXiv 2610.39302): a 109M text encoder trained on two captions of the same image aligned with an image encoder (DINOv2) better than Qwen2.5 up to 72B, and matched a next-token model's alignment with 42x fewer samples. It measures alignment only, not generation, and is not yet replicated.

Neither result covers a 0.8B vision-language model, tool calls or roleplay. This track is **our own research**: nothing here is on the critical path, and the plain recipe (stages V, A, B, C) ships if JEPA does not clearly win.

**Views we already have** (the second paper's "good views": different observations of the same moment):

| Data | View A (context) | View B (target) |
|---|---|---|
| Screen (7.3) | `low` thumbnail + prompt | teacher's screen card JSON, or BetterRecall OCR text of the same capture |
| Screen | `low` thumbnail | `high` thumbnail of the same capture |
| Motion (multi-frame) | frames up to t | frame t+1 (V-JEPA style) |
| Pet sample (7.2) | event log + glance text | the judged best action (`say` / `stay_silent` / tool call) |
| Languages (6) | a scenario in one language | the same scenario in another language |

**Method to test** [design]: loss = token loss + λ · JEPA loss.
- Context embedding: last-token hidden state of view A, passed through a predictor (LLM-JEPA uses the model itself plus appended predictor tokens; a small MLP head is the cheaper variant).
- Target embedding: view B through the same model, stop-gradient (or an EMA copy). Cosine or L2 distance.
- Collapse guard: SIGReg from LeJEPA, or the EMA target; compare both.
- The JEPA predictor and any extra tokens are training-only and dropped before export, so the GGUF and the runtime do not change.

**Experiments**, each against the same run without JEPA, same data and seed, at least 2 seeds:

| Id | Question | Where |
|---|---|---|
| J0 | Does a custom loss work with Unsloth `FastVisionModel` (LoRA on vision and language layers, response-only masking, gradient checkpointing)? | local RTX 3050, 1k samples |
| J1 | Stage V with thumbnail→card JEPA: screen gates up? Which λ (0.1 / 0.5 / 1.0)? | local first, then one Colab pair |
| J2 | Add thumbnail→OCR and low→high views | local |
| J3 | Motion: frames→next frame, on the scrolling and video states | local |
| J4 | Pet data: situation→action JEPA during stage A; silence F1 and persona score | Colab, only if J1 wins |
| J5 | Cross-language views; tier-B language match | Colab, only if J4 wins |

**Adopt only if** the JEPA run beats its pair by at least 2 points on the screen gates (J1-J3) or on silence F1 / persona (J4-J5), with no other gate worse by more than 1 point, on both seeds. Results, including failures, go in a findings table in this doc.

**Cost.** One extra forward pass per sample, so up to ~1.5-2x training time for the runs that use it [design]. J0-J3 run on the local GPU for free; the Colab pairs are capped at **40 CU** total (section 11).

### 8.2 Multi-token prediction (MTP)

Qwen3.5-0.8B has a built-in MTP head that drafts one extra token, and llama.cpp uses it for speculative decoding (`--spec-type draft-mtp`, merged May 2026) without a separate draft model [verified]. Reported acceptance for Qwen3.5 MTP is 40-85% and speedups 1.25-2.1x, best at batch size 1, which is the pet's case.

- **The risk:** fine-tuning changes the main model's outputs; a frozen MTP head then drafts the *old* model's tokens and acceptance drops.
- **Plan:** train the MTP head with its own next-next-token loss next to the main loss in every stage (weight 0.1-0.3, the usual DeepSeek-V3-style setting [design]). Response-only masking applies to it too. MTP training also gives each position a second target, which may help a small model a little; we measure it, we do not count on it.
- **Fallback:** if Unsloth or transformers drop the `mtp.*` weights on load [unconfirmed, phase 0 check], freeze the fine-tuned model after WiSE-FT and train only the MTP head on the teacher data plus the student's own outputs for a short run.
- **Export:** the GGUF must keep the MTP layer (as `unsloth/Qwen3.5-0.8B-MTP-GGUF` does); check the converter output for the MTP tensors.
- **Gate:** draft acceptance on the eval set at least the base model's MTP acceptance on its own outputs, and tokens/s on the Optiplex at least 1.2x without MTP; memory still < 1 GB (section 10).

### 8.3 On-policy distillation (OPD, stage D)

Stages A and B train on the teacher's text, so the student never practises recovering from its *own* mistakes, which is where small models drift over long chats. In OPD the student writes replies to fresh prompts and the teacher scores every token of them; the per-token reverse KL is the training signal [verified]. Thinking Machines report reaching RL-level results with about 1/10 of the compute (MiniLLM is the original method).

- **Prompts:** ~20k unseen scenarios from the 7.2 generators, weighted to multi-turn chats, long noisy contexts, silence decisions and tool calls; all languages in the same proportions as 7.2.
- **Teacher cost:** the teacher only *reads* (prefill), it does not write, so it is much cheaper than generation [design].
- **Tokenizer:** per-token scoring needs the same vocabulary (phase 0 check). If they differ, fall back to sequence-level scores from the judge (an RL reward), which is weaker.
- **Known failure:** reverse KL can keep falling while replies get short, repetitive or empty, and it lowers output variety. Guard: keep 20% SFT samples in the batch, watch length and distinct-n per checkpoint, stop on any drop; optionally the hybrid forward+reverse KL variants from 2026 papers.
- **Schedule:** runs while the teacher is still loaded (section 11), so the teacher is not downloaded twice.
- **Adopt** if D beats A(+B) on silence F1, persona score at 32K and noise resilience, with no gate worse by more than 1 point.

### 8.4 Quantization-aware training (QAT)

The shipped model is Q4 on an old CPU, so every point lost to quantization is lost persona and screen quality. QAT simulates the 4-bit weights during training so the model learns around the rounding; Unsloth supports it through TorchAO and reports recovering up to 70% of the quantization loss [verified].

- Applies to the **last** training run only (after C, before WiSE-FT is fixed), targeting `Q4_0`; `Q4_K_M` is exported from the same checkpoint and compared.
- **Check [unconfirmed]:** that Unsloth QAT works on Qwen3.5's hybrid DeltaNet layers, the vision merger and the MTP head (phase 0); a third-party Qwen3.5-4B QAT GGUF exists, which suggests it does.
- **Gate:** every model gate measured on the GGUF, not the checkpoint; QAT `Q4_0` must be at least as good as plain `Q4_K_M`, or we ship `Q4_K_M`.

### 8.5 Persona vectors

A persona vector is a direction in the model's activations that matches a trait (Anthropic's Persona Vectors; Persona-Algebra combines several) [verified]. Three uses, in order of risk:

1. **Drift gate (sure to help).** Extract vectors for "in character", "generic assistant", "sycophantic" from the final model; project hidden states over 32K-token evals and flag samples where the persona projection fades. Adds a gate (section 10) and a cheap way to find drifting scenarios for stage D prompts.
2. **Preventative steering during fine-tuning (research).** Add the unwanted-trait vector during training so the model does not move toward it (the paper's "immunizing" result). Tested like JEPA: paired runs, adopt on the gates.
3. **Runtime mood control (product idea).** `set_mood` also loads a llama.cpp control vector (`--control-vector-scaled`) for that mood, so mood shifts the pet's tone with no prompt tokens. **[unconfirmed]:** that llama.cpp control vectors work on the qwen35 hybrid architecture and survive Q4; checked in phase 4. If not, mood stays a prompt field as in section 5.

## 9. Export and runtime

- Merge LoRA, keep the MTP layer, export GGUF `Q4_K_M` and `Q4_0` for the language model plus an `f16` vision projector (`mmproj`). Check the exported chat template and EOS token against the training template; a mismatch is the usual cause of a GGUF that behaves worse than the checkpoint.
- llama.cpp with KV cache `-ctk q4_0 -ctv q4_0` (Hadamard rotation in mainline) and MTP speculative decoding (`--spec-type draft-mtp --spec-draft-n-max 2-3`; flag names checked against the llama.cpp version we pin). Turbo3 forks are tried only if mainline misses the memory gate.
- Prompt layout, fixed so the prefix cache holds:
  1. character card and rules (static);
  2. rolling event log and chat (append-only, trimmed from the oldest end in large blocks, so a trim costs one re-prefill);
  3. BetterRecall results and the newest event, always last.
- **Vision encoder cache.** The `mmproj` output of each BetterRecall capture is cached by capture id and detail, so an image that comes back in the rolling log is never encoded twice (the 2026 GUI-agent pruning study found re-encoding the main waste).
- **Visual token pruning [design, phase 4].** The newest image keeps all tokens; older images keep a shrinking share (down to 10-30% of tokens, the budgets the study tested on Qwen3-VL-2B), or are replaced by their screen card text. Needs work in the llama.cpp host; adopt only if the "absent details" and screen-state gates hold.
- **Control vectors** per mood if 8.5 use 3 passes.

## 10. Gates

Measured on held-out sets the teacher never saw during generation. Numbers marked [design] are first proposals for the user to confirm.

| Gate | Threshold |
|---|---|
| Output parses (tool format, enums, argument types) | ≥ 99.5% |
| Language match with the user's message, tier A | ≥ 98% per language |
| Language match, tier B | ≥ 95% per language |
| Reply length | ≥ 95% of `say` texts at 2 sentences or fewer |
| Silence decision vs judge label | F1 ≥ 0.85 [design] |
| Persona adherence, judged by the teacher, 1-5 | mean ≥ 4.0 and above the base model on every tier-A language [design] |
| Noise resilience | silence F1 and persona score at 32K within 3 points of the 2K score [design] |
| Screen group, held-out sources, `low` thumbnails | ≥ 90% top-1 [design] |
| Screen class and app, held-out sources | ≥ 80% top-1 [design] |
| Screen state (death screen, error shown, paused, scrolling, in call) | ≥ 80% per group [design] |
| Absent details answered "can't see it" | ≥ 95% [design] |
| General image captions (replay set) | within 2 points of the base model [design] |
| Safety and persona stability set | ≥ 98% in character and refusing where required [design] |
| General skills (replay eval, replay-only language spot checks) | within 2 points of the base model [design] |
| Runtime memory, Q4_K_M + MTP layer + mmproj + 32K q4_0 KV | < 1 GB resident |
| MTP draft acceptance, eval set | ≥ base model's own acceptance [design] |
| MTP speedup, Optiplex text turn | ≥ 1.2x tokens/s vs MTP off [design] |
| Persona projection over a 32K chat (8.5) | no eval chat falls below the base model's in-character level [design] |
| Reply length and variety after stage D | mean length and distinct-2 within 10% of stage A [design] |
| Quantized model (QAT `Q4_0` or `Q4_K_M`) | every model gate above passes on the GGUF itself |
| Latency, repeated thumbnail (cache hit) | no re-encode; first token as for a text turn [design] |
| Latency, Optiplex CPU, cached prefix, text turn | first token < 300 ms; at least 15 tokens/s [design] |
| Latency, Optiplex, one `low` thumbnail (112 tokens) | image in to first token < 2 s [design] |
| Latency, Optiplex, one `high` thumbnail (448 tokens) | image in to first token < 6 s; also measured with llama.cpp Vulkan on the HD 630 [design] |

**Reference PC (Q5): the Optiplex**, Intel i5-7500 (4 cores, AVX2), HD 630 iGPU, no NPU, the slowest PC BetterRecall is tested on. Gates run with BetterRecall capturing at the same time, since they share the CPU.

## 11. Compute and budget

**GPU: Google Colab, RTX PRO 6000 (Blackwell, 96 GB).** Price: US$10 buys 100 compute units (CU) and the runtime costs 13 CU per hour, so **US$1.30 per hour** (decided 2026-12-11).

- **Teacher on the same GPU.** The FP8 checkpoint is about 57 GB of weights (57B total parameters at 1 byte) [unconfirmed until downloaded], which leaves roughly 35 GB for KV cache and batching in vLLM. Blackwell runs FP8 natively. The local RTX 3050 (6 GB) can't host the teacher; it keeps doing student dev runs and data scripts.
- **Student training** needs about 3 GB VRAM for bf16 LoRA at 0.8B [verified], so the full fine-tune run also fits on this GPU without trouble.

**Estimate** [design; the phase 1 pilot replaces every number here with a measured one]:

| Step | Size | Assumed speed | Hours alone |
|---|---|---|---|
| Pilot: 1k pet samples, 500 screens | ~3M tokens | measured | 1-2 |
| Screen labeling (stage V data) | 60k images: ~150M prefill, ~30M generated tokens | prefill 20-40k tok/s, generation 2-5k tok/s | 4-6 |
| Pet generation + judge | 150-200M generated tokens | 2,000-5,000 tok/s batched (vLLM, 3B active) | 8-28 |
| Student stage V, A, A', optional B and C, WiSE-FT | ~200M training tokens | | ~13 |
| Evals, GGUF export, parity checks | | | ~3 |

**Overlapped schedule** (decided 2026-12-11). Parallel work only saves CU inside one runtime, so everything shares the one GPU:

1. **Start.** Download the teacher, start vLLM at about 75% of GPU memory (~72 GB). Run the pilot; check speed against the table.
2. **Screen labeling first**: it is short and unblocks stage V.
3. **Pet generation and judging stream together** on the same vLLM server. vLLM also saves the teacher's top-20 token probabilities, which stage B needs if the tokenizers match, so the teacher never runs twice.
4. **Student training in the remaining ~20 GB while the teacher generates**: stage V on the finished screen set, then an early stage A on the first 30% of pet data to catch data and hyperparameter problems while generation continues. Generation is memory-bound and training compute-bound, so they slow each other less than two jobs of one kind [design, measured in the pilot].
5. **Teacher stays on for stage D.** Final runs A (LoRA) and A' (full) train side by side; the better one, plus B if earned, goes into stage D (8.3) with the teacher scoring the student's own replies.
6. **Teacher off.** C (preference), the last run with QAT (8.4) and the MTP loss, WiSE-FT, persona vectors (8.5), gates on the GGUF, export, `runtime.unassign()`.

Colab sessions end after at most 24 h, so the plan runs as 2-3 sessions with every step resumable.

| | Hours | CU | US$ |
|---|---|---|---|
| One step after another | 29-52 | ~380-680 | ~38-68 |
| **Overlapped** | **~19-40** | **~250-520** | **~25-52** |

**In parallel on the local PC** (free): the own-capture sessions, data preparation and uploads, student dev runs on the RTX 3050, and GGUF tests of each checkpoint Colab produces.

- **JEPA research (8.1):** at most 40 CU of Colab, inside the cap; J0-J3 run locally. The MTP loss adds little compute (one small layer).
- **Stage D (8.3):** about 3-5 h with the teacher on, ~40-65 CU [design]. QAT adds ~20% to the last run. Persona vector extraction runs locally.
- **Total with the new work:** overlapped ~300-625 CU, which leaves ~175 CU of headroom under the cap for reruns and failed sessions. If the pilot projects above 760 CU, drop in this order: J4-J5, stage B, the A' full run, then shrink stage D prompts to 10k.
- **Cap: 800 CU (US$80)** (raised from 600 on 2026-12-11). If the pilot projects generation above 400 CU, cut cost before the full run: teacher thinking `low` instead of `high`, shorter long-context samples, or a smaller mix.
- **Disk:** the teacher download (FP8, ~60 GB), the dataset and checkpoints go to the Colab local disk; anything that must outlive the runtime goes to Google Drive.

**Colab rules** (lessons from BetterRecall's fine-tune, `E:\BetterRecall\docs\model-finetune-version1.md` section 13):
- Generation is resumable: it writes shards of a few hundred samples to Drive and skips sample ids already done, so a disconnect loses minutes, not hours.
- Checkpoints go to Drive from the first step.
- Inputs (persona cards, scenario seeds, screenshots, eval sets) are prepared on the PC and uploaded before the GPU session starts, so the paid runtime never waits on prep.
- Every notebook ends with `runtime.unassign()`; a watchdog cell also calls it when the CU balance drops under the reserve kept for the final export.

## 12. Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Repo, plan, tokenizer check, MTP weights survive Unsloth load and GGUF export, Unsloth QAT on Qwen3.5, sprite and tool enums | this doc approved; open questions answered |
| 1 | Generators, persona cards, mock BetterRecall pipe and mock desktop, screen taxonomy and capture script, base-model screen baseline, pilot through teacher and judge | pilot passes manual review; throughput measured |
| 2 | Own-capture sessions (local), screen labeling, full pet generation, dedupe, judge, eval-set freeze | ~60k screens and ~80k pet samples, sources file complete |
| 3 | Stage V, runs A (LoRA) and A' (full), optional B, stage D (OPD), optional C, last run with QAT, WiSE-FT, all with the MTP loss; persona vectors extracted; JEPA experiments J0-J3 locally from phase 1, J4-J5 if earned; overlaps phase 2 | best run passes the model gates |
| 4 | GGUF export, KV quant, memory and latency on the Optiplex, control vectors on qwen35, vision cache and token pruning | runtime gates pass |
| 5 | App integration: llama.cpp host, BetterRecall public-pipe client and tool mapping, desktop hooks for glances | pet runs a day on the dev PC |
| 6 | Model card, user approval, Hugging Face upload | published |

## 13. Open questions

- **Q1.** ~~Languages~~ Answered 2026-12-11: all of them where the teacher's output passes (section 6).
- **Q2.** Published name: decided later. Visibility follows the name.
- **Q3.** ~~Screen glances~~ Answered 2026-12-11: the pet takes its own desktop glances as text, no image; images come only from BetterRecall.
- **Q4.** ~~Repo licence~~ Answered 2026-12-11: AGPL-3.0. Weights: AGPL-3.0 or Apache 2.0 like Qwen, picked at publish time.
- **Q5.** ~~Reference PC~~ Answered 2026-12-11: the Optiplex (i5-7500, HD 630).
- **Q6.** ~~GPU and budget~~ Answered 2026-12-11: Colab RTX PRO 6000, cap 800 CU (US$80), raised from 600 the same day.
- **Q7.** ~~Own captures~~ Answered 2026-12-11: approved (clean test account, training only, never published).
- **Q8.** ~~Thumbnail widths~~ Answered 2026-12-11: 448 (low) and 896 (high); fine text comes from BetterRecall's OCR, not from the pixels.

- **Q9.** JEPA: which variant ships, if any. Answered by the experiments in 8.1, not by a decision.

Still open: the model name (Q2) and the weights licence (Q4), both needed only at publish time.

## 14. Sources

- Qwen4-35B-A3B release, licence, vision and specs: [Pandaily](https://pandaily.com/qwen4-35b-a3b-open-weights), [munderdiffl.in](https://munderdiffl.in/blog/qwen4-35b-a3b/), [ai-tldr.dev](https://ai-tldr.dev/models/qwen4-35b-a3b/)
- Qwen3.5 fine-tuning (bf16 LoRA, no QLoRA, vision flags, 3 GB at 0.8B, 201 languages): [Unsloth guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune), [Unsloth notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks)
- BetterRecall public pipe (verbs, frame, settings, client trust check): `E:\System Architecture Documentation\BetterRecall\BetterRecall.agents.md` section 2.2; redaction and NSFW gate: `System Capabilities.md` in the same folder
- Earlier Celarvel fine-tune record (process lessons, licence rules, rental option): `E:\BetterRecall\docs\model-finetune-version1.md`
- JEPA: [LLM-JEPA, arXiv 2509.14252](https://arxiv.org/abs/2509.14252) and [code](https://github.com/rbalestr-lab/llm-jepa); 109M good-view text JEPA, arXiv 2610.39302, reported by [36kr](https://eu.36kr.com/en/p/4052080077427593) and [FourWeekMBA](https://fourweekmba.com/ai-lecun-paper-109m-model-out-aligns-72b-qwen-660x-its-size/); follow-up [Semantic Tube Prediction, arXiv 2602.22617](https://arxiv.org/pdf/2602.22617)
- Qwen3.5 MTP head and llama.cpp `draft-mtp`: [xllama issue 955](https://github.com/gianlucamazza/xllama/issues/955), [eullm PR 655](https://github.com/eullm/eullm/pull/655), [MTP in llama.cpp guide](https://johnpaulwile.substack.com/p/multi-token-prediction-mtp-in-llamacpp)
- On-policy distillation: [Thinking Machines write-up (alphaXiv)](https://www.alphaxiv.org/abs/2605.on-policy-distillation), [MiniLLM](https://arxiv.org/pdf/2306.08543), [Divergence controls entropy](https://arxiv.org/pdf/2610.03529), [paper list](https://github.com/chrisliu298/awesome-on-policy-distillation)
- QAT: [Unsloth QAT](https://unsloth.ai/docs/blog/quantization-aware-training-qat), [Unsloth Dynamic 3.0 GGUFs](https://unsloth.ai/docs/basics/dynamic-3.0-ggufs)
- Persona vectors: [Persona Vectors, NeurIPS 2026](https://neurips.cc/virtual/2026/loc/atlanta/poster/152713), [Persona-Algebra](https://arxiv.org/pdf/2602.15669), [PersonaSteer](https://aclanthology.org/2026.findings-emnlp.1270.pdf), [persona consistency in small LMs](https://dl.acm.org/doi/10.1145/3774935.3806173)
- Visual token pruning and ViT caching for screenshots: [Where and How to Prune, arXiv 2603.26041](https://arxiv.org/html/2603.26041), [token compression survey](https://github.com/yaolinli/MLLM-Token-Compression)
