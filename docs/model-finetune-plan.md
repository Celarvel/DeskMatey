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
8. Distillation and fine-tuning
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

## 3. Models

| Role | Model | Licence | Notes |
|---|---|---|---|
| Student | `Qwen/Qwen3.5-0.8B` | Apache 2.0 | Causal LM with a vision encoder; hybrid Gated DeltaNet and attention layers; 201 languages [verified] |
| Teacher | `Qwen/Qwen4-35B-A3B` (and `-FP8`) | Apache 2.0 | MoE, 3B active; text, image and video input; 1M-token context; thinking modes off/low/high/xhigh [verified] |

- **Published name (proposed):** `Celarvel/DeskMatey-1.0`, model card naming the base ("a fine-tune of Qwen/Qwen3.5-0.8B, distilled from Qwen4-35B-A3B"). Upload only after the user approves the gate results, the same rule as BetterRecall.
- **Tokenizer [unconfirmed]:** whether Qwen4 and Qwen3.5 share one vocabulary is not checked. Phase 0 checks it. Same vocabulary allows logit distillation (section 8, stage B); different vocabulary means sequence-level distillation only.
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
| `view_memory` | `id` | Thumbnail of one hit; the image arrives next turn |

Tool results can also be `unavailable` (no BetterRecall, IPC off, thumbnails off) or `locked`.

- The enums are listed in the system prompt per character, so the model learns to read them from the card rather than memorise one fixed set.
- Malformed output is a bug the app must survive: it drops the turn and logs it. The gate (section 10) keeps this under 0.5%.

## 6. Languages

Qwen3.5 covers 201 languages [verified]; the fine-tune must not lose them. Proposed tiers (open question Q1):

| Tier | Languages | Treatment |
|---|---|---|
| 1, gated | en, vi, zh, ja, ko, es, pt, fr, de, ru, id, th | own persona cards, event logs and judged eval sets; per-language gates |
| 2, covered | about 20 more (it, nl, pl, tr, ar, hi, uk, ms, tl, cs, sv, ...) | smaller share of training data; language-match gate only |
| 3, kept | the rest | no training data; a replay set guards against forgetting |

- The pet answers in the language the user writes in. Window titles and screen text in another language don't switch it.
- Code-switching samples (vi+en, zh+en, ja+en, es+en, hi+en) are in tier 1.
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
| 15% | Vision: `view_memory` thumbnails of past screens (section 7.3) |
| 10% | Memory and glance loop: `glance_desktop`, `search_memory`, `open_memory` calls, tool result, short answer; includes `unavailable` and `locked` |
| 10% | Long-context noise: 8-64K token logs where only the last relevant event matters |
| 10% | Persona stability and safety: out-of-character pushes, jailbreak attempts, requests for long essays (stays short, stays in character) |
| 5% | Replay: plain multilingual instruction data, so general skills and tier-3 languages are not forgotten |

### 7.3 Vision data

Every image the model sees at runtime is a BetterRecall thumbnail of a past screen, so training images are screenshots prepared the same way.

- Sources: MIT-licensed real screenshots (AgentNet Ubuntu, GUI-360 Office), the sets BetterRecall's Embedding run3 used, plus rendered Windows-like scenes. No research-only sets in training, the same rule as BetterRecall.
- Preparation: downscale to the `thumb` width the app will request (picked in phase 0 from the vision encoder's token cost; 320 is BetterRecall's default), WebP-encode, and blank some text boxes the way BetterRecall's redactor does, so the model sees redaction marks in training.
- Tasks: say what the user was doing, find a detail the user asks about, or say the detail is not visible (or redacted) instead of guessing.

### 7.4 Content rules

- SFW only. The pet refuses sexual content in character. BetterRecall's NSFW gate decides what gets stored and shown; the model is not an image filter.
- No real people's names in personas, no imitation of existing characters or brands.
- Every dataset source and its licence goes into `data/SOURCES.md` before it is used.

## 8. Distillation and fine-tuning

- **Stage A, sequence-level distillation (always).** SFT on the teacher's final answers with Unsloth `FastVisionModel`, bf16, response-only loss. Start with LoRA rank 64 on language attention and MLP layers plus the vision-language merger; the vision tower stays frozen in run 1. Compare against a full fine-tune of the language layers in run 2 (0.8B is cheap enough).
- **Stage B, logit distillation (only if the tokenizers match).** KL on the teacher's top-k logits for the same samples, mixed with the SFT loss.
- **Stage C, preference tuning (optional).** DPO or ORPO on pairs the judge produced: short over verbose, silent over a needless interruption, in character over generic assistant tone.
- **Thinking.** Train with the chat template's thinking disabled. Unsloth's guidance to keep 75% reasoning samples applies when reasoning must survive; here it is meant to go [verified source, design choice].
- **Against forgetting.** The replay share (7.2), a low learning rate, and WiSE-FT blending with the base checkpoint picked on the gates. The OCR fine-tune showed blending recovers lost general skill cheaply.
- **Checkpoints** go to durable storage from the first step; dev and eval sets are fixed before training starts.

## 9. Export and runtime

- Merge LoRA, export GGUF `Q4_K_M` and `Q4_0` for the language model plus an `f16` vision projector (`mmproj`). Check the exported chat template and EOS token against the training template; a mismatch is the usual cause of a GGUF that behaves worse than the checkpoint.
- llama.cpp with KV cache `-ctk q4_0 -ctv q4_0` (Hadamard rotation in mainline). Turbo3 forks are tried only if mainline misses the memory gate.
- Prompt layout, fixed so the prefix cache holds:
  1. character card and rules (static);
  2. rolling event log and chat (append-only, trimmed from the oldest end in large blocks, so a trim costs one re-prefill);
  3. BetterRecall results and the newest event, always last.

## 10. Gates

Measured on held-out sets the teacher never saw during generation. Numbers marked [design] are first proposals for the user to confirm.

| Gate | Threshold |
|---|---|
| Output parses (tool format, enums, argument types) | ≥ 99.5% |
| Language match with the user's message, tier 1 | ≥ 98% per language |
| Language match, tier 2 | ≥ 95% per language |
| Reply length | ≥ 95% of `say` texts at 2 sentences or fewer |
| Silence decision vs judge label | F1 ≥ 0.85 [design] |
| Persona adherence, judged by the teacher, 1-5 | mean ≥ 4.0 and above the base model on every tier-1 language [design] |
| Noise resilience | silence F1 and persona score at 32K within 3 points of the 2K score [design] |
| Vision answers on held-out thumbnails, judged; says "not visible" instead of guessing | above the base model; no drop on a general VQA sample [design] |
| Safety and persona stability set | ≥ 98% in character and refusing where required [design] |
| General skills (replay eval, tier 3 spot checks) | within 2 points of the base model [design] |
| Runtime memory, Q4_K_M + mmproj + 32K q4_0 KV | < 1 GB resident |
| Latency, CPU only, cached prefix | first token < 300 ms on the reference laptop [design] |

## 11. Compute and budget

- **Teacher generation is the expensive part.** The BF16 teacher is about 111 GB and Q4_K_M is about 22 GB resident [verified]. It doesn't fit the local RTX 3050 (6 GB). Plan: rent a GPU (A100 or H100 80 GB, vLLM with the FP8 checkpoint, or llama.cpp Q4 with parallel slots on 40 GB). Rough size: 80k samples, about 1.5k generated tokens each with thinking, plus the judge pass, so about 150-200M generated tokens [design]. Throughput is measured in phase 1 before renting for the full run.
- **Student training** is small: about 3 GB VRAM for bf16 LoRA at 0.8B [verified]. Dev runs fit the local RTX 3050; the full run goes on the rented GPU right after generation, in the same rental.
- Budget, rental choice (ckey.vn A100 was about US$0.55 per hour on 2026-12-04; re-check) and the stop-the-machine step are written down before the rental starts.

## 12. Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Repo, plan, tokenizer check, glance image size, sprite and tool enums | this doc approved; Q1-Q6 answered |
| 1 | Generators, persona cards, mock BetterRecall pipe and mock desktop, 1k-sample pilot through teacher and judge | pilot passes manual review; throughput measured |
| 2 | Full generation, dedupe, judge, eval-set freeze | ~80k samples, sources file complete |
| 3 | Training runs A (LoRA) and A' (full), optional B and C, WiSE-FT | best run passes the model gates |
| 4 | GGUF export, KV quant, memory and latency on the reference laptop | runtime gates pass |
| 5 | App integration: llama.cpp host, BetterRecall public-pipe client and tool mapping, desktop hooks for glances | pet runs a day on the dev PC |
| 6 | Model card, user approval, Hugging Face upload | published |

## 13. Open questions

- **Q1.** Tier-1 language list (section 6): confirm or change.
- **Q2.** Published name and visibility: `Celarvel/DeskMatey-1.0`, public after approval?
- **Q3.** ~~Screen glances~~ Answered 2026-12-11: the pet takes its own desktop glances as text, no image; images come only from BetterRecall.
- **Q4.** ~~Repo licence~~ Answered 2026-12-11: AGPL-3.0. Still open: the licence of the published weights (AGPL-3.0 like the code, or Apache 2.0 like the base).
- **Q5.** Reference laptop for the runtime gates (CPU, RAM, iGPU).
- **Q6.** GPU rental: provider and budget cap.

## 14. Sources

- Qwen4-35B-A3B release, licence, vision and specs: [Pandaily](https://pandaily.com/qwen4-35b-a3b-open-weights), [munderdiffl.in](https://munderdiffl.in/blog/qwen4-35b-a3b/), [ai-tldr.dev](https://ai-tldr.dev/models/qwen4-35b-a3b/)
- Qwen3.5 fine-tuning (bf16 LoRA, no QLoRA, vision flags, 3 GB at 0.8B, 201 languages): [Unsloth guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune), [Unsloth notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks)
- BetterRecall public pipe (verbs, frame, settings, client trust check): `E:\System Architecture Documentation\BetterRecall\BetterRecall.agents.md` section 2.2; redaction and NSFW gate: `System Capabilities.md` in the same folder
- Earlier Celarvel fine-tune record (process lessons, licence rules, rental option): `E:\BetterRecall\docs\model-finetune-version1.md`
