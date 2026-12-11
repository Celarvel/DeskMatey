# DeskMatey

A Celarvel desktop pet: an animated character that chats, reacts to what you do on your PC and plays the persona you pick. Its brain is a small local model, Qwen3.5-0.8B distilled from Qwen4-35B-A3B, with vision and many languages, running in under 1 GB of RAM. It watches the desktop on its own (text only, no screenshots). Past activity, redacted screen text and images come from [BetterRecall](https://github.com/Celarvel/BetterRecall) over its IPC pipe.

Status: planning. Nothing is trained yet. The plan is [docs/model-finetune-plan.md](docs/model-finetune-plan.md).

## Layout

| Folder | What goes there |
|---|---|
| `docs/` | Plans and records; index in `docs/documentations_summary.md` |
| `Scripts/` | Data generation, training, export and eval scripts; index in `Scripts/Scripts.md` |
| `configs/` | Training and generation configs |
| `eval/` | Eval set definitions (the data itself is not committed) |
| `data/` | Local only, not committed: generated datasets, checkpoints |

## Licence

AGPL-3.0, see [LICENSE](LICENSE). The base models (Qwen3.5-0.8B, Qwen4-35B-A3B) are Apache 2.0.
