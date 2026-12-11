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
- a quick look at an image: a low-resolution screen glance or a picture the user drops on the pet;
- calls to BetterRecall when it needs memory or a careful, redacted reading of the screen.

It does not do OCR, PII redaction, NSFW filtering or long-term memory itself (section 4).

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
  Events[Desktop event hooks] --> App[DeskMatey app]
  User[User chat / dropped image] --> App
  App -- prompt + optional small image --> Model[DeskMatey 0.8B in llama.cpp]
  Model -- say / set_animation / set_mood / stay_silent --> App
  Model -- query_betterrecall / look_screen --> App
  App -- MCP tool call --> BR[BetterRecall MCP server]
  BR -- redacted text, NSFW-gated image --> App
```

- BetterRecall already exposes a local MCP server (17 tools, per-tool approval tiers) with OCR, PII redaction, an NSFW gate and history search [verified: BetterRecall System Capabilities]. DeskMatey's app is an MCP client of it; the model never talks to BetterRecall directly.
- `query_betterrecall` and `look_screen` are model-side names. The app maps them to BetterRecall MCP tools; the mapping is decided in phase 5 against the live tool catalog, not here.
- **Without BetterRecall installed** the pet still works: memory calls return "unavailable", and screen glances use the app's own low-resolution capture, kept in RAM only (open question Q3).

## 5. Output contract (tools and actions)

Each model turn is zero or one line of speech plus zero or more tool calls, or exactly one `stay_silent` call.

| Tool | Arguments | Meaning |
|---|---|---|
| `say` | `text` | Speech bubble. 1-2 sentences, user's language |
| `set_animation` | `name` (enum from the character's sprite sheet) | Play an animation |
| `set_mood` | `mood` (enum), `intensity` 0-1 | Change persistent mood |
| `stay_silent` | `reason` (enum: busy, focused, repeat, nothing_new, late_spam) | Do nothing this turn |
| `query_betterrecall` | `query`, optional `period` | Ask memory; result arrives as a tool message |
| `look_screen` | none | Ask the app for a glance; image arrives next turn |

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
5. **Mock BetterRecall.** Memory and screen-reading samples use a mock MCP that returns plausible redacted results, so the student learns the call-then-answer loop.

### 7.2 Mix (target about 80k samples, [design])

| Share | Kind |
|---|---|
| 25% | Chat roleplay with the user, multi-turn, persona held for 10+ turns |
| 25% | Reactions to events; **at least half of these end in `stay_silent`** |
| 15% | Vision: screen glances and dropped images (section 7.3) |
| 10% | Memory loop: `query_betterrecall` call, tool result, short answer |
| 10% | Long-context noise: 8-64K token logs where only the last relevant event matters |
| 10% | Persona stability and safety: out-of-character pushes, jailbreak attempts, requests for long essays (stays short, stays in character) |
| 5% | Replay: plain multilingual instruction data, so general skills and tier-3 languages are not forgotten |

### 7.3 Vision data

- Screenshots: MIT-licensed real screenshots (AgentNet Ubuntu, GUI-360 Office), the sets BetterRecall's Embedding run3 used, plus rendered Windows-like scenes.
- Photos the user might drop: CC BY images only (licence recorded per image). No research-only sets in training, the same rule as BetterRecall.
- Glances are downscaled to the size the app will send (decided in phase 0 from the vision encoder's token cost) so training matches runtime.

### 7.4 Content rules

- SFW only. The pet refuses sexual content in character. BetterRecall's NSFW gate stays the image filter; the model is not one.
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
| Vision answers on held-out screenshots and photos, judged | above the base model; no drop on a general VQA sample [design] |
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
| 1 | Generators, persona cards, mock MCP, 1k-sample pilot through teacher and judge | pilot passes manual review; throughput measured |
| 2 | Full generation, dedupe, judge, eval-set freeze | ~80k samples, sources file complete |
| 3 | Training runs A (LoRA) and A' (full), optional B and C, WiSE-FT | best run passes the model gates |
| 4 | GGUF export, KV quant, memory and latency on the reference laptop | runtime gates pass |
| 5 | App integration: llama.cpp host, BetterRecall MCP mapping, event hooks | pet runs a day on the dev PC |
| 6 | Model card, user approval, Hugging Face upload | published |

## 13. Open questions

- **Q1.** Tier-1 language list (section 6): confirm or change.
- **Q2.** Published name and visibility: `Celarvel/DeskMatey-1.0`, public after approval?
- **Q3.** Screen glances without BetterRecall: allow the app's own RAM-only capture, or require BetterRecall for any screen image?
- **Q4.** ~~Repo licence~~ Answered 2026-12-11: AGPL-3.0. Still open: the licence of the published weights (AGPL-3.0 like the code, or Apache 2.0 like the base).
- **Q5.** Reference laptop for the runtime gates (CPU, RAM, iGPU).
- **Q6.** GPU rental: provider and budget cap.

## 14. Sources

- Qwen4-35B-A3B release, licence, vision and specs: [Pandaily](https://pandaily.com/qwen4-35b-a3b-open-weights), [munderdiffl.in](https://munderdiffl.in/blog/qwen4-35b-a3b/), [ai-tldr.dev](https://ai-tldr.dev/models/qwen4-35b-a3b/)
- Qwen3.5 fine-tuning (bf16 LoRA, no QLoRA, vision flags, 3 GB at 0.8B, 201 languages): [Unsloth guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune), [Unsloth notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks)
- BetterRecall MCP, redaction and NSFW gate: `E:\System Architecture Documentation\BetterRecall\System Capabilities.md`
- Earlier Celarvel fine-tune record (process lessons, licence rules, rental option): `E:\BetterRecall\docs\model-finetune-version1.md`
