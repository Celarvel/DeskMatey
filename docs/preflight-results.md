# DeskMatey pre-flight results (dev PC, 2026-12-11/12)

Overnight unattended run of the pre-flight tests from `docs/research-preflight.md` section 4 that run on the dev PC, plus teacher-free data preparation. No teacher calls: the local Qwen4 was not used for data or scoring.

- **GPUs:** RTX 3050 capped at 95% and RX 6600 capped at 80% through `Scripts\gpu_governor.py`, which suspends the job for part of each second when the adapter runs over the cap. Peak RTX 3050 VRAM was 5.8 of 6.0 GB (P11).
- **RTX 3050 borrowing:** borrowed from the Local LLM stack for P9-P12 and P7 using the documented gate procedure: gate check, `model unload`, `stop wake-proxy`, then `start wake-proxy` afterwards.
- **Raw results:** `results/preflight/` in this repo (copied from the run folder).
- **Stock files:** `Qwen/Qwen3.5-0.8B` and `unsloth/Qwen3.5-0.8B-MTP-GGUF` (F16 converted from BF16), llama.cpp b12977 (official Vulkan build), Unsloth 2026.12.7 on torch 2.11 cu128.

## Summary

| Id | Test | Result | Decides |
|---|---|---|---|
| P0 | Eval harness | **Built**: 200 pet items (17 languages, 44 must-be-silent, deterministic scorer) + 300 held-out rendered screens (39 taxonomy rows) + judge rubric | harness runs on any GGUF through llama-server |
| P2 | Memory, CPU, 32K q4_0 KV, ctx-checkpoints 4, cache-ram 256 (dev-PC proxy) | **Over budget**: 1,108 MB resident text-only, 1,391 MB with mmproj (F16, CPU) | must shrink before the Optiplex run, see below |
| P3 | Append-only, 8 turns on a 20K prefix | **Pass**: 19 tokens reprocessed per turn after the first | prefix reuse works with checkpoints 4 |
| P4 | MTP on CPU, 4 threads, Q4_0 | **MTP slower**: 82.7 tok/s off; 63.8 / 54.7 / 50.2 with draft 1 / 2 / 3; acceptance 48% / 34% / 24%; output identical | MTP off unless the Optiplex or the trained head changes this |
| P5 | Image encode, CPU 4 threads, 1080p input | 267 ms at 112 tokens, 1,437 ms at 448, 4,452 ms at 1,024 | 448 and 896 thumbnails both fit the < 2 s / < 6 s latency gates if the Optiplex is under ~3x slower |
| P6 | KV cache quality, F16 weights | q8_0: KLD 0.0015, top-1 97.5%; q4_0: KLD 0.013, top-1 93.3%. Passkey recall at 16K and 30K, 5 depths: **10/10 for f16, q8_0, q4_0** | q4_0 KV kept |
| P7 | Base model on the harness | **About zero**: F16 passes 3% (6/200), valid tool format 23.5%, silence F1 0.0; screens 50% group, 11% class | the stock model cannot do the job; training has to close the whole gap |
| P8 | Weight quants vs F16 (KL) | Q8_0 KLD 0.003 (PPL +0.04%); Q4_K_M 0.036 (+1.9%); **Q4_0 0.075 (+12.1%)**; multilingual: 0.0035 / 0.047 / **0.094 (+13.3%)** | Q4_0 loses ~2x Q4_K_M: QAT for Q4_0, or ship Q4_K_M |
| P9 | Unsloth dry run, export path | **Pass**, end to end | export path proven |
| P11 | OPD loop, 50 steps, Qwen3.5-2B stand-in teacher | **Pass**: no collapse | loop ready for Colab |
| P12 | Persona vector, JEPA J0 | **Pass, easy test**: AUROC 0.997 on cat vs plain assistant; J0 trains and still terminates | drift curve is the useful result; gate needs subtler personas; J0 rerun with held-out measurements |

Not run here: P1 (Optiplex), P10 (API teacher pilot), P13 (Colab). P2 to P5 also need their real Optiplex numbers; the dev-PC numbers above are upper bounds on speed.

## P2: memory over budget

With `-c 32768 -ctk q4_0 -ctv q4_0 --ctx-checkpoints 4 --cache-ram 256`, the CPU-only server peaked at **1,108 MB** resident after an 8K prompt, and at **1,391 MB** with the F16 mmproj after one image. Windows working set includes the mapped model file (Q4_0, 521 MB).
- Levers, in order: `--cache-ram 0` or 64 (it reserves up to 256 MiB); mmproj Q8_0 (the F16 projector is 205 MB); a shorter context (16K halves the 108 MiB q4_0 KV); `--no-mmap` to see which pages are really private.
- The figure counts the memory-mapped model file, so it overstates private memory; the `--no-mmap` run is the right check.
- Re-measure on the Optiplex (P2 proper) with these settings before any training decision.

## P4 and P9: MTP

- On this CPU with 4 threads, stock MTP lowers speed at every draft length. Acceptance on the stock model is 48% at draft 1, under the 68-74% reported for the trained head.
- After P9's MTP training on toy data, the P9 Q4_0 drafted 44 tokens with 30 accepted (68%) and ran at 45.1 tok/s against 39.2 tok/s for the stock Q4_0 at draft 2. That was on a short prompt and is not comparable with the P4 numbers.
- Decision input: keep training the MTP head (cheap), but ship MTP off unless the Optiplex P4 run shows a speedup of at least 1.2x.

## P8: quantization

| Build | wiki KLD | wiki PPL ratio | wiki top-1 same | multi KLD | multi PPL ratio |
|---|---|---|---|---|---|
| Q8_0 | 0.0029 | 1.0004 | 96.5% | 0.0035 | 0.999 |
| Q4_K_M | 0.0358 | 1.019 | 90.0% | 0.0469 | 1.043 |
| Q4_0 | 0.0750 | 1.121 | 86.2% | 0.0943 | 1.133 |
| Q4_0 + q4_0 KV | 0.0865 | 1.139 | 85.1% | 0.1042 | 1.139 |

wikitext-2 test, 12 chunks of 2,048; multi = Tatoeba zh/ja/ko/ru, 8 chunks. Q4_0 loses about twice what Q4_K_M loses, and more on non-Latin text. Per plan section 8.4: QAT to Q4_0 is worth testing, otherwise ship Q4_K_M (+28 MB).

## P9: Unsloth export path

- LoRA r16 on vision and language layers loaded at 1.66 GB VRAM; 60 SFT steps at batch 8 peaked at 2.65 GB and ran 2.6 min.
- Response-only mask: a 448x252 thumbnail is **112 image tokens** (confirms the plan's arithmetic), **0 of them trained**. The trained span starts at the empty `<think>\n\n</think>` block the template puts in non-thinking replies.
- MTP: `get_mtp_head` + `UnslothMTPTrainer` trained the head (step-0 top-1 0.65 to 0.97 in 30 steps on toy data). The merge holds the 15 `mtp.*` tensors, and the GGUF holds the full `blk.24` MTP layer (15 tensors, same as the stock MTP GGUF).
- `convert_hf_to_gguf.py` (b12977) with `--mmproj` writes the projector; Q4_0 quantizes, loads in llama.cpp, answers about an image and drafts with `--spec-type draft-mtp`.
- **Environment notes:**
  - Unsloth runs on Windows with `triton-windows`.
  - `flash-linear-attention` 0.6.1 installs and works on CUDA.
  - `causal-conv1d` does not build on Windows, so the reference kernel is used (slow; Colab on Linux has both).
  - b12977's converter writes fused `attn_qkv_gate` / `ssm_beta_alpha` tensors, unlike the stock Unsloth GGUF; both load.

## P11: OPD loop

The student is 0.8B with LoRA r16 on the RTX 3050. The teacher is Qwen3.5-2B in fp32 on the CPU. Each step samples 8 prompts x 2 samples x up to 128 tokens; the loss is sampled-token reverse KL (advantage = log p_T - log p_S); LR 5e-5. 50 steps took 124 min.

| | first 5 steps | last 5 steps |
|---|---|---|
| reverse KL | 0.444 | 0.212 |
| mean length (tokens) | 34.0 | 33.1 |
| distinct 3-grams | 0.968 | 0.975 |
| EOS rate | ~0.95 | ~1.0 |
| valid tool format | 0.31 (step 0) | ~0.6 |

- No collapse: length flat, no max-length runs, repetition steady.
- **Alignment:** vocabularies are identical, and the chat-template token ids are identical for student and teacher (the real Qwen4 teacher's template differs; score in the student's template, as planned).
- **Found:** fla's Triton kernels reject CPU tensors. A CPU-side teacher must take the torch reference path; the script patches this.
- The step time (~2.5-4 min) is dominated by the student's backward through the reference causal-conv1d path and the CPU teacher. On Colab with vLLM scoring, this is not representative.

## P12: persona vector and JEPA J0

**Persona vector**
- The 0.8B wrote 160 replies, half as a cat persona and half as a plain assistant. Each reply was re-encoded under one neutral context.
- Held-out AUROC is 0.991-0.997 on layers 8-16; the best is layer 11. **Pass** (> 0.8).
- In a 12-turn self-chat, the base model's persona projection falls from 0.42 to about 0.23 by turn 4 and stays there. This is the drift the gate is meant to catch, and it shows in the base model already.

**Limits of this test**
- Cat persona vs plain assistant differ strongly in style, so AUROC 0.997 is an easy case. The gate has to separate subtler pairs before it can be trusted: the same persona at two moods, two close cat personas, the persona in another language, and the persona drifting towards assistant phrasing turn by turn.
- The drift curve is the more useful result: the base model already loses about half its projection within four turns.

**JEPA J0**
- CE + 0.5 x (1 - cos) on last-token states of situation and action views, through `FastVisionModel` with LoRA on vision and language, gradient checkpointing and response masking.
- The loss trains and peak VRAM is 2.2 GB. Cosine rises from 0.10 to 0.5-0.73 without saturating, and generation still ends with `<|im_end|>`.
- Mechanics only, text views only. J1-J3 need the screen data, now available.
- **Missing measurements, added to the script for the rerun** (`p12_persona_jepa.py j0`, writes `p12_j0.json`):
  - Training cosine alone cannot tell learning from collapse, since 10 situation types map one-to-one onto 10 actions.
  - **Held-out data:** CE and the measurements below on held-out items of seen types and on 2 situation/action types never trained.
  - **Cosine:** matched vs mismatched action cosine, and the margin between them.
  - **Retrieval:** top-1 retrieval of the right action among the 10.
  - **Collapse check:** mean pairwise cosine of context states; values near 1.0 mean collapse.
  - **Cost:** step time and VRAM for λ 0 vs 0.5.
  - **Seeds:** 3 seeds per setting.
  - **Pass for J0:** with λ 0.5, the held-out margin and retrieval beat λ 0 on all seeds; held-out CE is no worse than λ 0; pairwise cosine stays well under 1.

## P7/P8 on the harness

Stock model, greedy decoding, prompt in the student's own template with tools, thinking off. 200 pet items scored by the deterministic checks only; the judge needs the teacher. 95% Wilson intervals; "vs F16" counts paired items that flipped and gives an exact McNemar p.

| Build | Pass | Valid tool format | Silence F1 | Pass vs F16 (better / worse, p) |
|---|---|---|---|---|
| F16 | 3.0% (1.4-6.4) | 23.5% (18-30) | 0.0 | |
| Q8_0 | 5.0% (2.7-9.0) | 27.5% (22-34) | 0.0 | 5 / 1, p 0.22 |
| Q4_K_M | 2.0% (0.8-5.0) | 18.0% (13-24) | 0.04 (1 of 44) | 2 / 4, p 0.69 |
| Q4_0 | 13.0% (9-18) | 33.5% (27-40) | 0.0 | 21 / 1, p < 0.001 |

- **The stock model cannot do this job.** 77% of F16 replies are plain text with no tool call, and F16 never calls `stay_silent` (0 of 44 must-be-silent items), so silence F1 is 0 (Q4_K_M: one hit, 0.04). Read every row as "about zero": this is the gap training has to close, not a quality ranking.
- **Q4_0 scoring above F16 is not a quality gain.** Decoding is greedy, so this is not sampling noise: the paired flips are one-sided (21 vs 1). Q4_0's error moves the first-token choice between plain text and `<tool_call>` on items that sit at that boundary, and here it happens to move towards the tool format. The KLD numbers (P8) show Q4_0 is the build furthest from F16. At this level the harness measures format luck, so it cannot rank quants of the stock model.
- **What the gates need:** run the harness on the trained model, where scores are far from zero; add sampled runs (fixed seeds, 3-5 repeats at the production temperature) next to the greedy run; report intervals and paired tests, as `p7_baseline.py summary` now does. Quant choice stays with P8's KLD until then.
- **Screens** (448 thumbnail + OCR text, forced-choice JSON, 300 held-out rendered screens):

| Build | Group (7 options) | Class |
|---|---|---|
| F16 | 50.0% | 10.7% |
| Q8_0 | 49.0% | 11.7% |
| Q4_K_M | 42.7% | 12.0% |
| Q4_0 | 50.0% | 9.7% |

  Group accuracy is mostly driven by the OCR text; class accuracy is near zero. The vision gate starts from here.
- `llama-server` with `--mmproj` writes one `ffcache*` WebP temp file per image into its working directory; run it from a scratch folder.

## Data prepared (no teacher)

| Set | Size | Where |
|---|---|---|
| Teacher requests (chat 18,167, events 18,699 of which 62.5% silent, memory 7,559, long context 7,559 at 8-64K tokens, safety 7,359, code-switch 532) | 59,875, all 201 languages, tier A 29,665 / tier B 30,210 | `J:\Agent\projects\deskmatey-data\prompts\` (754 MB, `manifest.json`) |
| Persona card requests | 400 requests for 2,000 cards, 60 original archetypes, each card in 3 languages | `...\prompts\persona_cards.jsonl` |
| Rendered screens with partial cards and known OCR text | 20,000 (39 taxonomy rows, 10 UI languages, 9.8% motion sequences, 8.1% held-out test) | `J:\Agent\projects\deskmatey-data\screens\rendered\` (544 MB) |
| Real screens, GUI-360 test | 7,500 (Word, Excel, PowerPoint; 8% test by task) | `...\screens\public\gui360\` |
| Real screens, AgentNet | 1,498, eval only | `...\screens\public\agentnet\` |
| Replay | 3,000 Aya rows over 70 language codes | `J:\Agent\projects\deskmatey-data\replay\replay.jsonl` |
| Eval | `eval\pet_p0.jsonl` (200), `eval\screens_p0.jsonl` (300), `eval\judge_prompts.md` | repo |
| Languages | 201 with tiers, scripts, quotas | `data\languages.json` (gitignored by `data/*`) |

Every source is in `data\SOURCES.md`. Generators are listed in `Scripts\Scripts.md`.

**Open points from data prep**
- The vision row (15%) is not built: it needs teacher screen cards first.
- Rendered screens carry no redaction marks; the training-data generator must run BetterRecall's redactor or emulate it.
- The BetterRecall OCR pass over GUI-360 and AgentNet images is not done; those images have no OCR text yet.
- Rendered game and video art is simple procedural shapes, and the text banks are small (3-7 phrases per language per pool).
- Training prompts use real app names in window titles; persona cards contain no brands.
- `data\languages.json` is gitignored; un-ignore it if it should be versioned.
