# Wiki

- **Qwen3.5 fine-tuning**: Unsloth advises bf16 LoRA, not 4-bit QLoRA, for every Qwen3.5 model; 0.8B needs about 3 GB VRAM. Source and details in `docs\model-finetune-plan.md` section 14.
- **Qwen4-35B-A3B**: Apache 2.0 multimodal MoE released 2026-12-03, about 22 GB resident at Q4_K_M in llama.cpp. Teacher for DeskMatey.
- **Qwen4 / Qwen3.5 tokenizer**: same 248,320-id vocabulary, so per-token distillation works; chat templates differ, so score in the student's template. Details in `docs\research-preflight.md` section 2.
- **Qwen3.5 in llama.cpp**: hybrid model reuses a prefix only through context checkpoints (~19 MiB each), and any edit to earlier prompt text forces a full re-read. Cap `--ctx-checkpoints` and `--cache-ram` to stay under 1 GB.
- **Colab Pro+ (RTX PRO 6000, H100)**: 600 CU/month expiring after 90 days, background execution up to 24 h; a runtime bills while idle until `runtime.unassign()`. Users measured 8.7-10 CU/h on the RTX PRO 6000 in 2026.
- **Local Qwen4 teacher**: abliterated IQ3_XXS on the RTX 3050 via `http://127.0.0.1:8080/v1`, one slot, ~20 tok/s, logprobs only for generated tokens. Pipeline development only; GPU sharing rules in `docs\research-preflight.md` section 4.
