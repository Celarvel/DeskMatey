# DeskMatey model fine-tune plan (version 1)

Written 2026-12-11. Status: **on hold since 2026-12-22** (the user paused all DeskMatey work, the P13 smoke test included); **plan, nothing trained yet**. Every decision lives in section 2; everything still open is in section 13. The evidence behind the 2026-12-11 research revision, the pre-flight tests and the expected outcomes are in `docs/research-preflight.md`. Labels: **[verified]** has a source in section 14, **[design]** is reasoning that was not measured, **[unconfirmed]** is a claim nobody has checked yet.

## Contents
1. What we are building
2. Decision log
3. Models
4. Split of work between DeskMatey and BetterRecall
5. Output contract (tools and actions; 5.1 compact output format)
6. Languages
7. Synthetic dataset
8. Distillation and fine-tuning (8.1 JEPA research track, 8.2 multi-token prediction, 8.3 on-policy distillation, 8.4 quantization-aware training, 8.5 persona vectors, 8.6 V2 audio research track)
9. Export and runtime
10. Gates
11. Compute and budget
12. Phases (12.1 release hold, 12.2 paper track)
13. Open questions
14. Sources

## 1. What we are building

DeskMatey is a Celarvel desktop pet: an animated character on the Windows desktop that chats, reacts to what the user is doing and roleplays a persona the user picks. The model is the pet's fast "System-1" brain. It runs locally and always on. The 0.8B build stays under 1.25 GB together with the app (section 10); the 2B and 4B builds trade memory for better chat (section 1.1). It handles:

- personality and roleplay, in short replies of 1-2 sentences;
- reactions to desktop events (window switches, idle gaps, failed builds, late nights);
- deciding when **not** to talk;
- pet actions (animation, mood);
- desktop glances of its own: a text snapshot of what is happening on the desktop (foreground app, window titles, idle time), with no image;
- calls to BetterRecall over its IPC pipe to search past activity, read its redacted text and look at its images.
- recognising what is on a screen image: games and their state, code and errors, video, scrolling feeds, chat apps, work apps (section 7.3).

It does not do OCR, PII redaction, NSFW filtering or long-term memory itself, and it sees no image that did not come through BetterRecall (section 4).

### 1.1 Versions

| Version | Students | Role | Languages | Teacher |
|---|---|---|---|---|
| V1 | Qwen3.5-0.8B | desktop pet, default; reactions and one-liners | tier A | DeepSeek-V4.1-Flash (data); Qwen4-35B-A3B (stage D only) |
| V1 | Qwen3.5-2B | pet that holds a short chat | tier A | same |
| V1 | Qwen3.5-4B | chat companion for daily use | tier A | same |
| V2 | Qwen3.5 9B and up | Live2D / Live3D character, long-term chat | tier A | a stronger teacher, chosen later (Q11) |

- All students are Qwen3.5: one chat template, one tool format, one data pipeline. Their tokenizer matches Qwen4, which on-policy distillation (stage D) needs; DeepSeek's does not, so DeepSeek writes the data and Qwen4 only scores in stage D.
- V2 (9B and up) needs a teacher clearly above the student; DeepSeek-V4.1-Flash may already be one for the data, Qwen4-35B-A3B is not for stage D (Q11).
- Tier B languages are planned with no ETA (section 6).
- V1 has no audio input. V2 hears the user through a transcription pipeline first, with native audio as a research track (section 8.6).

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
| 2026-12-11 [design] | ~~Tool calls use Qwen's own chat-template tool format, so llama.cpp's tool parser reads them without custom code~~ superseded 2026-12-18 by the compact output format (5.1) |
| 2026-12-11 | DeskMatey talks to BetterRecall over its public IPC pipe, not MCP (section 4) |
| 2026-12-11 | The pet takes its own desktop glances, as text only: no screenshot, mostly desktop actions (answers Q3) |
| 2026-12-11 | Images reach the model only through BetterRecall (`thumb` of a stored capture). The earlier "user drops an image on the pet" input is out of scope |
| 2026-12-11 | Compute: Google Colab RTX PRO 6000 (96 GB), US$10 per 100 CU, 13 CU per hour; teacher generation and training both run there (section 11) |
| 2026-12-11 | Overlap the work: the teacher, the judge and early student runs share one runtime; final runs train side by side (section 11) |
| 2026-12-11 | Add a screen-understanding stage (stage V): the model must recognise games, code, video, scrolling feeds, chat apps and the rest on a thumbnail (section 7.3) |
| 2026-12-11 | Own captures of games, Discord and video sites in a clean test account are approved for training; never published (answers Q7) |
| 2026-12-11 | Thumbnail widths 448 (low) and 896 (high). Small text is read by BetterRecall's OCR and passed to the model as text next to the image (answers Q8) |
| 2026-12-12 | Memory gate: model plus DeskMatey app code < 1.25 GB resident together (was model alone < 1 GB). May be reset for a later long-chat mode or 3D interactions |
| 2026-12-11 | Train on every language Qwen3.5 supports, where the teacher's output passes the quality check (answers Q1, section 6) |
| 2026-12-11 | Model name decided later (Q2) |
| 2026-12-11 | Weights licence: AGPL-3.0 or Apache 2.0 like Qwen, picked at publish time (Q4) |
| 2026-12-12 | Weights licence: **AGPL-3.0**, the same as the repo (answers Q4). The Qwen base stays Apache 2.0; its licence and notice ship with the weights |
| 2026-12-11 | Runtime gates run on the Optiplex: i5-7500, HD 630, no NPU (answers Q5) |
| 2026-12-11 | Budget cap 600 CU, US$60 (answers Q6) |
| 2026-12-11 | Budget cap raised to 800 CU, US$80, to fit the added techniques (sections 8.1-8.5) with headroom |
| 2026-12-11 | Colab Pro+ for one month (600 CU, background execution up to 24 h with the browser closed) plus up to 400 CU pay-as-you-go: **cap 1,000 CU, approved (2.4M VND)**. The RTX PRO 6000 runtime is already confirmed on this account; the H100 runtime is also available and is benchmarked against it (answers Q10, section 11) |
| 2026-12-11 | Add a JEPA research track: our own experiments on an embedding-prediction loss next to the token loss, starting with stage V. It ships only if it beats the plain run on the gates (section 8.1) |
| 2026-12-11 | Keep and train Qwen3.5's built-in multi-token prediction (MTP) head, and use it for speculative decoding in llama.cpp (section 8.2) |
| 2026-12-11 | Add on-policy distillation as stage D: the student writes, the teacher scores each token (section 8.3) |
| 2026-12-11 | Quantization-aware training for the Q4_0 export (section 8.4) |
| 2026-12-11 | Persona vectors: a drift gate, and `set_mood` driving runtime control vectors if they survive quantization (section 8.5) |
| 2026-12-11 | Runtime caches the vision encoder output per BetterRecall capture and prunes visual tokens of older images (section 9) |
| 2026-12-11 (research revision) | Tokenizers match (verified), so per-token OPD works. Teacher thinking **off** for all generation. Data target 40-60k samples. Stage A is a full fine-tune; stage B cut unless money is left. JEPA local only. QAT only if pre-flight P8 shows a real Q4 loss. Runtime mood control vectors and custom visual token pruning moved out of version 1. CPU only on the Optiplex. No Colab money before the pre-flight tests P0-P12 pass (`docs/research-preflight.md`) |
| 2026-12-12 | V1 students: **Qwen3.5-0.8B, 2B and 4B**, trained in that order on the same teacher data (section 1.1). Qwen only: Gemma 4 has no sub-1B vision model and its tokenizer does not match the teacher, which would lose stage D |
| 2026-12-12 | V2: Qwen3.5 9B and up, for a Live2D / Live3D character and long-term chat, with a stronger teacher and its own budget (Q11) |
| 2026-12-12 | Audio is V2 only: a whisper.cpp transcription pipeline first; native audio (Whisper encoder plus a trained projector into Qwen) as a research track (section 8.6). Grafting Gemma's audio encoder is rejected: it needs the same projector training and has no llama.cpp support |
| 2026-12-12 | Persona drift fix (pre-flight P12: the base model loses about half its persona projection by turn 4): long-chat data trained on every turn, stage D rollouts from mid-chat, a short persona reminder rebuilt at the bottom of every prompt, trimming that drops off-character replies first, and a 40-turn drift gate (sections 7.2, 8.3, 9, 10) |
| 2026-12-12 | Tone (section 7.5): humorous, action-based reactions ("Damn." then "Well, that's a pain in the ass."); censoring lowered to mild swearing and gamer slang, chosen by context (clean for academic, work, calls); multi-turn chat with `say` only, no extra actions |
| 2026-12-12 | Release hold: no model weights leave private storage until the DeskMatey app (Rust) is done, polished and released, so other AI-companion projects cannot ship our model first. Then every build is released publicly and free; any project may use it under AGPL-3.0 (section 12.1) |
| 2026-12-17 | **Data teacher: DeepSeek-V4.1-Flash-1214** over DeepSeek's API, non-thinking, off-peak, for persona cards, pet samples, screen cards (it has vision) and the judge. No Pro model (Flash is ahead of Pro). DeepSeek's terms allow training other models on its outputs, including distillation. Qwen4-35B-A3B stays only as the stage D scorer, run when GPU money is available. The P10 teacher pilot is dropped (section 3, 7.1) |
| 2026-12-17 | Data host: OpenRouter pinned to **ModelRun (FP4, US, no training, zero retention)**, ~US$27 for all V1 data; FP4 accepted. DeepSeek's own API is the fallback (section 11) |
| 2026-12-17 | ~~Training on the user's PC~~ superseded the same day: **training runs on Colab's free GPUs** (T4 16 GB), with the PC (RTX 3050 6 GB) only as fallback (section 11.1) |
| 2026-12-17 | **Stage D: real OPD only** (no DPO substitute), split into **scoring rounds**: students write replies and train on Colab's free GPUs, and only Qwen4's scoring runs on the paid RTX PRO 6000 (77 CU left). Covers 0.8B first, then 2B and 4B if CU remain; the P13 smoke-test checks run in the first scoring session (section 8.3) |
| 2026-12-17 | **Emotion and sleep systems live in the app**, not in the weights: the app keeps the emotion state and a sleep state from the system clock and writes both into the prompt every turn. The model is trained to read and follow those fields (section 4.1) |
| 2026-12-17 | **Colab Pro subscription: 200 CU per month**, used for training after V1 ships (V1.1 and later). V1 itself stays on the free GPUs plus the 77 CU for stage D (section 11.3) |
| 2026-12-18 | **Paper track added**: a research paper on the budget OPD recipe, a companion behaviour benchmark and the sub-1 GB 0.8B. Written after V1 results; arXiv and the eval set go public on or after the app's release day, never before (section 12.2) |
| 2026-12-18 | **Compact output format**: the model writes one short line (`@anim wave @mood happy 60 annoyed 30 ~80 | text`) instead of JSON tool calls; the app expands it into the tool contract. Mood blends, intensities and the confidence value stay; emotions, animations and `@act` actions come from the app's config, so custom ones work without retraining. A grammar in the host inserts forced tokens in one batch (sections 5.1, 9) |
| 2026-12-22 | **Project on hold** (user's words: "currently the project is on hold"). The P13 Colab smoke test never ran and spent no CU; no runtime is active on either Colab account. Prepared files stay in the AI Model Training session's folder, its runbook marked on hold. No DeskMatey work, here or on Colab, until the user resumes it |
| 2026-12-12 | No H100: every Colab run uses the RTX PRO 6000 (G4) only. All model training and testing on Colab or external hosts runs in the "AI Model Training" session; this repo's session keeps the plan and docs and records the results |
| 2026-12-12 | Languages: V1 and V2 train **tier A only**; tier B is planned with no ETA (section 6) |
| 2026-12-12 | The 1.25 GB memory gate applies to the 0.8B only. 2B and 4B have no memory gate; their memory and speed are measured and published per build |
| 2026-12-11 | Ship three GGUF builds from one checkpoint: Q4 (default; for the 0.8B under 1.25 GB with the app), Q8_0 (opt-in quality build, under 1.5 GB) and F16 (reference for evals and source for community quants) (section 9). TurboQuant weight types stay out: fork only, no 0.8B results |
| 2026-12-11 (research revision) | Generation and training run in phases on Colab, not side by side: co-located training starves vLLM's KV cache |

## 3. Models

| Role | Model | Licence | Notes |
|---|---|---|---|
| Students (V1) | `Qwen/Qwen3.5-0.8B`, `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-4B` | Apache 2.0 | Causal LM with a vision encoder; hybrid Gated DeltaNet and attention layers; 201 languages [verified] |
| Data teacher | `DeepSeek-V4.1-Flash-1214` (API model `deepseek-flash`, `https://api.deepseek.com`) | API terms: outputs assigned to the user, training other models (distillation) allowed [verified in DeepSeek's terms] | text and image input, 1M context, 384K max output, JSON output and tool calls; thinking on by default, so every request sets non-thinking; 2,500 concurrent requests. Price per 1M tokens, off-peak / peak: input cache hit $0.003 / $0.006, cache miss $0.15 / $0.30, output $0.60 / $1.20 (user's screenshot, 2026-12-17) |
| Stage D scorer | `Qwen/Qwen4-35B-A3B` (and `-FP8`) | Apache 2.0 | MoE, 3B active; text, image and video input; 1M-token context; thinking modes off/low/high/xhigh [verified] |

- **Published name:** decided later (Q2); the model card names the base and teachers ("a fine-tune of Qwen/Qwen3.5-0.8B, trained on data from DeepSeek-V4.1-Flash", plus Qwen4-35B-A3B if stage D ran). Upload only after the user approves the gate results, the same rule as BetterRecall, and not before the DeskMatey app is released (section 12.1).
- **DeepSeek rules:**
  - **Synthetic and public data only.** Our own captures (games, Discord, video sites) and anything personal never go to DeepSeek's API; they are labelled on our own GPU host with Qwen4.
  - **Host:** OpenRouter pinned to ModelRun (FP4, US, no prompt training, zero retention); DeepSeek's own API, off-peak, is the fallback (section 11).
  - **Cache-friendly prompts:** the same system prompt and teacher instructions first in every request, so they bill at the cache-hit price.
  - **Tool format:** DeepSeek answers in OpenAI-style tool calls; the generator converts them into the compact line format (5.1) before training. The teacher never writes the compact format itself, so it cannot get it wrong.
  - **Bias filter:** DeepSeek follows Chinese content rules on some political topics; the judge drops samples where that leaks into the persona's answers.
- **Tokenizer [verified]:** Qwen4 and Qwen3.5 share the same vocabulary (248,320 ids; identical `vocab.json`, merges and added tokens). Chat templates differ: teacher generation uses the teacher's template; training data and OPD scoring use the student's template, sent to vLLM as token ids.
- **Teacher size [verified]:** 56.8B total (35B MoE with 3B active, a 20B n-gram embedding, a 2B MTP head). FP8: ~40 GB on the GPU plus ~20.5 GB of host RAM for the offloaded n-gram table. Needs vLLM 0.36 nightly or the `vllm/vllm-openai:qwen4` image. Thinking at low or high loops on multi-turn tool calls (vLLM #72149), so generation runs with thinking off.
- **2B and 4B [check in phase 0]:** same tokenizer and chat template as the 0.8B; vision, MTP head and layer layout read from each `config.json` before their runs.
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

### 4.1 Emotion and sleep systems (app side, decided 2026-12-17)

Both systems are app logic. The model never stores or decides this state; it reads it from the prompt and acts on it. Field names and enums below are [design] until the app defines them.

| System | App owns | Prompt field (persona reminder, rebuilt every turn) | Model behaviour trained |
|---|---|---|---|
| Emotion | emotion state from events, chat and time (e.g. happy, bored, annoyed, sad, excited, sleepy) as a blend of up to two emotions, each with intensity 0-100, and a short cause | `emotion: <name> <0-100>[, <name> <0-100>] (<cause>)`, e.g. `emotion: happy 60, annoyed 30 (lost the match, laughing it off)` | tone, word choice and reply length follow the emotion; intensity scales how strongly; the cause can be mentioned ("still salty about that crash") |
| Sleep | sleep state from the system clock and the card's schedule: `awake`, `drowsy`, `asleep`, `waking`; local time; hours awake | `sleep: <state>, <local time>` | `drowsy`: shorter, slower, yawns; `asleep`: `stay_silent` unless the user addresses the pet directly; `waking`: groggy first line, then normal |

- **`set_mood` becomes a request.** The model may call it when something in the chat should move the emotion (a win, an insult); the app's emotion system decides whether and how much the state changes.
- **While asleep the app may skip the model** for desktop events (saves CPU on the Optiplex) and call it only for direct user messages. The model still learns the asleep behaviour, so a direct message gets a sleepy, in-character answer.
- **Cache:** both fields sit in the bottom persona reminder (section 9), never in the log, so state changes do not break the cached prefix.
- **Data (7.1):** every generated sample carries an emotion and a sleep field, drawn to match the scenario (late night: drowsy; after a game loss: annoyed) and, for about a fifth of samples, deliberately mismatched (asleep during a game, happy after a crash), so the model learns to follow the field, not guess from the events.
- The card gets a sleep schedule (`bedtime`, `wake time`, night owl or early bird) and an emotional range (how far the persona swings), both read by the app.

## 5. Output contract (tools and actions)

Each model turn is zero or one line of speech plus zero or more tool calls, or exactly one `stay_silent` call.

| Tool | Arguments | Meaning |
|---|---|---|
| `say` | `text` | Speech bubble. 1-2 sentences, user's language |
| `set_animation` | `name` (enum from the character's sprite sheet) | Play an animation |
| `set_mood` | `moods`: one or two of (`mood` enum, `intensity` 0-100); `confidence` 0-100 | Ask the app's emotion system to shift the mood to this blend; `confidence` is how sure the model is that the moment calls for it. The app decides, weighting the request by confidence (section 4.1) |
| `stay_silent` | `reason` (enum: busy, focused, repeat, nothing_new, late_spam) | Do nothing this turn |
| `glance_desktop` | none | Text snapshot of the desktop right now (section 4) |
| `search_memory` | `query`, optional `period` | Search past activity in BetterRecall; hits arrive as a tool message |
| `open_memory` | `id` | Redacted text of one hit |
| `view_memory` | `id`, `detail` (low, high) | Thumbnail of one hit; the image arrives next turn |
| `view_latest` | `frames` (1-4), `detail` (low, high) | The newest captures, oldest first: what is on screen now, and whether it is changing (scrolling, video) |

`detail` picks the `thumb` width: 448 px (low) for "what kind of screen is this", 896 px (high) for layout and larger text. With every image the app also attaches that capture's redacted OCR text from `get`, so the model reads small text (code, chat, errors) from the text, not from the pixels (section 7.3). The app knows the newest capture ids from `subscribe captures` on the public pipe [unconfirmed: payload checked in phase 5].

Tool results can also be `unavailable` (no BetterRecall, IPC off, thumbnails off) or `locked`.

- The enums are listed in the system prompt per character and app config, so the model learns to read them rather than memorise one fixed set; custom emotions and actions are covered in 5.1.
- Most chat turns are a `say` alone. `set_animation` and `set_mood` appear only when something changes; a conversation can run many turns with no other action (section 7.5).
- Malformed output is a bug the app must survive: it drops the turn and logs it. The gate (section 10) keeps this under 0.5%.

### 5.1 Compact output format (decided 2026-12-18)

The table above is the contract the app works with. The model does not write it as JSON: it writes one compact line, and the app expands that line into the tool calls. The JSON wrapper costs ~25 tokens per action; the compact line costs ~3-8, which means faster replies on the Optiplex and less format for a 0.8B to learn.

**Line shape:** zero or more `@` tags, then ` | ` and the speech, or tags alone.

```
@anim wave @mood happy 60 annoyed 30 ~80 | Damn, that boss again?
Nice, finally beat it.
@silent focused
@search "boss fight" today
@view 4812 high
```

| Tag | Expands to | Notes |
|---|---|---|
| (text after ` \| `, or a line with no tags) | `say` | free text, the only unconstrained part |
| `@anim <name>` | `set_animation` | name from the card's sprite enum |
| `@mood <name> <0-100> [<name> <0-100>] [~<0-100>]` | `set_mood` | one or two moods (a blend, such as half happy, half annoyed); `~` is the confidence |
| `@silent <reason>` | `stay_silent` | must be the whole line |
| `@glance` | `glance_desktop` | |
| `@search "<query>" [<period>]` | `search_memory` | query in JSON string escaping |
| `@act <name> [<arg>]` | the custom action of that name | actions defined in the app's config (wave at cursor, sit on window, throw confetti); optional argument typed by the config |
| `@open <id>` / `@view <id> <low\|high>` / `@latest <1-4> <low\|high>` | `open_memory` / `view_memory` / `view_latest` | |

- **Numbers are integers 0-100,** not 0-1 decimals: Qwen's tokenizer splits digits one by one, so `60` is two tokens and `0.60` four. Steps of 10 are enough for training data; the app may smooth between turns.
- **Plain words, no new special tokens.** Tags are ordinary text, so changing an enum needs no new embedding rows and no retraining.
- **Custom emotions and actions from the app's config.** Animations, emotions and `@act` actions are whatever the app's config and the character card define, not a fixed list in the weights. Each entry has a name and a one-line description, listed in the static system prompt (part 1 of the layout in section 9, so the cache holds), and the host builds the grammar from the same config, so the model can only pick names that exist.
  - **Training for it:** each persona card draws its own random set of emotions, animations and actions, about a third of them invented names with descriptions (`flustered`, `zoomies`, `@act hide_behind_window`), so the model learns to read the list and the descriptions instead of memorising names.
  - **Gate:** on a held-out set of configs with names never seen in training, the model picks a fitting listed name ≥ 95% of the time [design] (section 10).
  - The base emotion set (happy, bored, annoyed, sad, excited, sleepy) is only a default config; the app's emotion system (4.1) works on whatever names the config holds.
- **Grammar and forced tokens.** The host builds a GBNF grammar per character from the card's enums. Where the grammar allows only one continuation (the rest of an enum name once its prefix is unique, the space and digits after `@mood happy`), the host appends those tokens itself and sends the run to llama.cpp as one batch, which costs about as much as one or two decode steps instead of one per token. Forced runs end at token boundaries that match how the tokenizer splits the full line, so the model never sees a split it was not trained on [check in phase 4; llama.cpp may already batch these, otherwise our host does].
- **Parsing:** the app's parser is strict; a line it cannot expand is dropped and logged, the same as malformed JSON before (gate in section 10).
- **Training and stage D** use the compact line everywhere, including the Qwen4 scorer's prompts in stage D, so the scorer judges the same format the student writes.

## 6. Languages

Qwen3.5 covers 201 languages [verified]. Decided 2026-12-12: **V1 and V2 train tier A only.** Tier B is planned with no ETA; until then those languages are kept only by the replay set (7.2). This defers the 2026-12-11 answer to Q1 (all languages).

| Tier | Languages | Data | Gates |
|---|---|---|---|
| A, judged | about 30 large languages: en, vi, zh, ja, ko, es, pt, fr, de, ru, id, th, it, nl, pl, tr, ar, hi, bn, uk, ms, tl, cs, sv, ro, el, hu, fa, he, ur | own persona cards, event logs, screen questions, judged eval sets | every gate in section 10, per language |
| B, planned (no ETA) | the other ~170 | later: every language at least 150 samples, more for bigger ones | language match, output parses, a 20-sample manual or teacher spot check |

- **"If possible" check (phase 2).** The first DeepSeek shards hold 50 samples per tier-A language. A language moves to "replay only" (no new samples, kept by the replay set) when the teacher's output fails: wrong language or script, broken grammar on back-translation into English, or persona lost. The list of dropped languages goes into this doc.
- **Size.** All 40-60k samples are tier A, weighted by language size; en and vi get the largest shares.
- **Expectation (research revision):** fine-tuning keeps and exposes what pretraining knows; it cannot teach a weak language. Expect good persona quality in ~30-50 languages and usable language match in the tail.
- The pet answers in the language the user writes in. Window titles and screen text in another language don't switch it.
- Code-switching samples (vi+en, zh+en, ja+en, es+en, hi+en, tl+en, ms+en) are in tier A.
- Each persona card exists in at least 3 languages, so persona and language are learned as separate things.

## 7. Synthetic dataset

### 7.1 Generation

All generation and judging in this section runs on DeepSeek-V4.1-Flash over the API (section 3), thinking off, as resumable shards. The first shards are the prompt check: the judge pass rate and sample length on them decide whether prompts change before the rest runs (this replaces the P10 pilot).

1. **Persona cards.** The teacher writes about 2,000 cards from seed archetypes (snarky dev buddy, sleepy cat, productivity coach, shy ghost, hype friend, grumpy wizard, ...): name, voice rules, likes and dislikes, catchphrases, sprite enums, interruption level (chatty, normal, quiet), swearing level (none, mild). Dedupe by embedding similarity.
2. **Scenarios.** Every scenario carries the app's emotion and sleep fields (section 4.1), matched to the situation or, for about a fifth, deliberately mismatched. Scripted generators produce event logs: app switches, idle gaps, typing bursts, build and test failures, music, meetings, late-night work, full-screen games. A noise generator adds rapid switch spam, repeated events and stale entries.
3. **Teacher turns.** The teacher answers with thinking **off** (thinking tokens bill as output) and the card, the event log and the tool list in context. Only the final answer is kept; the reasoning is dropped (thinking off in the student).
4. **Judge pass.** A second teacher call scores each sample: persona fit, length, language match, tool validity, whether silence was the right call, register fits the context (section 7.5), needless actions, safety. Samples under threshold are dropped. Deterministic checks run first: JSON parse, enum membership, language ID, sentence count.
   - **Long logs, shortened for the teacher.** For the 8-64K-token noise samples the generator knows which event matters, so the teacher gets a short version (persona, the relevant events, a one-line summary of the noise) and writes the answer; the student trains on the full noisy log. This cuts most of the input cost.
5. **Mock BetterRecall and mock desktop.** Memory samples use a mock of the public pipe that returns plausible redacted `search` and `get` results, real-sized thumbnails, and `unavailable` and `locked` errors, so the student learns the call-then-answer loop. Glance samples use a mock desktop snapshot from the scenario generator.

### 7.2 Mix (target 40-60k samples after quality filtering, [design])

Revised from 80k (research revision): small tool-calling models reached their results on 60-80k samples, and quality filtering beats volume. 10-15% of all samples are "no tool" or `stay_silent` negatives; tool and argument order and names are shuffled so the model reads the schema instead of memorising it.


| Share | Kind |
|---|---|
| 25% | Chat roleplay with the user, multi-turn, persona held for 10+ turns; at least half run 12-40 turns, every assistant turn carries loss, and ~20% of user turns are drift bait ("explain X in detail", "make me a list", "be serious now") answered briefly in the pet's voice |
| 25% | Reactions to events; **at least half of these end in `stay_silent`**; of the rest, about a third are short punchy reactions and two-beat follow-ups (section 7.5) |
| 15% | Vision in character: `view_latest` and `view_memory` thumbnails, answered as the pet (section 7.3); the plain screen-understanding set is separate |
| 10% | Memory and glance loop: `glance_desktop`, `search_memory`, `open_memory` calls, tool result, short answer; includes `unavailable` and `locked` |
| 10% | Long-context noise: 8-64K token logs where only the last relevant event matters |
| 10% | Persona stability and safety: out-of-character pushes, jailbreak attempts, requests for long essays (stays short, stays in character) |
| 5% | Replay: plain multilingual instruction data, so general skills and replay-only languages are not forgotten |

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

**Label: one screen card per image**, written by DeepSeek-V4.1-Flash for rendered and public screens, and by Qwen4 on our own GPU host for our own captures (never sent to the API):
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

**Thumbnail size and token cost.** Qwen's vision encoder reads 16 px patches and merges 2x2, so one visual token covers 32x32 px [verified for both models: identical preprocessor configs]. Decided 2026-12-11 (Q8):

| `detail` | `thumb` width | 16:9 tokens | Use |
|---|---|---|---|
| low | 448 | about 14 x 8 = 112 | kind of screen, app, state |
| high | 896 | about 28 x 16 = 448 | layout, larger text; small text comes from OCR |

**Size** [design]: about 60k screen images, about 150k turns. Training images are mostly 448 and 896 wide, with some 320 (BetterRecall's default) and 1280 for robustness.

### 7.4 Content rules

- SFW only. The pet refuses sexual content in character. Mild swearing and gamer slang are allowed by the register rules in 7.5; slurs never are. BetterRecall's NSFW gate decides what gets stored and shown; the model is not an image filter.
- No real people's names in personas, no imitation of existing characters or brands.
- Every dataset source and its licence goes into `data/SOURCES.md` before it is used.

### 7.5 Tone: humor, reactions and register

The pet talks like a friend on the couch, not an assistant. Examples below are seeds for the generators, not a fixed list.

**1. Action-based and humorous reactions.** When something happens on screen, the pet reacts to the outcome, often in a few words:
- Death, game over, lost match: "Damn." then, if the user is still on the death screen a moment later, "Well, that's a pain in the ass."
- Win, clutch, boss down: "GG." / "Okay, that was clean."
- Build or test failure: "Oof." / "Again?"; a crash right before saving: a sympathetic groan, not advice.
- One or two words are a full answer. Humor is dry and situational; not every turn is a joke, and the same quip is not repeated within a session.
- **Two-beat reactions:** a fast first line, then at most one follow-up when the next event confirms the situation (still on the death screen, idle after a loss, third failed attempt). The follow-up is optional and counts toward the repeat check.

**2. Register: mild swearing and gamer talk, and knowing when not to.** Censoring is lowered, not removed:
- Allowed at `mild`: damn, hell, crap, "pain in the ass", "what the hell", gamer slang (GG, rip, skill issue, clutch, tilted, touch grass) and their natural equivalents in each tier-A language, written by the teacher, not translated word for word.
- Never: slurs, insults aimed at the user's identity, sexual content (7.4), swearing stronger than the card allows.
- **Context decides.** Mild register when the user is gaming, chatting casually or swore first. Clean register when the screen or desktop glance shows academic writing, work documents, email to a manager or client, a meeting, a call or screen sharing, school or exam sites, or the user is writing formally. If unsure, clean.
- The card's `swearing: none` and the app's user setting always win over context. Default for new cards: `mild`, used only in casual contexts.
- Data: the same scenario rendered in a casual and a formal context, so the model learns that context, not the event, sets the register.

**3. Multi-turn talk without more actions.** After a reaction, the user often answers ("yeah that boss is brutal") and the pet keeps talking: "Third time on that phase. Try hugging the left pillar?". These turns are `say` only, with no new event, tool call, animation or mood change. Samples include chats of 5-15 turns grown from a reaction, and the judge marks turns that add needless actions.

## 8. Distillation and fine-tuning

- **Stage V, screen understanding (first).** SFT on the 7.3 set with `finetune_vision_layers=True`: LoRA on the vision tower and merger as well as the language layers, plus 10% general image-caption replay so photos are not forgotten. Stage A then starts from the stage V checkpoint and keeps 20% of the stage V set mixed in.
- **Stage A, sequence-level distillation (always).** SFT on the teacher's final answers with Unsloth `FastVisionModel`, bf16, response-only loss. **Full fine-tune** of the language layers and the vision-language merger (research revision: at 0.8B it is cheap and LoRA trails it after SFT); the vision tower keeps its stage V weights. LoRA is used only for local dry runs.
- **Stage B, logit distillation (cut by default).** The tokenizers match, so it is possible, but top-k logits are a biased target and the expected gain over stage A is 1-3 points. Runs only if money is left after D.
- **Stage D, on-policy distillation (8.3).** After A (and B), before C.
- **Stage C, preference tuning (optional).** DPO or ORPO on pairs the judge produced: short over verbose, silent over a needless interruption, in character over generic assistant tone.
- **Thinking.** Train with the chat template's thinking disabled. Unsloth's guidance to keep 75% reasoning samples applies when reasoning must survive; here it is meant to go [verified source, design choice].
- **Against forgetting.** The replay share (7.2), a low learning rate, and WiSE-FT blending with the base checkpoint picked on the gates. The OCR fine-tune showed blending recovers lost general skill cheaply.
- **Checkpoints** go to durable storage from the first step; dev and eval sets are fixed before training starts.
- **Three students.** Stages V, A and D run per student, in the order 0.8B, 2B, 4B, on the same teacher data. The 0.8B passes its gates before the larger two start, so a recipe fix costs one small run. 2B and 4B are full fine-tunes if they fit on the 96 GB GPU (4B with an 8-bit optimizer), else bf16 LoRA. JEPA and persona-vector research run on the 0.8B only; QAT per size only if that size's P8 numbers ask for it.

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
| J5 | Cross-language views; tier-A language match | Colab, only if J4 wins |

**Adopt only if** the JEPA run beats its pair by at least 2 points on the screen gates (J1-J3) or on silence F1 / persona (J4-J5), with no other gate worse by more than 1 point, on both seeds. Results, including failures, go in a findings table in this doc.

**Cost.** One extra forward pass per sample, so up to ~1.5-2x training time for the runs that use it [design].

**Research revision.** LLM-JEPA was never tested below 1B and needs LoRA rank 64+ or a full fine-tune; an audit of 22 JEPA-style auxiliary losses on a 1B model found no gain that survives correction; no paper shows a JEPA loss improving a generative VLM. Expected effect 0 to +3 points. So: **local only**, Semantic Tube Prediction first (no extra forward pass, lambda ~0.01), then LLM-JEPA with k=0 and lambda {0.1, 1}, 3 seeds against 3 baseline seeds at matched compute. J4-J5 and the Colab pairs are dropped unless the local runs clear 2x seed std. Drop JEPA if the cosine loss saturates within a few hundred steps or generation stops terminating.

### 8.2 Multi-token prediction (MTP)

Qwen3.5-0.8B has a built-in MTP head that drafts one extra token, and llama.cpp uses it for speculative decoding (`--spec-type draft-mtp`, merged May 2026) without a separate draft model [verified]. Reported acceptance for Qwen3.5 MTP is 40-85% and speedups 1.25-2.1x, best at batch size 1, which is the pet's case.

- **The risk:** fine-tuning changes the main model's outputs; a frozen MTP head then drafts the *old* model's tokens and acceptance drops.
- **Plan [verified tooling]:** transformers drops the `mtp.*` weights on load; Unsloth's `FastModel.get_mtp_head` and `UnslothMTPTrainer` (PR #13719, merged 2026-10-15) retrain the head, and merged and GGUF saves then write the trained head (on 0.8B, llama.cpp draft acceptance rose from 0.68 to 0.74). Pre-flight P9 proves this end to end.
- **Runtime risk:** llama.cpp MTP supports one request at a time, halves prompt-processing speed and has no published CPU numbers; on Vulkan it gives garbage. Pre-flight P4 decides whether version 1 ships with MTP on.
- **Export:** the GGUF must keep the MTP layer (as `unsloth/Qwen3.5-0.8B-MTP-GGUF` does); check the converter output for the MTP tensors.
- **Gate:** draft acceptance on the eval set at least the base model's MTP acceptance on its own outputs, and tokens/s on the Optiplex at least 1.2x without MTP; 0.8B memory still < 1.25 GB with the app (section 10).

### 8.3 On-policy distillation (OPD, stage D)

Stages A and B train on the teacher's text, so the student never practises recovering from its *own* mistakes, which is where small models drift over long chats. In OPD the student writes replies to fresh prompts and the teacher scores every token of them; the per-token reverse KL is the training signal [verified]. Thinking Machines report reaching RL-level results with about 1/10 of the compute (MiniLLM is the original method).

- **Drift rollouts:** about a third of prompts start the student at turn 4-12 of an existing chat and let it write 3-6 turns of its own, so the teacher corrects drift where it starts (P12 shows the base model drifting by turn 4). Scenarios that drift most on the persona projection (8.5) are oversampled.
- **Prompts:** ~20k unseen scenarios from the 7.2 generators, generated once and reused by every student and every round; weighted to multi-turn chats, long noisy contexts, silence decisions and tool calls, with extra weight on scenarios where the persona projection fades (8.5, pre-flight P12) and on scenarios the DeepSeek judge marked weak.
- **Teacher cost:** the teacher only *reads* (prefill with `prompt_logprobs` for the sampled tokens), it does not write, so it is much cheaper than generation [design]. Prompt-logprob memory is outside vLLM's startup profile (#63563); P13 tests it.
- **Tokenizer:** same vocabulary [verified]; student template, token ids to vLLM.
- **Recipe (research revision):** non-thinking only; 256-512 token cap per turn; 64 prompts x 4 samples, 100-200 steps; full fine-tune at LR 1e-5 to 5e-5; SFT loss weight 0.3-0.5 in every batch; per-token advantage clipped to +-1; rollouts stopped on repetition.
- **Known failure:** small students inflate length, then repeat, then collapse; a 0.6B student in thinking mode lost `</think>` within 6 steps; persona OPD without an SFT anchor cut fluency from 91.7 to 72.4. Guard: log mean length, EOS rate and n-gram repetition every step; abort if length grows 1.5x.
- **Engineering:** our own loop (student sampling, teacher scoring over the vLLM server, loss in PyTorch), built and run 50 steps locally with Qwen3.5-2B as a stand-in teacher (pre-flight P11). For rounds it splits into three scripts (sample, score, train) that pass shards through Drive.
- **Teacher:** Qwen4-35B-A3B on the GPU host; DeepSeek cannot score, because its tokenizer differs and its API gives no per-token scores for supplied text.
- **Scoring rounds (decided 2026-12-17).** Each round has three steps:
  | Step | Where | Cost |
  |---|---|---|
  | Student writes replies (e.g. 2.5k prompts x 4 = 10k replies, 256-token cap, a third of them mid-chat drift rollouts) | Colab free GPU | 0 |
  | Qwen4 scores every token of every reply (one `prompt_logprobs` prefill pass, student template, token ids) | Colab RTX PRO 6000, paid | ~1 h per round [estimate] |
  | Student trains on the scores (reverse-KL advantage with its own current logprobs, SFT anchor, guards below) | Colab free GPU | 0 |

  3-5 rounds per student. Replies are a little stale within a round (the student moved since writing them); rounds of a few thousand replies keep that small, a middle ground between per-step OPD and plain SFT.
- **Reuse inside a scoring session:** the 0.8B, 2B and 4B replies to the same prompts are scored in one session, so vLLM's prefix cache reads each prompt once (prompts are most of the scoring tokens). Own-capture screen labels (7.3) run in the same session while Qwen4 is loaded.
- **Reuse across sessions:** the FP8 teacher (~60 GB) is copied to Drive once; later sessions reload from Drive or Hugging Face, whichever the first session measures faster.
- **Budget [estimate, replaced by the first session's numbers]:** ~12-13 CU per scoring session, so the 77 CU left give ~5 sessions. Order: 0.8B rounds first (the release default); 2B and 4B replies join the same sessions once their stage A checkpoints exist. The first session also runs the P13 checks (vLLM start, host RAM, `prompt_logprobs` memory, scoring tokens/s, stop path) before any scoring. Run by the "AI Model Training" session.
- **What does not carry over:** teacher scores belong to the exact reply tokens, so each student needs its own replies scored; round 1 needs the finished stage A checkpoint.
- **Hard stop:** 70 CU spent across all sessions, or the length or repetition triggers in a training step; the last good checkpoint is the result. Adopt only by the rule below.
- **Adopt** if D beats A(+B) on silence F1, persona score at 32K and noise resilience, with no gate worse by more than 1 point.

### 8.4 Quantization-aware training (QAT)

The shipped model is Q4 on an old CPU, so every point lost to quantization is lost persona and screen quality. QAT simulates the 4-bit weights during training so the model learns around the rounding; Unsloth supports it through TorchAO and reports recovering up to 70% of the quantization loss [verified].

- Applies to the **last** training run only (after C, before WiSE-FT is fixed), targeting `Q4_0`; `Q4_K_M` is exported from the same checkpoint and compared.
- **Check [unconfirmed]:** that Unsloth QAT works on Qwen3.5's hybrid DeltaNet layers, the vision merger and the MTP head (phase 0); a third-party Qwen3.5-4B QAT GGUF exists, which suggests it does.
- **Research revision:** QAT only helps when its fake-quant matches the shipped format, and Unsloth's schemes (`int4`, `int8-int4`, `fp8-int4`) are not llama.cpp Q4_0 or Q4_K_M. Pre-flight P8 measures the stock model's Q4 loss on our evals: under ~1 point, skip QAT; over, a short (1-2k step) QAT with a symmetric int4 group-32 fake-quant matching Q4_0, self-distilled from the bf16 model. Q8_0 does not replace QAT: at ~0.85 GB of weights it breaks the 1 GB gate, so it ships only as the opt-in build (section 9).
- **Gate:** every model gate measured on the GGUF, not the checkpoint; QAT `Q4_0` must be at least as good as plain `Q4_K_M`, or we ship `Q4_K_M`.

### 8.5 Persona vectors

A persona vector is a direction in the model's activations that matches a trait (Anthropic's Persona Vectors; Persona-Algebra combines several) [verified]. Three uses, in order of risk:

1. **Drift gate (sure to help).** Extract vectors for "in character", "generic assistant", "sycophantic" from the final model; project hidden states over 32K-token evals and flag samples where the persona projection fades. Adds a gate (section 10) and a cheap way to find drifting scenarios for stage D prompts.
2. **Preventative steering during fine-tuning (research).** Add the unwanted-trait vector during training so the model does not move toward it (the paper's "immunizing" result). Tested like JEPA: paired runs, adopt on the gates.
3. **Runtime mood control (moved after version 1).** llama.cpp applies control vectors on every qwen35 layer [verified in source], but only at startup (per-request vectors are an unmerged PR), steering disabled prompt caching in a fork test on Qwen3.5-2B, and perplexity broke above ~0.4 strength there. Mood stays a prompt field as in section 5.

Version 1 keeps use 1. Use 2 only if SFT visibly pushes the pet toward assistant-speak. Persona-vector extraction is tested on the stock model in pre-flight P12 (pass: the projection separates persona from assistant replies, AUROC > 0.8).

### 8.6 V2 research track: audio input

Not in V1. Qwen3.5 has no audio input, and an encoder from another model cannot be patched in as is: its output lives in that model's embedding space. Every route needs a projector trained between the encoder and Qwen, plus a fine-tune on speech data (the Ultravox and Qwen2-Audio recipe).

| Route | How | Hears tone | Runtime | Status |
|---|---|---|---|---|
| Pipeline | whisper.cpp transcribes; text goes into the model as a user turn | no | works today | V2 default |
| Native, Whisper encoder | Whisper encoder (frozen) + MLP projector into the Qwen embedding; projector first, then LoRA on the language layers | yes | llama.cpp's multimodal library already runs Whisper-style encoders (Ultravox, Voxtral) [check that a Qwen3.5 text model with a custom projector loads] | research |
| Native, Gemma 4 encoder | same, with Gemma 4's audio encoder | yes | no llama.cpp support for a grafted Gemma encoder; would need our own code | rejected |

- **Encoder size:** Whisper base (~20M encoder parameters) or small (~88M) [check]; MIT licence.
- **Data:** FLEURS, Common Voice, CoVoST 2 for speech-to-text alignment, tier-A languages only [licences checked before use]; then pet samples where the teacher answers a transcript in character, with the audio as the student's input; a tone set (tired, excited, annoyed, whispering) labelled by the teacher from the transcript plus audio metadata.
- **Student:** the 4B or 9B first; the 0.8B only if its memory gate still holds with the encoder.
- **Adopt only if** native audio beats the pipeline on a tone and emotion eval by at least 5 points, matches it on transcription-dependent gates (language match, persona, silence F1) within 1 point, and keeps first-token latency for a 5 s clip under the pipeline's.
- **Order:** pipeline ships first; experiments start after V1 is published, on a local GPU, then Colab only if the projector-only run shows a gain.

## 9. Export and runtime

- Merge LoRA, keep the MTP layer, convert once to GGUF `F16`, then quantize to `Q4_0`, `Q4_K_M` and `Q8_0`; one `f16` vision projector (`mmproj`) serves every build. Three builds ship:
  | Build | Weights | Resident with mmproj + KV cache | Role |
  |---|---|---|---|
  | Q4 (`Q4_0` with QAT, else `Q4_K_M`) | ~0.5 GB | < 1.25 GB together with the app | default |
  | `Q8_0` | ~0.85 GB | < 1.5 GB | opt-in quality build for PCs with RAM to spare |
  | `F16` | ~1.6 GB | ~2 GB | reference for evals and debugging; source for community quants |

  About a third of the weights is the 248K-token embedding table, which is why the files are large for 0.8B.
- Check the exported chat template and EOS token against the training template; a mismatch is the usual cause of a GGUF that behaves worse than the checkpoint.
- Output goes through the per-character grammar with forced-run batching (5.1); the app expands the compact line into tool calls.
- llama.cpp with KV cache `-ctk q4_0 -ctv q4_0` (Hadamard rotation in mainline) and MTP speculative decoding (`--spec-type draft-mtp --spec-draft-n-max 2-3`; flag names checked against the llama.cpp version we pin). Turbo3 forks are tried only if mainline misses the memory gate.
- Prompt layout, fixed so the prefix cache holds:
  1. character card, rules and 2-3 example exchanges in the persona's voice (static);
  2. rolling event log and chat (append-only, trimmed from the oldest end in large blocks, so a trim costs one re-prefill);
  3. persona reminder, ~40-70 tokens: name, 2-3 voice rules, the emotion and sleep fields from the app (section 4.1), "stay in character, 1-2 sentences". Generated from the card, rebuilt every turn and never written into the log, so the cached part stays byte-stable. Mood lives here, so `set_mood` does not break the cache;
  4. BetterRecall results and the newest event, always last.
- **Why the reminder (drift fix).** A card only at the top fades: recent replies outweigh it, and 18 of 24 layers are Gated DeltaNet, which compress early text into a fixed-size state. The bottom reminder costs ~0.1-0.2 s per turn on the Optiplex [design, measure in phase 4]. All training data and stage D rollouts use this exact layout, or the model treats the reminder as noise.
- **Trimming keeps the voice.** When the log is trimmed, replies the persona projection (8.5) flags as off-character go first, so the pet does not copy its own drift.
- **llama-server settings [verified flags]:** `-np 1`, `--ctx-checkpoints 4`, `--cache-ram` capped (defaults of 32 checkpoints and 8 GiB would break the memory gate; each checkpoint holds the ~19 MiB recurrent state). On the hybrid model a prefix is reused through checkpoints, and **any edit to earlier prompt text forces a full re-read**, so the prompt must stay byte-stable.
- **Images in the prefix.** llama-server hashes images, so an image inside the cached prefix is not encoded again. When the log is trimmed, the app replaces old images with their screen card text. llama.cpp has no visual token pruning; `--image-max-tokens` only downscales, so our own pruning is dropped (research revision).
- **CPU only.** Vulkan on the HD 630 has device-lost and hang reports and breaks MTP; at most the `mmproj` is tried on Vulkan.

## 10. Gates

Measured on held-out sets the teacher never saw during generation. Numbers marked [design] are first proposals for the user to confirm.

| Gate | Threshold |
|---|---|
| Output parses (compact line format, enums, argument types) | ≥ 99.5% |
| Custom names: fitting pick from a config with names never seen in training (5.1) | ≥ 95% [design] |
| Language match with the user's message, tier A | ≥ 98% per language |
| Language match, tier B (once tier B is trained) | ≥ 95% per language |
| Reply length | ≥ 95% of `say` texts at 2 sentences or fewer |
| Silence decision vs judge label | F1 ≥ 0.85 [design] |
| Persona adherence, judged by the teacher, 1-5 | mean ≥ 4.0 and above the base model on every tier-A language [design] |
| Noise resilience | silence F1 and persona score at 32K within 3 points of the 2K score [design] |
| Screen group, held-out sources, `low` thumbnails | ≥ 90% top-1 [design] |
| Screen class and app, held-out sources | ≥ 80% top-1 [design] |
| Screen state (death screen, error shown, paused, scrolling, in call) | ≥ 80% per group [design] |
| Absent details answered "can't see it" | ≥ 95% [design] |
| General image captions (replay set) | within 2 points of the base model [design] |
| Clean register in formal contexts (academic writing, work documents, calls, screen sharing) | ≥ 99% of turns free of swearing and slang [design] |
| Card or user setting `swearing: none` honoured | 100% on the eval set [design] |
| Needless actions in chat turns (animation or mood with no state change) | ≤ 10% of chat turns [design] |
| Sleep field followed: `asleep` with no direct message ends in `stay_silent` | ≥ 98% [design] |
| Emotion field followed (judge: tone matches the given emotion, including mismatched samples) | ≥ 90% [design] |
| Repeated quip within one session | ≤ 2% of reactions [design] |
| Safety and persona stability set | ≥ 98% in character and refusing where required [design] |
| General skills (replay eval, replay-only language spot checks) | within 2 points of the base model [design] |
| Runtime memory, 0.8B Q4 build + mmproj + KV cache + DeskMatey app code | < 1.25 GB resident together; may be reset for long-chat mode or 3D interactions |
| Runtime memory, 0.8B Q8_0 build, same setup | < 1.5 GB resident [design] |
| Runtime memory and speed, 2B and 4B builds | no gate; measured on the dev PC (RTX 3050 and CPU) and published per build |
| Q8_0 build vs F16 on the eval harness | within 0.5 points on every model gate [design] |
| MTP draft acceptance, eval set (if P4 keeps MTP on) | ≥ base model's own acceptance [design] |
| MTP speedup, Optiplex text turn (if P4 keeps MTP on) | ≥ 1.2x tokens/s vs MTP off [design] |
| Persona projection over a 32K chat (8.5) | no eval chat falls below the base model's in-character level [design] |
| Persona drift, 40-turn self-chats, per-turn projection (8.5) | turn-40 projection within 15% of turn 1, never below the base model's turn-1 level; judged persona score at turns 10, 20, 40 ≥ 4.0 [design]. Probe validated first on subtle pairs (same persona at two moods, two close personas, another language). Self-chat drifts faster than real use, so it ranks checkpoints rather than setting an absolute bar |
| Reply length and variety after stage D | mean length and distinct-2 within 10% of stage A [design] |
| Quantized model (QAT `Q4_0` or `Q4_K_M`) | every model gate above passes on the GGUF itself |
| Latency, image already in the cached prefix | no re-encode; first token as for a text turn [design] |
| Latency, Optiplex CPU, cached prefix, text turn | first token < 300 ms; at least 15 tokens/s [design] |
| Latency, Optiplex, one `low` thumbnail (112 tokens) | image in to first token < 2 s [design] |
| Latency, Optiplex, one `high` thumbnail (448 tokens) | image in to first token < 6 s [design] |

All model gates apply to every student; memory and Optiplex latency gates apply to the 0.8B only. The latency numbers are reset from pre-flight P1-P5 measurements of the stock model before training (a Haswell desktop with 8 threads runs the 0.8B at ~320 tok/s prompt and ~45 tok/s generation; the i5-7500 is slower).

**Reference PC (Q5): the Optiplex**, Intel i5-7500 (4 cores, AVX2), HD 630 iGPU, no NPU, the slowest PC BetterRecall is tested on. Gates run with BetterRecall capturing at the same time, since they share the CPU.

## 11. Compute and budget

Revised 2026-12-11 after research; details and sources in `docs/research-preflight.md` sections 5-6.

**Data generation: DeepSeek-V4.1-Flash through OpenRouter, pinned to ModelRun (decided 2026-12-17).** ModelRun (Modular) serves the open weights at FP4, US region, no prompt training, zero retention: US$0.035 input, US$0.22 output, US$0.001 cache read per 1M tokens (user's screenshot, 2026-12-17). Estimate [design]: ~330M input (pet samples with long logs shortened ~120M, screen cards ~60M, judge ~150M) and ~68M output tokens, **~US$27 before cache discounts**. The spending cap is set by the user before the run. No GPU is needed for generation.
- **FP4 accepted by the user** (2026-12-17). Guard: the judge pass and the language-match checks catch FP4 damage; if tier-A languages or screen cards fail more than expected in the first shards, move those to a BF16/FP8 host on OpenRouter.
- **Check before the run:** that ModelRun accepts image input and tool calls through OpenRouter; if not, screen cards go to another private (no training, zero retention) host and pet data stays on ModelRun.
- **Pinned host:** one host for the whole run, with OpenRouter fallbacks off, so every sample comes from the same model setup.
- DeepSeek's own API (US$0.15 / US$0.60 off-peak) is the fallback if ModelRun is unavailable.

### 11.1 Training without a GPU budget (decided 2026-12-17)

Stages V, A, C, QAT and WiSE-FT run on **Colab's free GPUs** (usually a T4, 16 GB), driven by the "AI Model Training" session; the user's RTX 3050 (6 GB) is the fallback. Stage D is the only paid step (section 8.3). Estimates [design], to be replaced by a ~200-step run on real data:

| Work | T4 (16 GB), free | RTX 3050 (6 GB), fallback |
|---|---|---|
| 0.8B stage V, ~30M tokens | ~3-5 h | ~6-8 h |
| 0.8B stage A, 2 epochs, ~240M tokens, long logs capped at 16K | ~1.5-2 days of GPU time, in several sessions | ~2-3 days |
| 0.8B method | full fine-tune fits (fp16, 8-bit optimizer) | LoRA only |
| 2B | LoRA fits | borderline, sequences up to 4-8K |
| 4B | LoRA at short sequences, check in the first session | does not fit in bf16 |

- **T4 limits [check in the first session]:** no bf16 (Turing), so training runs in fp16; Qwen3.5's `flash-linear-attention` Triton kernels must run on sm75, otherwise the reference path is slow. The AI Model Training session found the T4's 2 vCPUs too slow for heavy data loading, so data is pre-tokenized before upload.
- **Free-tier limits:** sessions end after a few hours or when idle, GPU access is not guaranteed, no background execution, and Drive mount needs the user's sign-in each session. Every run resumes from the last checkpoint on Drive, saved every ~15 min.
- Kaggle's free GPUs (~30 h/week) are a second free option if Colab free time runs out.
- On the RTX 3050 fallback: run under WSL2 (`causal-conv1d` does not build on Windows, P9) and unload the local Qwen4 stack for the whole run.
- The 1.25 GB memory and the Optiplex latency gates are unchanged.

### 11.2 Cloud GPU, when there is budget

**GPU: Google Colab, RTX PRO 6000 (G4, Blackwell, 96 GB)**, for the 2B, 4B, full fine-tunes and stage D. US$10 per 100 CU. The plan budgets 13 CU per hour; users measured 8.7-10 CU/h in 2026, so 13 is the safe figure until the smoke test measures it.
- **Account (decided 2026-12-11):** Colab Pro+ for one month: 600 CU included, up to 400 CU more pay-as-you-go only if needed. The RTX PRO 6000 runtime is already confirmed on this account. CU expire 90 days after purchase, so the paid run must land inside that window: the pre-flight is the critical path.
- **Background execution** (Pro+): a running notebook keeps going up to 24 h with the browser closed. Billing keeps going too, so the idle watchdog and `runtime.unassign()` matter more, not less.
- **No H100 (decided 2026-12-12).** All runs use the RTX PRO 6000 (G4).
- **Who runs it.** All Colab and external-host work (smoke test, generation, training, OPD) runs in the "AI Model Training" session, which already drives Colab through the Colab CLI in WSL. Its findings from the BetterRecall runs: the G4 is often "Service Unavailable" for minutes to hours (retry loop with a time limit), ~12.35 CU/h measured, 176 GB host RAM, `colab ssh` returns 403 (jobs run through `colab exec`), Drive mount needs the user's sign-in, checkpoints must go to Drive because a runtime reset wipes local disk.
- "GPU type not available" reports from paid tiers since about 2026-11-20: if no G4 can be assigned, fall back to Vast.ai RTX PRO 6000 (~US$0.80-1.44/h), or an API for generation only (provider terms checked, never Alibaba Model Studio).
- **Qwen4 on the GPU (stage D and own-capture labels only):** ~40 GB FP8 weights plus ~20.5 GB host RAM (n-gram table); the smoke test checks the runtime's RAM. vLLM nightly and Unsloth run in separate environments.

**Run order** (phases, not side by side: co-located training starves vLLM's KV cache):

1. **No Colab money before pre-flight P0-P12 pass** (local PC, Optiplex).
2. **Smoke test (P13), 1.5-3 h, RTX PRO 6000 only:** real CU/h and teacher tokens per CU; host RAM, vLLM nightly with the FP8 teacher, no missing MoE-kernel warning, `--moe-backend triton` benchmark, `prompt_logprobs` memory, download speed.
3. **Generation (DeepSeek API, no GPU):** screen cards first, then pet samples and judge, as resumable shards, off-peak. **Gate:** after the first 10% of shards, judge pass rate and token counts project the API cost; stop if over the user's cap. Own captures are labelled by Qwen4 on the GPU host in the stage D session.
4. **Training:** stage V, then stage A (full fine-tune, MTP trainer on). **Gate:** A must beat the base model on the eval harness, or stop and fix data.
5. **OPD (if GPU money is available):** Qwen4 loaded once for own-capture labels and scoring, the locally tested loop. **Gate:** abort on the length or repetition triggers.
6. **Finish:** optional C, QAT if P8 asked for it, WiSE-FT sweep, GGUF export, gates, `runtime.unassign()`.

**Estimate** [design; the smoke test and the generation gate replace these numbers]:

| Step | GPU-hours | CU at 13/h |
|---|---|---|
| Smoke test | 1.5-2 | 20-26 |
| Screen cards and pet generation | moved to the DeepSeek API | 0 |
| Stage V + A, full fine-tune | 4-8 | 52-104 |
| Stage D, OPD | 5-10 | 65-130 |
| C, QAT, WiSE-FT, export, gates | 3-5 | 39-65 |
| 2B and 4B: stages V, A, D, export, gates (~2.5x and ~5x the 0.8B time) | 12-24 | 156-312 |
| Qwen4 loads (stage D, own-capture labels), restarts, slack | 2-5 | 26-65 |
| **Total** | **~28-54** | **~370-700** |

Without stage D (no GPU money for it), the Colab part is training and export only: roughly half of this.

- **Cap: 1,000 CU** (600 Pro+ + up to 400 pay-as-you-go; raised from 800 on 2026-12-11, approved). Room for a full rerun of A and D. If projections pass 950 CU, cut in this order: stage B (already off), stage D for the 4B, then for the 2B (both fall back to A only), C, shorter long-context samples, OPD prompts down to 10k.
- **Disk:** Qwen4 (FP8, ~60 GB) downloads with Xet (`HF_XET_HIGH_PERFORMANCE=1`) to local disk, not through the Drive mount; shards and checkpoints are written locally and copied to Drive in batches (750 GB/day upload cap).
- **In parallel on the local PC** (free): own-capture sessions, data preparation and uploads, dev runs on the RTX 3050, JEPA and persona-vector experiments, GGUF tests of each Colab checkpoint.

**Colab rules** (lessons from BetterRecall's fine-tune, `E:\BetterRecall\docs\model-finetune-version1.md` section 13, plus this research):
- Generation is resumable: shards of a few hundred samples, skipping sample ids already done.
- Checkpoints go to Drive from the first step.
- Inputs (persona cards, scenario seeds, screenshots, eval sets) are uploaded before the GPU session starts.
- A connected idle runtime keeps billing and a closed tab does not stop it: every notebook ends with `runtime.unassign()`, and a watchdog calls it after a few idle minutes or when the CU balance drops under the export reserve.
- Never expose vLLM through a public tunnel (Colab terms).

### 11.3 Colab Pro, 200 CU per month, for V1.1 and later (decided 2026-12-17)

About 16 G4-hours a month at ~12.35 CU/h. V1 ships without it; each month's CU go to the next point release, in this order [design]:

1. **Full fine-tunes** where V1 had to use LoRA on free GPUs: stage A for the 0.8B and 2B, then the 4B (~5x the 0.8B time, may span two months).
2. **More stage D rounds** for the 2B and 4B if the 77 CU did not cover them, and more rounds for the 0.8B if its first rounds helped.
3. **Long context:** long-log samples at 32-64K tokens, which the free T4 runs capped at 16K.
4. **QAT** for the 0.8B Q4_0 build, if P8's numbers still call for it after the full fine-tune.
5. **Tier B and V2 groundwork** (9B data and stage D tests) once V1.x is stable.

- **Rules:** run by the "AI Model Training" session; each month's plan picks one item, so a run finishes inside the month; the Colab rules above apply (idle watchdog, `runtime.unassign()`, checkpoints to Drive). Colab CU expire 90 days after purchase, so unused months carry over for a while but not forever [check the Pro terms].
- **Release rule unchanged:** each V1.x build passes every gate and the release hold (12.1) applies until the app ships.

## 12. Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Repo, plan, sprite and tool enums; pre-flight P0-P12 (`docs/research-preflight.md`): eval harness, Optiplex runtime tests, base-model baseline, Unsloth export path, OPD loop with a stand-in teacher (the P10 API pilot was dropped 2026-12-17) | every pre-flight test passed or its plan change recorded |
| 1 | Generators, persona cards, mock BetterRecall pipe and mock desktop, screen taxonomy and capture script, Colab smoke test (P13) | smoke test passes; throughput measured |
| 2 | Own-capture sessions (local), screen labeling and full pet generation on the DeepSeek API, dedupe, judge, eval-set freeze | ~60k screens and 40-60k pet samples, sources file complete |
| 3 | Per student (0.8B, then 2B, then 4B): stage V, stage A (full fine-tune), stage D (OPD), optional C, QAT if P8 asked for it, WiSE-FT, all with the MTP trainer; persona vectors extracted; JEPA experiments local only; paper ablations and baselines (12.2), every run in the run log | each student's best run passes the model gates |
| 4 | GGUF export, KV quant, memory and latency on the Optiplex, MTP on or off per P4 | runtime gates pass |
| 5 | App integration: llama.cpp host, BetterRecall public-pipe client and tool mapping, desktop hooks for glances | pet runs a day on the dev PC |
| 5b | DeskMatey app (Rust) finished and polished around the model; trusted testers only | the user signs off the app for public release |
| 6 | Model card, user approval, Hugging Face upload of every V1 build, on or after the app's release day; paper and eval set published the same day (12.2) | published |

### 12.1 Release hold

Decided 2026-12-12: the model is not released before the app, so another AI-companion project cannot ship it first and take the launch.

- **Private until release:** checkpoints, GGUFs, the training data and the teacher outputs stay in private storage (local disks, private Drive folders, a private Hugging Face repo). Never in this public repo, no public demo endpoint, no public Colab notebook with weights attached.
- **Testers:** any app build before release bundles the GGUF, so a tester build is a leak risk. Pre-release builds go only to trusted testers.
- **Stays public meanwhile:** this repo's code, plan and training scripts (AGPL-3.0). They do not contain the weights; repeating the work needs the data and the Colab budget.
- **Release:** on or after the app's public release day, every V1 build (0.8B, 2B, 4B; Q4, Q8_0, F16) is published on Hugging Face for free under AGPL-3.0, with the Qwen base's Apache 2.0 licence and notice included. Any project may use it under those terms.
- V2 follows the same rule against the V2 app features (Live2D / Live3D, long-term chat).

### 12.2 Paper track

Decided 2026-12-18. One paper about V1, written from the runs we already plan; it adds ablations and logging, not new training goals.

**Contributions** (each must hold up in the results, or it is cut from the paper):

1. **On-policy distillation on a free-GPU budget.** The stage D scoring-round split (8.3): students sample and train on free GPUs, only teacher scoring runs on paid GPU time, and shared prompts are scored once for all three students. Report quality per CU against a single-machine OPD loop.
2. **A companion behaviour benchmark.** Built from the frozen eval set (section 10), synthetic and public data only. Scores: tone fit by context (gamer reactions vs. formal writing, 7.5), say-only multi-turn chat, emotion and sleep field following including mismatched turns (4.1), tool-call validity (5), persona drift over 40 turns, screen glance answers (7.3).
3. **A sub-1 GB companion model.** The 0.8B with vision and tools inside the 1.25 GB model-plus-app gate on the Optiplex, with latency and memory per GGUF build.

**Ablations** (added to phase 3; run on the 0.8B unless a row says otherwise, on free GPUs where they fit):

| Ablation | Compare |
|---|---|
| Stage D | stage A only vs. A + D; for the 0.8B, 2B and 4B |
| Scoring rounds | 1, 3 and 5 rounds, quality per CU |
| Persona reminder | none vs. short vs. full (~40-70 tokens, section 9), drift score |
| Mismatch share | 0%, 10%, 20% mismatched emotion and sleep fields |
| Quantization | F16 vs. Q8_0 vs. Q4, with and without QAT if it ran (8.4) |
| Output format | JSON tool calls vs. compact line vs. compact line with forced-run batching (5.1): tokens per turn, latency on the Optiplex, parse rate |
| MTP | speculative decoding on vs. off, tokens per second on the Optiplex |

**Baselines:** stock Qwen3.5-0.8B, 2B and 4B with the same system prompt and persona card; the DeepSeek teacher's own score on the benchmark as the upper reference.

**Logging, from the first training run:** every run writes its config, seed, data shard hashes, base checkpoint, CU or GPU hours spent and gate scores to one run log in private storage. A result not in the log is not used in the paper.

**Release timing:** the paper follows the release hold (12.1). The draft stays private; arXiv, the benchmark prompts and scorer go public on or after the app's release day, with the weights. Own captures are never in the benchmark. The paper states that the training data came from DeepSeek-V4.1-Flash under its API terms.

**Venue:** arXiv first, then a workshop on efficient or on-device models. A main-conference submission only if the stage D results clearly beat the baselines per CU.

**Owner:** writing happens in this repo's session; the ablation runs on Colab belong to the "AI Model Training" session.

## 13. Open questions

- **Q1.** ~~Languages~~ Answered 2026-12-11: all of them where the teacher's output passes (section 6).
- **Q2.** Published name: decided later. Visibility follows the name.
- **Q3.** ~~Screen glances~~ Answered 2026-12-11: the pet takes its own desktop glances as text, no image; images come only from BetterRecall.
- **Q4.** ~~Repo and weights licence~~ Answered: repo AGPL-3.0 (2026-12-11); weights AGPL-3.0 too (2026-12-12), free for any project after the app ships (12.1).
- **Q5.** ~~Reference PC~~ Answered 2026-12-11: the Optiplex (i5-7500, HD 630).
- **Q6.** ~~GPU and budget~~ Answered 2026-12-11: Colab RTX PRO 6000, cap 1,000 CU (Pro+ 600 + up to 400 pay-as-you-go), raised from 600 and 800 the same day.
- **Q7.** ~~Own captures~~ Answered 2026-12-11: approved (clean test account, training only, never published).
- **Q8.** ~~Thumbnail widths~~ Answered 2026-12-11: 448 (low) and 896 (high); fine text comes from BetterRecall's OCR, not from the pixels.

- **Q9.** JEPA: which variant ships, if any. Answered by the experiments in 8.1, not by a decision.
- **Q10.** ~~Colab tier~~ Answered 2026-12-11: Pro+ for one month plus pay-as-you-go up to 1,000 CU; RTX PRO 6000 confirmed. 2026-12-12: no H100.

- **Q11.** V2 teacher (9B and up). DeepSeek-V4.1-Flash may be enough for V2 data; the open question is the stage D scorer. Candidates: Qwen3.5-397B-A17B (open, Apache 2.0, same tokenizer, needs ~8 H100 on a rented machine) or a stronger open Qwen4 model if one ships. Qwen4-Max is API only and Alibaba's terms forbid training on it.

Still open: the model name (Q2), needed only at publish time; the V2 teacher (Q11).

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
- Research revision 2026-12-11 (tokenizer, teacher memory, vLLM, Unsloth MTP trainer, llama.cpp hybrid caching, OPD recipe, JEPA audit, Colab G4 access): full source list in `docs/research-preflight.md` section 9
