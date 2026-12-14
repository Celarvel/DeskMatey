# DeskMatey

A Windows desktop companion with a 2D character, local chat and optional text-only desktop glances. Past activity, redacted screen text and images come from [BetterRecall](https://github.com/Celarvel/BetterRecall) over its public IPC pipe. The preview connects to a separately running local model server and includes a demo mode. The model team's 0.8B model-plus-app memory target is 1.25 GB and remains unverified.

Status: **native app development preview; V1 is not finished or released**. The Rust/GPUI source now includes the companion UI, local-model adapter, BetterRecall public-pipe adapter and hybrid release-signing foundation. Model training is a separate workstream; see [the model plan](docs/model-finetune-plan.md).

The app source may be shared on GitHub for collaboration. Model weights and private/generated artifacts remain private; public V1 releases are on hold: [source sharing and release policy](RELEASE_HOLD.md).

App setup, current limits and the one-command contributor build/test/logging handoff are in [docs/app-build.md](docs/app-build.md). Run `pwsh -NoProfile -ExecutionPolicy Bypass -File .\Scripts\Test-All.ps1` from the checkout. [Release security](docs/release-security.md) documents the reused BetterRecall hybrid signing code and remaining production work. On 2026-12-14, lint, all 53 workspace tests, the production-root rejection check, optimized build and native demo/pop-out smoke tests passed locally. Initial manual UI checks also passed; real-model and live BetterRecall validation remain pending.

## Layout

| Folder | What goes there |
|---|---|
| `crates/` | Native GPUI app, companion state, local runtime and release-signing tools |
| `vendor/` | Pinned BetterRecall GPUI, Fluent UI, public IPC and trust source |
| `assets/` | Placeholder character manifest and artist asset format |
| `docs/` | Plans and records; index in `docs/documentations_summary.md` |
| `Scripts/` | Data generation, training, export and eval scripts; index in `Scripts/Scripts.md` |
| `configs/` | Training and generation configs |
| `eval/` | Eval set definitions (the data itself is not committed) |
| `data/` | Local only, not committed: generated datasets, checkpoints |

## Licence

AGPL-3.0, see [LICENSE](LICENSE). The base models (Qwen3.5-0.8B, Qwen4-35B-A3B) are Apache 2.0.
