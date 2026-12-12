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
| P12 | Persona vector, JEPA J0 | **Pass, easy test**: AUROC 0.997 on cat vs plain assistant; J0 trains and still terminates | drift curve is the useful result; gate needs subtler personas; **J0 rerun: gains on seen types only, no held-out transfer** |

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
- First run: the loss trains and peak VRAM is 2.2 GB. Cosine rises from 0.10 to 0.5-0.73 without saturating, and generation still ends with `<|im_end|>`.
- Mechanics only, text views only. J1-J3 need the screen data, now available.
- **Rerun with measurements** (`p12_persona_jepa.py j0`, `results\p12_j0.json`, 2026-12-12). Setup: 8 situation/action types for training, 2 types held out, 80 steps, 3 seeds, λ 0 vs 0.5, evaluated at step 80.

| Metric | Split | λ 0 (seeds 0/1/2) | λ 0.5 (seeds 0/1/2) |
|---|---|---|---|
| Margin, matched minus mismatched cosine | seen types | 0.060 / 0.022 / 0.032 | 0.146 / 0.129 / 0.116 |
| Margin | held-out types | 0.036 / 0.067 / 0.077 | **0.001 / -0.015 / -0.011** |
| Retrieval top-1 among 10 actions | seen (24 items) | 0.17 / 0.25 / 0.13 | 0.38 / 0.25 / 0.75 |
| Retrieval top-1 | held-out (6 items; 0.5 before training) | 0.5 / 0.5 / 0.5 | **0.0 / 0.5 / 0.0** |
| CE | held-out types | 3.76 / 3.25 / 3.65 | 3.75 / 3.87 / 3.59 |
| Mean pairwise context cosine | seen types | 0.75 / 0.91 / 0.79 | 0.81 / 0.83 / 0.86 |

- **Most of the cosine rise is not specific.** With λ 0.5, the matched cosine reaches ~0.74, but the mismatched cosine reaches ~0.62. The earlier "0.10 to 0.73" mostly moved every context closer to every action.
- **Seen types:** λ 0.5 learns a real margin, 2-5x that of λ 0, and retrieval improves on 2 of 3 seeds.
- **Held-out types:** none of it transfers. The margin goes to zero or below on all seeds, and retrieval falls under the untrained 0.5 on 2 of 3. Held-out CE is about the same (worse on seed 1).
- **Collapse:** no collapse beyond what λ 0 shows. Pairwise cosine stays at 0.8-0.86. The held-out contexts come from two templates, so their ~0.95 is high from the start.
- **Cost:** no extra VRAM (1.9-2.7 GB for both settings) and about the same step time.
- **Verdict:** J0 **fails** its held-out criterion. On toy data (8 types, batch 1, 80 steps), JEPA aligns the situations it trained on and does not generalize. That rules out nothing for J1, which uses real, varied screen and event data, but J1 must pass this held-out margin and retrieval test against λ 0 before JEPA stays in the plan.
- The held-out sets are small (6 items), so retrieval moves in steps of 0.17.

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

  Class accuracy is near zero. Group accuracy may come mostly from the OCR text (not tested: no image-only run). The vision gate starts from here.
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

## Optiplex (P1-P5)

Run 2026-12-12 on the Optiplex (i5-7500, 4 cores / 4 threads, 16 GB, Intel HD 630, no NVIDIA, Win11 IoT LTSC), llama.cpp b12977 official Vulkan build used as a CPU build (`-ngl 0`, `--device none`, haswell CPU backend), stock `unsloth/Qwen3.5-0.8B-MTP-GGUF` files. BetterRecall 0.5.2-beta dev was quit and Chrome closed for the idle runs (CPU idle ~5%). Raw numbers: `results/preflight/optiplex/` (`results.json` for P2-P5 and P8, `p1_idle.txt`, `p1_busy.txt`). The servers ran on the Optiplex and were driven over HTTP through an ssh tunnel from the dev PC (the Optiplex has no Python); the driver was scratch tooling and is not in the repo.

### Summary

| Id | Result | Decides |
|---|---|---|
| P1 | CPU, Q4_0 -t 4: pp512 207 t/s, pp4096 177, tg128 36.9 (idle). BetterRecall busy: 158 / 144 / 24.2 (-24% / -18% / -34%). Q4_K_M is faster than Q4_0 at prompt (249 / 214) and about equal at tg (35.5 idle, 24.1 busy) | latency gates need the busy numbers: ~24 tok/s decode while BetterRecall indexes |
| P2 | **Not yet measured at the real image size.** With a 1080p image (2,056 tokens): 1,067 MB text-only, 1,530 MB with the F16 mmproj (peak working set). Runtime thumbnails are 112 or 448 tokens, so the image numbers overstate real use. Before any image, mmproj adds ~200 MB (1,266 MB with an 8K prompt; 972 MB with `-lm none -c 16384 --cache-ram 0`) | new gate is < 1.25 GB for model + app (2026-12-12); rerun with `--image-max-tokens 448` and an app footprint |
| P3 | **Pass**: 19 tokens reprocessed per turn (turns 2-8), 1.1-1.25 s per turn; the first 20K-token prefill took 578 s (34.7 tok/s) | prefix reuse works with checkpoints 4 |
| P4 | **MTP slower everywhere**: 38.1 tok/s off; 29.6 / 24.4 / 21.2 with draft 1 / 2 / 3 (text). With a 1080p image: 31.7 off; 29.4 / 26.8 / 26.9 | MTP off for version 1 (gate was >= 1.2x) |
| P5 | Image encode, F16 mmproj, 1080p: 475 ms at 112 tokens, 2,382 ms at 448, 8,167 ms at 1,024 (Q8_0 mmproj slower: 560 / 2,849 / 9,159 ms). **Encode alone passes** the gates (112 tokens < 2 s, 448 tokens < 6 s, image in to first token). Estimated first token, idle: ~1.1 s at 112, ~5 s at 448 (encode + prefill of the image tokens); BetterRecall busy likely over 6 s at 448. Not measured end to end | measure time to first token at 112 and 448, idle and busy |
| P8 | Q8_0 weights, 32K q4_0 KV, ckpt 4, cache-ram 256: 1,079 MB peak (Q4_0 1,067, Q4_K_M 1,042). **Not comparable**: llama.cpp repacks Q4_0 (240 MiB) and Q4_K_M (188 MiB) into private memory, while Q8_0 (764 MiB) stays memory-mapped, and Windows keeps only part of a mapped file in the working set (Q8_0 private 585 MB vs Q4_0 827 MB). The Q8_0 file is 312 MB larger than Q4_0 | rerun Q8_0 with `-lm none` for its real cost |

### P1 details (tokens/s, mean over 3 runs)

| Model | Threads | State | pp512 | pp4096 | tg128 |
|---|---|---|---|---|---|
| Q4_0 | 3 | idle | 177.6 | 135.1 | 36.8 |
| Q4_0 | 4 | idle | 207.0 | 176.5 | 36.9 |
| Q4_K_M | 3 | idle | 198.7 | 166.9 | 33.1 |
| Q4_K_M | 4 | idle | 249.1 | 213.9 | 35.5 |
| Q4_0 | 3 | BetterRecall busy | 127.5 | 116.6 | 21.7 (±7.6) |
| Q4_0 | 4 | BetterRecall busy | 158.3 | 144.1 | 24.2 (±3.9) |
| Q4_K_M | 3 | BetterRecall busy | 163.6 | 134.7 | 22.8 (±5.9) |
| Q4_K_M | 4 | BetterRecall busy | 183.8 | 162.4 | 24.1 (±4.6) |

Busy = BetterRecall 0.5.2-beta dev agent, UI and worker running (OCR on CPU, embedder on the iGPU, Whisper base on the iGPU, backlog of ~1,900 captures), total CPU 41-52% before the bench started, Chrome with a YouTube live stream open (13 processes). Idle = BetterRecall and Chrome closed. 4 threads beats 3 at every row; on a 4-core CPU a decode thread competes with BetterRecall's worker when busy (decode drops to 24 tok/s with a large variance).

### P2 peak working set (MB), Q4_0, `-c 32768 -ctk q4_0 -ctv q4_0 -fa on --ctx-checkpoints 4 -np 1`

Peak = `PeakWorkingSet64` after an 8K-token prompt (and one 1080p image with mmproj; the image costs 2,056 prompt tokens at the default token limit).

| Variant | Text only | With mmproj F16 (`--no-mmproj-offload`) |
|---|---|---|
| base (`--cache-ram 256`) | 1,067 | 1,530 |
| `--cache-ram 64` | 1,068 | 1,442 |
| `--cache-ram 0` | 1,067 | 1,440 |
| `-c 16384` | 991 | 1,467 |
| `-lm none` (this build's `--no-mmap`) | 827 | 1,289 |
| `--cache-ram 0 -c 16384 -lm none` | 773 | 1,148 |
| mmproj Q8_0 (base flags) | - | 1,455 |
| Q8_0 weights (base flags) | 1,079 | - |
| Q4_K_M weights (base flags) | 1,042 | - |

- `--cache-ram` has no effect on text-only memory here (the 8K prompt does not fill it); it saves 90 MB with the projector.
- `-lm none` (no mmap) is the biggest lever (-240 MB text-only, -240 MB with the projector). Private memory at the end of the `-lm none` runs is higher than the mapped runs (1,061 vs 827 MB text-only): the mapped runs count file-backed pages in the working set, the no-mmap runs hold the weights as private memory.
- With `-lm none` the working set understates the cost: private memory is 1,061 MB text-only and 1,689 MB with the projector after the 1080p image, so the 827 / 1,289 MB working sets reflect Windows trimming pages, not a smaller footprint. Gate on private memory (commit) or on a run under memory pressure.
- The Q8_0 mmproj does not help (1,455 vs 1,530 MB); the encoder buffers dominate, not the projector file. A shorter image budget (`--image-max-tokens`) would shrink the encoder compute buffer; not measured.
- This b12977 server rejects `--no-mmap`; the replacement is `-lm none` (`--load-mode`).

### P4 details (Q4_0, `-t 4`, `-c 8192`, `--spec-type draft-mtp`)

| Input | Draft | tok/s | prompt tok/s | drafted / accepted | Output identical |
|---|---|---|---|---|---|
| text | off | 38.1 | 167 | - | yes |
| text | 1 | 29.6 | 119 | 54 / 26 | yes |
| text | 2 | 24.4 | 158 | 94 / 32 | yes |
| text | 3 | 21.2 | 158 | 138 / 33 | yes |
| image | off | 31.7 | 57.6 (2,059 tokens, 35.7 s) | - | yes |
| image | 1 | 29.4 | 57.4 | 91 / 68 | yes |
| image | 2 | 26.8 | 56.7 | 141 / 88 | yes |
| image | 3 | 26.9 | 56.9 | 177 / 99 | yes |

Acceptance is 48% at draft 1 on text and 75% with an image, but even 75% does not pay for the drafting cost on this CPU (4 threads, no spare cores). The dev-PC ratios (82.7 off, 63.8 / 54.7 / 50.2) are the same shape.

### P3

Cold prefill is the cost P3 does not gate: the first 20,034 tokens took 578 s (34.7 tok/s, against 177 tok/s at 4K), and decode at that depth was 13 tok/s (37 tok/s at short context). Each app start, server restart or log trim pays it again (the plan says a trim costs one re-prefill); a full 32K prompt would take 15 minutes or more of full CPU, with BetterRecall stopped. Options: a 4-8K working context with older history in BetterRecall memory, and saving the slot state to disk (`--slot-save-path`) so a restart restores it; slot save on this hybrid model is not yet tested.

Turn 1 reprocessed 20,034 tokens in 577.8 s; turns 2-8 reprocessed 19 tokens each in 1.1-1.25 s. Peak working set during the run 1,028 MB (private 851 MB).

### Notes

- Whisper on the Optiplex (BetterRecall side): after a restart the worker loaded whisper-large-v3-turbo first, then settled on whisper-base on the iGPU.
- The Optiplex lacks the Visual C++ runtime DLLs; the llama.cpp exes need them next to the binaries (copied from the dev PC System32 into `C:\perf\dm\bin\llama-vulkan`).
- Chrome and BetterRecall were stopped for the idle runs only; the P2-P5 runs also ran with BetterRecall stopped.
