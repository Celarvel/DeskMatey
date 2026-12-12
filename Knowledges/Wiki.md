# Wiki

- **Qwen3.5 fine-tuning**: Unsloth advises bf16 LoRA, not 4-bit QLoRA, for every Qwen3.5 model; 0.8B needs about 3 GB VRAM. Source and details in `docs\model-finetune-plan.md` section 14.
- **Qwen4-35B-A3B**: Apache 2.0 multimodal MoE released 2026-12-03, about 22 GB resident at Q4_K_M in llama.cpp. Teacher for DeskMatey.
- **Qwen4 / Qwen3.5 tokenizer**: same 248,320-id vocabulary, so per-token distillation works; chat templates differ, so score in the student's template. Details in `docs\research-preflight.md` section 2.
- **Qwen3.5 in llama.cpp**: hybrid model reuses a prefix only through context checkpoints (~19 MiB each), and any edit to earlier prompt text forces a full re-read. Cap `--ctx-checkpoints` and `--cache-ram` to keep the 0.8B under 1.25 GB with the app.
- **Colab Pro+ (RTX PRO 6000 only, no H100)**: 600 CU/month expiring after 90 days, background execution up to 24 h; a runtime bills while idle until `runtime.unassign()`. ~12.35 CU/h measured on the G4. All Colab runs happen in the "AI Model Training" session.
- **Local Qwen4 teacher**: abliterated IQ3_XXS on the RTX 3050 via `http://127.0.0.1:8080/v1`, one slot, ~20 tok/s, logprobs only for generated tokens. Pipeline development only; GPU sharing rules in `docs\research-preflight.md` section 4.
- **TurboQuant**: KV-cache rotation + 3-bit scalar quant; llama.cpp mainline merged only the Hadamard rotation (PR 21038), full types and TQ weight formats live in forks. Not used: ~25 MiB saving on our 6 attention layers.
- **DeskMatey GGUF builds**: Q4 default (0.8B: < 1.25 GB with the app), Q8_0 opt-in (< 1.5 GB), F16 reference, all from one F16 convert. A third of the 0.8B weights is the 248K embedding table.
- **Qwen3.5-0.8B quant loss**: Q4_0 KLD vs F16 is ~2x Q4_K_M (wiki 0.075 vs 0.036, PPL +12% vs +2%); Q8_0 is near lossless; q4_0 KV adds KLD ~0.013. Details in `docs\preflight-results.md` P8.
- **Qwen3.5 on Windows training**: Unsloth + triton-windows + flash-linear-attention work on CUDA; causal-conv1d does not build, and fla kernels reject CPU tensors, so a CPU-side model needs the torch reference path.
- **DeskMatey versions**: V1 trains Qwen3.5-0.8B, 2B and 4B on tier A languages from the Qwen4-35B-A3B teacher; V2 (9B and up, Live2D/3D, long chat) needs a stronger teacher. Tier B has no ETA.
- **Audio for Qwen students**: no native audio; an encoder from another model needs a trained projector into Qwen. Whisper encoder is the donor (llama.cpp runs it for Ultravox/Voxtral); V2 ships a whisper.cpp transcription pipeline first.
- **DeskMatey tone**: short punchy reactions ("Damn."), mild swearing and gamer slang only in casual contexts, clean for academic/work/calls; card `swearing: none` always wins. Plan section 7.5.
- **DeskMatey release hold**: weights, GGUFs and data stay private until the Rust app is done and released; then all V1 builds go public and free under AGPL-3.0. Plan section 12.1.
