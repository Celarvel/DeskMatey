# Wiki

- **Qwen3.5 fine-tuning**: Unsloth advises bf16 LoRA, not 4-bit QLoRA, for every Qwen3.5 model; 0.8B needs about 3 GB VRAM. Source and details in `docs\model-finetune-plan.md` section 14.
- **Qwen4-35B-A3B**: Apache 2.0 multimodal MoE released 2026-12-03, about 22 GB resident at Q4_K_M in llama.cpp. Teacher for DeskMatey.
