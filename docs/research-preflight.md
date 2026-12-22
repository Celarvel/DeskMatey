# DeskMatey fine-tune: research findings and pre-flight

Written 2026-12-11. Companion to `docs/model-finetune-plan.md`, which carries the decisions; this doc carries the evidence behind them, what to prepare and test before any paid GPU time, and what to expect. Labels as in the plan: **[verified]** has a source in the last section, **[measured by others]** is a third-party benchmark, **[judgment]** is ours.

## Contents
1. Summary: what changed
2. Verified facts that unblock the plan
3. Findings per technique, with expected effect
4. Pre-flight: local work before paying for Colab (P0-P12)
5. Colab run order and money gates
6. Budget, revised
7. What to expect from version 1
8. Money traps
9. Sources

## 1. Summary: what changed

| Topic | Before | After research |
|---|---|---|
| Tokenizer | unknown | **Same vocabulary** (248,320 ids, identical merges and added tokens) [verified]. Per-token OPD and logit KD both work |
| Teacher memory | ~57 GB on GPU | FP8: **~40 GB on GPU + ~20.5 GB host RAM** (n-gram table offloaded) [verified, vLLM recipe] |
| vLLM | any version | needs **vLLM 0.36 nightly** or the `vllm/vllm-openai:qwen4` image; Unsloth runs in a separate environment |
| Teacher thinking | `high` for generation | **off**: thinking at low/high loops on multi-turn tool calls (vLLM #72149), and costs tokens |
| Data size | ~80k samples | **40-60k**, quality-filtered, 10-15% "no tool / stay silent" negatives |
| Generated tokens | 150-200M | **~40-60M** with thinking off |
| Stage A | LoRA, full fine-tune as a side run | **full fine-tune** by default at 0.8B |
| Stage B (top-k logit KD) | optional | **cut** unless money is left: small, biased gain |
| Stage D (OPD) | planned | kept, with a concrete recipe and guards (section 3.2) |
| JEPA | 40 CU on Colab | **local only**, STP first; expected 0 to +3 points, probably null |
| MTP head | train with our own loss | use Unsloth's `get_mtp_head` + `UnslothMTPTrainer` (merged 2026-10-15) [verified] |
| QAT | for Q4_0 | **only if** Q4_0 loss on our evals is worth it and a Q4_0-matching fake-quant runs; Unsloth QAT on Qwen3.5 vision is unverified |
| Persona vectors | drift gate + runtime mood vectors | **drift monitor only** for version 1; control vectors are startup-only and break prompt caching |
| Vision cache, pruning | custom cache + pruning | llama.cpp already reuses an image in a cached prefix; no pruning API exists, so only downscaling |
| Vulkan on HD 630 | measured as an option | **CPU only**: device-lost reports, MTP gives garbage on Vulkan |
| Colab | 13 CU/h, 800 CU | **Pro+ for one month + pay-as-you-go, cap 1,000 CU** (approved); RTX PRO 6000 only (no H100, decided 2026-12-12); background execution up to 24 h; users measure 8.7-10 CU/h on the RTX PRO 6000 |
| Languages | all ~200 with quality | realistic: **good in ~30-50, usable language match in the tail** |

## 2. Verified facts that unblock the plan

**Tokenizer** [verified by comparing the Hub files]. `vocab.json` (248,044 entries), `merges.txt` and all 33 added tokens (ids 248044-248076) match. Differences that matter:
- Qwen4 marks `<think>`, `</think>`, `<tool_call>`, `</tool_call>`, `<tool_response>`, `</tool_response>` as special; Qwen3.5 does not. This changes `skip_special_tokens` decoding only.
- Qwen4's main tokenizer is tiktoken-based with `trust_remote_code`; the Jinja template is a compat shim.
- Chat templates differ: Qwen4 always adds "Reasoning effort is set to X.", writes `<think>` without newlines, and has a real `tool` role; Qwen3.5 wraps tool results in a user turn with `<tool_response>`.
- **Rule:** teacher *generation* uses the teacher's own template; training data and teacher *scoring* (OPD) use the **student's** template, tokenized by the student tokenizer and sent to vLLM as token ids. Avoid vLLM's Rust tokenizer (`VLLM_RS_DISABLE_RIPTOKEN=1`, #73240).
- Someone already distilled a Qwen3.8-27B teacher into Qwen3.5-0.8B with offline top-64 logprobs (Unsloth issue #11556).

**Vision** [verified]. Both preprocessors: patch 16, merge 2, min pixels 65,536. A 448x252 thumbnail becomes 448x256 = **112 tokens**; 896x504 becomes **448 tokens** (our arithmetic; check by running both processors). Student vision tower: depth 12, hidden 768; teacher: depth 27, hidden 1152.

**Teacher** [verified]. 56.8B total parameters (35B with 3B active, plus a 20B n-gram embedding and a 2B MTP head); 40 layers (30 DeltaNet + 10 attention), 256 experts. FP8 repo 60 GB on disk. vLLM recipe flags: `--kv-cache-dtype nvfp4`, MTP speculative decoding, `--tool-call-parser qwen4 --reasoning-parser qwen4`, first start can exceed 600 s. `--moe-backend triton` was faster on an RTX PRO 6000 (1,896 vs 1,493 tok/s at 16 streams, #71480).

**Student** [verified]. 24 layers: 18 Gated DeltaNet, 6 full attention (2 KV heads, head dim 256); hidden 1024; one MTP layer; tied embeddings. Non-thinking by default; the card warns thinking mode loops. Base scores (non-thinking): OCRBench 79.1, ScreenSpot Pro 46.5, IFEval 52.1, MMLU-Pro 29.7.

**Unsloth** [verified]. Vision LoRA on 0.8B at ~3 GB; transformers v5 required; DeltaNet uses Triton kernels (slower, long first compile). Transformers drops the 15 `mtp.*` tensors on load; since PR #13719 Unsloth retrains and saves them (llama.cpp draft acceptance on 0.8B rose from 0.68 to 0.74). A NaN bug in Qwen3.5 SFT with one-row batches was fixed (#12856).

**llama.cpp** [verified]. Arch `qwen35`, vision through `--mmproj`. `-ctk/-ctv` quantize only the 6 attention layers; the DeltaNet state stays f32. Our numbers [computed from config]: recurrent state ~19.3 MiB per sequence; 32K KV cache ~384 MiB f16, **~108 MiB q4_0**. Prefix reuse on hybrid models works through context checkpoints, not KV truncation: defaults are 32 checkpoints per slot and 8 GiB `--cache-ram`, which would blow the 1 GB budget. Any edit to earlier prompt text forces a full re-read.

## 3. Findings per technique, with expected effect

### 3.1 Sequence distillation (stages V and A)
- **Capacity gap:** a 35B teacher is a problem mainly for long reasoning and logit matching; short non-thinking persona replies are learnable. Mitigation: short teacher outputs, drop over-long or over-complex replies. A mid-size teacher mix (Qwen3.5-4B/9B at 1:4) only if the pilot shows the student cannot imitate the 35B outputs.
- **Data size:** TinyAgent-1.1B went from 12.7% to 78.9% tool success on 80k synthetic samples; Hammer-1.5B used 60k plus 7.5k "no tool" samples and randomized function names. Target **40-60k**, with randomized tool and argument order so the model reads the schema.
- **Full fine-tune vs LoRA:** at 0.8B a full fine-tune is cheap and has more capacity; LoRA trails it more after SFT (13% in Thinking Machines' test) than after OPD (6%). Default: full fine-tune; LoRA only for local dry runs.
- **WiSE-FT:** sweep alpha {0.5, 0.7, 0.85}. Blending toward the base also brings back the generic assistant persona, so the persona gate decides alpha.
- **Expected:** persona voice, tool format and silence behaviour reliably learned; teacher-level judgment about when to call tools only partly.

### 3.2 On-policy distillation (stage D)
- **Evidence:** Thinking Machines: per-token reverse KL as the advantage; 64 prompts x 4 samples, ~150 steps; 9-30x cheaper than SFT for the same score. On chat: after mid-training, IFEval fell 85 to 79; OPD with the original model as teacher brought it back to 83 while keeping the new knowledge.
- **Small students fail in known ways:** length inflation, then repetition, then collapse; a 0.6B student in thinking mode lost `</think>` by step 6 in every run; persona OPD without an SFT anchor cut fluency from 91.7 to 72.4.
- **Recipe [judgment from the sources]:** non-thinking only; 256-512 token cap per turn; 64 prompts x 4 samples, 100-200 steps (10-25k prompts); full fine-tune at LR 1e-5 to 5e-5; SFT loss weight 0.3-0.5 or golden SFT samples in each batch; clip per-token advantage to +-1; stop rollouts on repetition; log mean length, EOS rate and n-gram repetition every step, abort if length grows 1.5x.
- **Teacher cost:** scoring needs only the logprob of each sampled token, one prefill pass with `prompt_logprobs`. Prompt-logprob memory is not covered by vLLM's startup profile (#63563): test for OOM.
- **Engineering:** no off-the-shelf trainer fits (TRL's GKD keeps the teacher in-process). We write a loop: student samples (HF generate or a second small vLLM), teacher scores through the vLLM server, loss in PyTorch. Prototype it locally with Qwen3.5-2B or 4B as a stand-in teacher (same vocabulary), so Colab only runs a tested loop.
- **Expected:** recovers instruction following and general skill lost in SFT; improves long-chat consistency. It will not lift the student to teacher level.

### 3.3 Top-k logit KD (stage B)
Top-k caching is biased; top-100 matched full KD on training loss only; biased top-20 gradients destabilized OPD. Expected gain over sequence KD 1-3 points, unmeasured for persona. **Cut first.**

### 3.4 Multi-token prediction
- Train: Unsloth `get_mtp_head` + `UnslothMTPTrainer`; merged and GGUF saves then carry the trained head.
- Runtime: MTP in llama.cpp supports only `n_parallel=1`, halves prompt-processing speed (1315 to 665 tok/s in the PR) and has **no published CPU numbers**; Vulkan output is garbage. Unsloth suggests `--spec-draft-n-max 2` and says gains shrink on low-bandwidth devices.
- **Expected:** uncertain on the Optiplex. P1 decides; if MTP does not beat plain decoding there, ship it off and skip the MTP gate.

### 3.5 Quantization-aware training
- Gemma 3 QAT cut the Q4_0 perplexity drop by 54%; TorchAO recovered 32-67% of the loss across models, 36% on Llama-3.2-1B.
- QAT only helps when the fake-quant matches the shipped format. Unsloth's schemes (`int4`, `int8-int4`, `fp8-int4`) are not llama.cpp Q4_0 or Q4_K_M, and Qwen3.5 / `FastVisionModel` support is unverified.
- **Decision rule:** P8 measures the stock model's Q4_0 vs bf16 loss on our evals. Under ~1 point: skip QAT. Over: a short QAT (1-2k steps) with a symmetric int4 group-32 fake-quant that matches Q4_0, self-distilled from the bf16 model.
- Q8_0 does not replace QAT: it ships only as the opt-in build next to Q4 and F16 (0.8B memory gate: 1.25 GB with the app).

### 3.6 JEPA
- LLM-JEPA: loss `CE + lambda * (1 - cos(pred, target))` on last-token final-layer states; ~2x compute (cut with `jepa_ratio`); tested only at 1B and above; with LoRA it needs rank 64+ (r32 gave almost nothing). L2 and InfoNCE variants collapsed or underperformed.
- Semantic Tube Prediction: no extra forward pass, lambda ~0.01, full fine-tune only, 1B and up.
- **Counter-evidence:** an audit of 22 JEPA-style auxiliaries on Llama-3.2-1B found nothing that survives multiple-comparison correction (best +2.5 points uncorrected).
- No paper shows a JEPA loss improving a generative VLM.
- **Expected:** 0 to +3 points on screen recognition, likely inside seed noise. **Local only:** STP first (free), then LLM-JEPA lambda {0.1, 1}; 3 seeds vs 3 baseline seeds at matched FLOPs. Drop it if the gain is under 2x seed std, the cosine loss saturates within a few hundred steps, or generation stops terminating.

### 3.7 Persona vectors
- Anthropic's pipeline: mean difference of response-token activations between contrastive prompts, layer picked by a steering sweep; tested on 7-8B only. Projection predicts trait expression (r 0.75-0.97).
- llama.cpp applies control vectors on every Qwen3.5 layer, recurrent ones included [verified in source], but only at startup; per-request vectors are an unmerged PR. A fork on Qwen3.5-2B saw perplexity break above ~0.4 strength, and steering disabled prompt caching.
- **Version 1:** extract a persona-vs-assistant vector (layers 8-16) and use the projection as a drift monitor over 40-turn self-chats. Preventative steering only if SFT visibly pushes the pet toward assistant-speak. Runtime mood vectors move to a later version.

### 3.8 Vision runtime
- llama-server hashes images, so an image already inside the cached prefix is not re-encoded. Re-encoding happens only after a trim; on trim, the app replaces old images with their screen card text.
- No token pruning exists in llama.cpp; `--image-max-tokens` only downscales. Our own pruning is dropped.
- CPU encode time for the 0.8B tower is unpublished; P1 measures it.

### 3.9 Languages
SFT exposes and keeps what pretraining has; it cannot teach a weak language. A few multilingual samples carry most of the cross-lingual gain. Expect good persona quality in ~30-50 languages and usable language match in the tail. Tier B keeps its language-match gate; persona quality is judged only in tier A.

## 4. Pre-flight: local work before paying for Colab

All free except P10 (API, a few dollars) and P11 (the first Colab hour). Each has a pass condition; a failure changes the plan before money is spent.

| Id | Where | Test | Pass / decides |
|---|---|---|---|
| P0 | dev PC | Build the eval harness: 200 pet scenarios, 300 screens across the taxonomy, judge prompts, deterministic checks | harness runs on any GGUF or checkpoint |
| P1 | Optiplex | Stock `unsloth/Qwen3.5-0.8B-MTP-GGUF` Q4_0 and Q4_K_M + mmproj, CPU build: `llama-bench -t 3,4 -p 512,4096 -n 128`, with BetterRecall idle and busy | real tok/s; sets the latency gates |
| P2 | Optiplex | `llama-server -c 32768 -ctk q4_0 -ctv q4_0 -fa on --ctx-checkpoints 4 --cache-ram 256 -np 1`; peak working set with and without mmproj | **< 1.25 GB with the app** (gate changed 2026-12-12 from model alone < 1 GB), or shrink context, mmproj precision or thumbnail size now |
| P3 | Optiplex | Append-only test: 8 turns on a 20K static prefix; count reprocessed tokens per turn | tens of tokens per turn, no full re-read |
| P4 | Optiplex | MTP: `--spec-draft-n-max` 1/2/3, with and without an image; tok/s, acceptance, prompt speed | MTP on or off for version 1 |
| P5 | Optiplex | Image encode at 112, 448 and 1024 tokens (`--image-max-tokens`) | thumbnail sizes kept or cut |
| P6 | dev PC | KV quality: `llama-perplexity --kl-divergence` and long-context recall at f16, q8_0, q4_0 | q4_0 KV kept or q8_0 with shorter context |
| P7 | dev PC | Base-model baseline with the P0 harness: persona, silence, tool format, screen taxonomy, languages; also the 0.8B GUI fine-tunes (Holo-3.1-0.8B, Sico-GUI-0.8B) on the screen set | the gap training must close; sets realistic gate numbers |
| P8 | dev PC | Q4_0, Q4_K_M and Q8_0 vs F16 on the P0 harness; Q8_0 resident memory on the Optiplex | QAT needed or not; Q8_0 worth shipping as the opt-in build |
| P8b | dev PC, RTX 3050 | Stock Qwen3.5-2B and 4B: P7 baseline on the P0 harness; Q4_0, Q4_K_M, Q8_0 vs F16 (KL); memory and tok/s on GPU and CPU; vision, MTP head and template checked in `config.json` | where 2B and 4B start; QAT per size or not; build sizes for the release notes |
| P9 | dev PC, RTX 3050 | Unsloth dry run, 1k samples, LoRA: vision layers on, response-only mask covers image tokens, MTP trainer, merge, **GGUF with mmproj and trained MTP head**, loads in llama.cpp | export path proven end to end |
| P10 | dropped 2026-12-17 | Replaced: DeepSeek-V4.1-Flash is the data teacher and its first generation shards serve as the prompt check (plan 7.1). Original row kept for the record. |
| P10 (old) | dev PC + API | Teacher pilot through an API that serves Qwen4-35B-A3B (provider terms checked; **not** Alibaba Model Studio, whose terms forbid training competing models): persona cards, 50 samples per tier-A language, judge prompts, screen cards on 50 images | prompts frozen, language drop list, sample length known; costs a few dollars, not Colab hours |
| P11 | dev PC, RTX 3050 | OPD loop with Qwen3.5-2B or 4B as stand-in teacher; length, EOS and repetition logging; token alignment between template, tokenizer and scorer | loop runs 50 steps without collapse |
| P12 | dev PC | JEPA (STP, then LLM-JEPA) and persona-vector extraction on the stock model, at small scale | JEPA stays or goes; vector separates persona from assistant (AUROC > 0.8) |
| P13 | Colab, 1.5-3 h | Smoke test on the RTX PRO 6000 only, run by the "AI Model Training" session (plan sent 2026-12-12; hard stop 35 CU or 3 h): real CU/h, teacher tokens per CU at 16/32/64 streams, Drive write check, RAM >= 64 GB (n-gram offload), disk, vLLM nightly + FP8 teacher starts, no missing MoE-kernel warning, `--moe-backend triton` benchmark, `prompt_logprobs` memory, two environments (vLLM, Unsloth) side by side, Xet download speed | go / no-go for the paid run. **On hold since 2026-12-22**: never ran, 0 CU spent, project paused by the user |

**Local teacher for P10 and P11** (facts from the Local LLM stack session, `E:\Local LLM`, 2026-12-11):
- Qwen4-35B-A3B, abliterated (layers 8-33), IQ3_XXS 3.25 bpw, n-gram shard IQ4_NL, BF16 mmproj on CPU; llama.cpp b12977 on the RTX 3050. OpenAI API at `http://127.0.0.1:8080/v1` (model name `occamy-1.0-fit-quality`); native `/completion` takes a templated string or token ids with no chat template applied; `/tokenize` and `/apply-template` help build them. Thinking is off by default.
- One slot: ~19-21 tok/s generation, ~670 tok/s prefill, 128K context, one request at a time. Images work (capped at 768 tokens, ~10 s per 1080p image on the CPU projector).
- **Logprobs only for generated tokens.** To score supplied text, walk it: `/completion` with `n_predict: 1`, `n_probs: K` (20-50), `cache_prompt: true`, one position per call, ~15-20 positions/s. The student token's true logprob is known only when it is inside the teacher's top K.
- **Use it for:** P10 prompt and format work (persona cards, scenarios, judge, screen cards) on a few hundred samples; a correctness check of the P11 scoring path. **Not for:** final data or safety and refusal samples (abliterated, 3-bit, behaviour shifted from the official FP8 teacher); the 200-language pilot (~10k samples would take ~20 h at 20 tok/s, so that pilot moves to the Colab smoke session or an API); the full P11 loop (a 64 x 4 x 300-token step is ~77k positions, over an hour per step).
- **P11 plan:** the loop itself runs with Qwen3.5-2B in PyTorch as the stand-in teacher (full logprobs, fast); a scaled-down run (8 prompts x 2 samples x 128 tokens per step) checks the same loop against the local Qwen4 through the walking scorer.
- **GPU sharing:** P9 and P11 need the RTX 3050. Before a run: check `http://127.0.0.1:8080/_gate/ai/flat` (proceed only when `ai.agent=0` and `ai.phase_name` is asleep or idle), then `model unload` and `stop wake-proxy` through `powershell -NoProfile -File "E:\Local LLM\Scripts\aipipe.ps1" -c "<command>"`; after the run, always `start wake-proxy`, also on failure. Keep the window short (the Discord bot uses the model ad hoc). Never change its `config.env`; ask that session for setting changes.

**API teacher for P10** (BazaarLink listing `qwen/qwen4-35b-a3b`, seen 2026-12-12):
- **Listing:** US$0.06 input, US$0.36 output, US$0.003 cache read per 1M tokens; 1M context; text, image and video in. Last 24 h: 100% availability, 855 ms to first token, 88 tok/s per stream.
- **P10 pilot cost:** ~2-3k requests (50 per language x ~30 tier-A languages, plus persona cards, judge prompts and 50 screen cards). At ~2k input and ~300 output tokens each, that is under US$1. Tier B is out of scope (planned, no ETA).
- **Full generation:** the 59,875 prepared prompts at 40-60M output tokens and ~390M input tokens (the long-context rows dominate) cost ~US$25-45 uncached. That is in line with the OpenRouter estimate in section 6.
  - One stream at 88 tok/s would take ~190 h for 60M tokens, so the run needs ~20 parallel requests. The rate limits are not on the page.
- **Terms check (2026-12-12).** The routes for Qwen4-35B-A3B, with their published terms:

| Route | Price in / out / cache per 1M | Output-training clause | Verdict |
|---|---|---|---|
| BazaarLink | 0.06 / 0.36 / 0.003 | None; "you retain all rights to ... outputs" (s7); upstream provider terms apply (s2); NSFW of any kind banned (s4) | **No** while the upstream is unknown: the price equals Alibaba Cloud's list price, so it likely routes to Model Studio |
| LLM Gateway (any provider) | +5% fee | s6 bans "develop or train a competing product or model using Service outputs, including through distillation" | **No**: the student is a distillation; "competing" is undefined |
| FlexAI direct (Token Factory, FR, FP8) | ~0.04 / 0.30 / 0.005 | Terms: client owns "results" (5.2), zero data retention (5.4), California law. The AUP has boilerplate bans on "automated or non-human means", "revenue-generating endeavor" and competing with FlexAI | **Best candidate**, after FlexAI confirms in writing that bulk API generation, training a small model on the outputs and releasing that model as open source (funded by donations) are allowed |
| Consensus Protocol (US) | 0.05 / 0.30 / 0.005-0.01 | No terms found | Unknown |

- **FlexAI official listing (2026-12-12):** Qwen4-35B-A3B costs US$0.04 input, US$0.30 output and US$0.005 cached input per 1M tokens. It is Apache-2.0, served in FP8 (the official `Qwen/Qwen4-35B-A3B-FP8` weights), serverless, with a 1M context and image input.
- **FlexAI vs the Colab RTX PRO 6000, for generation only:**
  - **FlexAI:** pet samples + judge cost ~US$12-18 for output and ~US$9-16 for input (depending on how much of the input is cached). Screen cards cost ~US$8. That is **~US$30-40 in total**.
  - **Colab:** 6-14.5 GPU-hours at 10-13 CU/h, i.e. 60-190 CU, costs **~US$6-19**. This assumes the unmeasured 1.5-3k tok/s.
  - Break-even is ~700 tok/s of sustained output per GPU, counting prefill time. The long-context rows (390M input tokens) add hours of prefill that the budget table does not count.
  - OPD needs the teacher on the GPU regardless.
  - P13 decides which is cheaper. Until then, use the API for the P10 pilot.
- **Next:** email FlexAI for that written confirmation; check whether Token Factory returns logprobs (OPD needs a GPU either way); confirm the Qwen4 weights licence (Apache 2.0 expected) allows distillation.
- **Sources:** bazaarlink.ai/en/terms, llmgateway.io/legal/terms, flex.ai/terms-of-service, flex.ai/acceptable-use-policy, llmgateway.io/providers.

Also before Colab: own-capture sessions done and OCR'd through BetterRecall locally; all inputs uploaded to Drive; every Colab notebook ends in `runtime.unassign()` with an idle watchdog.

## 5. Colab run order and money gates

Co-locating training with generation steals vLLM's KV cache and slows both; the plan now runs them in phases, and the local GPU does the side work.

1. **Gate 0 (P0-P12 pass).** No Colab money before this.
2. **Smoke test (P13), ~15-25 CU.** Fail: fall back (section 6).
3. **Generation moved to the DeepSeek API (2026-12-17):** no GPU session; the plan's section 11 holds the cost estimate. The rest of this list is kept for stage D and training.
3a. **Old session 1, generation (~8-14 h).** Teacher at ~0.9 GPU memory, thinking off: screen cards first, then pet samples and judge, written as resumable shards. **Gate 1:** after the first 10% of shards, check measured tok/s and the judge pass rate; project the session cost; stop if the projection exceeds its budget line.
4. **Session 1 continued or session 2, training (~6-10 h).** Stage V, then stage A (full fine-tune, MTP trainer on). **Gate 2:** stage A must beat the base model on the P0 harness; if not, stop and inspect data, not hyperparameters on the clock.
5. **Session 2, OPD (~5-10 h).** Teacher reloaded (cached on Drive or Xet), student checkpoint from stage A, the P11 loop. **Gate 3:** abort on the length or repetition triggers.
6. **Finish (~3-5 h).** Optional C, QAT if P8 asked for it, WiSE-FT sweep, GGUF export, gates. `runtime.unassign()`.

## 6. Budget, revised

[judgment; P13 and Gate 1 replace these with measured numbers]

| Step | GPU-hours | CU at 13/h | CU at 10/h |
|---|---|---|---|
| Smoke test | 1.5-2 | 20-26 | 15-20 |
| Screen cards, 60k images | 1-3.5 | 13-46 | 10-35 |
| Pet generation + judge, ~40-60M output tokens at 1.5-3k tok/s | 5-11 | 65-143 | 50-110 |
| Stage V + A, full fine-tune | 4-8 | 52-104 | 40-80 |
| Stage D, OPD | 5-10 | 65-130 | 50-100 |
| C, QAT, WiSE-FT, export, gates | 3-5 | 39-65 | 30-50 |
| Teacher loads, restarts, slack (20%) | 4-8 | 52-104 | 40-80 |
| **Total** | **~24-48** | **~310-620** | **~235-475** |

- Within the **1,000 CU cap** (Pro+ 600 + up to 400 pay-as-you-go, approved 2026-12-11) with room for a full rerun of A and D.
- Pro+ starts the 90-day CU clock: the pre-flight has to finish early in that window. Pay-as-you-go CU are bought only when the projection needs them.
- **RTX PRO 6000 only:** no H100 (decided 2026-12-12). Measured on the second Colab account in BetterRecall's runs: ~12.35 CU/h, so 13 CU/h stays the planning figure.
- **Fallbacks if no G4 can be assigned:** Vast.ai RTX PRO 6000 (~US$0.80-1.44/h) for the whole run; or the API for generation (~US$20-40 for 40-60M output tokens at OpenRouter list prices, provider terms checked) with a rented GPU only for training and OPD, since OPD needs teacher logprobs that APIs do not reliably give.

## 7. What to expect from version 1

- **Solid:** the persona's voice, short replies, tool-call format, `stay_silent` choices, BetterRecall tool loop, screen group and app on held-out screens, the user's language in tier A.
- **Partial:** teacher-level judgment about when to speak or call tools; fine screen states (death screen vs menu) on `low` thumbnails; long-chat consistency (improved by OPD, not solved).
- **Weak:** persona quality in long-tail languages; reading small text from pixels (OCR text covers this).
- **Unknown until P1-P5:** Optiplex latency with an image, and whether MTP helps on that CPU.
- **Research outcomes, likely null:** JEPA; preventative steering.

## 8. Money traps

1. Letting the Pro+ CU expire (90 days) while the pre-flight drags; buying pay-as-you-go CU before the projection needs them.
2. A connected but idle runtime keeps billing; a closed tab does not stop it. `runtime.unassign()` plus an idle watchdog in every notebook.
3. Teacher thinking on: more tokens and the tool-call loop bug.
4. A missing tuned FP8 MoE kernel config: ~10x slower (vLLM #44688). Check the startup log; benchmark before the bulk run.
5. Training next to generation, starving vLLM's KV cache.
6. Debugging the OPD loop or the GGUF export on Colab instead of locally (P9, P11).
7. Re-downloading the 60 GB teacher each session through the Drive mount; use Xet (`HF_XET_HIGH_PERFORMANCE=1`) to local disk.
8. Many small files on the Drive mount; write shards locally and copy in batches (750 GB/day upload cap).
9. Alibaba Model Studio outputs (terms forbid training competing models); NC or research-only datasets (novel-rp, WebUI, Mind2Web) in a published model.
10. A public tunnel to vLLM from Colab (terms risk).
11. Stage B on top of OPD; DPO before OPD is stable; QAT for a format we do not ship.
12. Equal effort across ~200 languages.

## 9. Sources

**Models and tooling**
- Qwen4 tokenizer note: https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/README-tokenizer.md
- Qwen4 card and configs: https://huggingface.co/Qwen/Qwen4-35B-A3B
- Qwen3.5-0.8B card and config: https://huggingface.co/Qwen/Qwen3.5-0.8B, https://huggingface.co/Qwen/Qwen3.5-0.8B/raw/main/config.json
- vLLM Qwen4 recipe: https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B
- vLLM sampling params and engine args: https://docs.vllm.ai/en/latest/api/vllm/sampling_params.html, https://docs.vllm.ai/en/latest/configuration/engine_args.html
- Unsloth Qwen3.5 fine-tune: https://unsloth.ai/docs/models/qwen3.5/fine-tune
- Unsloth MTP trainer: https://github.com/unslothai/unsloth/pull/13719
- Unsloth QAT: https://unsloth.ai/docs/basics/quantization-aware-training-qat
- Prior 0.8B distillation with top-k logprobs: https://github.com/unslothai/unsloth/issues/11556

**llama.cpp**
- Qwen3.5 support: https://github.com/ggml-org/llama.cpp/pull/19468
- MTP: https://github.com/ggml-org/llama.cpp/pull/22673, https://unsloth.ai/docs/models/mtp
- Server flags (checkpoints, cache-ram): https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md
- Hybrid prefix checkpoints measured on Qwen3.5-2B: https://7minai.com/llama-server-context-checkpoints-hybrid-swa-models/
- Prompt edits force re-read: https://github.com/ggml-org/llama.cpp/issues/19794
- Per-request control vectors (open): https://github.com/ggml-org/llama.cpp/pull/33268
- CPU benchmark, Qwen3.5-0.8B on Haswell: https://ewams.net/?date=2026%2F04%2F26&view=How_to_Benchmark_AI_Performance_with_llama-bench_%28llama.cpp%29
- UHD 630 Vulkan hang: https://github.com/ggml-org/llama.cpp/issues/29054

**Distillation**
- On-policy distillation: https://thinkingmachines.ai/blog/on-policy-distillation/, https://tinker-docs.thinkingmachines.ai/cookbook/recipes/distillation/
- GKD: https://arxiv.org/abs/2306.13649; MiniLLM: https://arxiv.org/pdf/2306.08543
- OPD failure modes: https://arxiv.org/abs/2604.08527, https://arxiv.org/abs/2605.11182, https://arxiv.org/html/2609.37326v1, https://arxiv.org/pdf/2609.34418
- Capacity gap: https://arxiv.org/abs/2311.07052, https://arxiv.org/abs/2502.12143, https://arxiv.org/abs/2604.08880
- Tool data size: https://arxiv.org/abs/2409.00608, https://arxiv.org/html/2410.04587v1
- Multilingual: https://arxiv.org/abs/2401.01854, https://arxiv.org/abs/2311.09205
- Top-k KD: https://arxiv.org/abs/2503.16870
- LoRA vs full: https://thinkingmachines.ai/blog/lora/, https://arxiv.org/abs/2405.09673
- QAT: https://pytorch.org/blog/quantization-aware-training-in-torchao-ii/, https://developers.googleblog.com/en/gemma-3-quantized-aware-trained-state-of-the-art-ai-to-consumer-gpus/

**JEPA and persona vectors**
- LLM-JEPA: https://arxiv.org/html/2509.14252, code https://github.com/rbalestr-lab/llm-jepa
- Platonic representation with JEPAs: https://arxiv.org/html/2610.39302v1
- Semantic Tube Prediction: https://arxiv.org/html/2602.22617v1; LeJEPA: https://arxiv.org/abs/2511.08544
- JEPA auxiliary audit: https://arxiv.org/abs/2605.15394
- Persona Vectors: https://arxiv.org/html/2507.21509, code https://github.com/safety-research/persona_vectors
- Control vectors on Qwen3.5-2B (fork): https://github.com/CesarPetrescu/llama.cpp-volanus/pull/1

**Compute and data**
- Colab G4 Pro+ only (staff comment): https://github.com/googlecolab/colabtools/issues/6076
- Colab CU rates and idle billing (user measurements): https://fastero.com/blog/colab-compute-units
- Colab FAQ and terms: https://research.google.com/colaboratory/faq.html, https://research.google.com/colaboratory/tos_v4.html
- vLLM throughput on RTX PRO 6000: https://enverge.ai/blog/qwen-inference-throughput-rtx-pro-6000; MoE kernel fallback: https://github.com/vllm-project/vllm/issues/44688
- API prices: https://openrouter.ai/qwen/qwen4-35b-a3b; Alibaba terms: https://www.alibabacloud.com/help/en/legal/latest/alibaba-cloud-international-website-product-terms-of-service-v-3-8-0
- Rental prices: https://computeprices.com/providers/vast/gpus/rtx-pro-6000
- Datasets: https://huggingface.co/datasets/OS-Copilot/OS-Atlas-data, https://huggingface.co/datasets/rootsautomation/ScreenSpot, https://huggingface.co/datasets/CohereLabs/aya_dataset, https://huggingface.co/datasets/swiss-ai/PersonaFactory, https://huggingface.co/datasets/BSC-LT/m-personas
