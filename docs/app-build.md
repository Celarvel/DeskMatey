# DeskMatey native app development preview

Updated 2026-12-14. Development preview; **V1 is unfinished**. The full native build, automated checks and initial manual UI checks passed locally. App source can be shared for collaboration; weights and public V1 releases follow `../RELEASE_HOLD.md`.

The app uses Rust and BetterRecall's patched GPUI-CE 0.3.0. It reuses BetterRecall's Fluent theme tokens, typography, buttons, settings cards and toggles. There is no browser runtime. The reference DeskMatey commit is `cb36e948a42120e88c1d7de0aeb80c058de9a5ea`; model/research documents are preserved.

| Component | Implemented source |
|---|---|
| Native UI | Conversation window, Fluent settings, light/dark themes, reduced motion, quiet mode, clear chat and a draggable pop-out companion |
| Character | Temporary vector mascot; named animation states; optional bounded PNG/WebP frame packs supplied by the artist |
| Local model | Background HTTP client for a separately running llama-server, Qwen/OpenAI tool calls, thinking disabled, bounded responses/history, persona reminder, demo replies without weights |
| Actions | Nine tools from the current model plan, strict argument/enumeration validation, atomic turn application, exclusive silence, no arbitrary command executor |
| Desktop glance | Opt-in, on-demand foreground executable name, window title, idle seconds and local time. Text only, held in RAM |
| BetterRecall | Opt-in read-only public pipe: search, get, thumbnail; server identity/session checks reused; locked/unavailable responses; OCR supplied alongside a thumbnail |
| Release security | DeskMatey product-bound manifests, hashes, exact payload inventory, mandatory hybrid P-256 + ML-DSA-65 verification, trust rotation/revocation library, encrypted offline signing tools |
| Validation | One PowerShell runner restores dependencies, checks source, lints, runs tests, compiles, launches demo and rendered pop-out smoke checks, samples app memory/CPU, collects logs and writes a local MD/JSON/ZIP report |

## Contributor setup

Windows x64, PowerShell 7.2+, Rust (pinned 1.100.0), Visual Studio C++ build tools and a Windows SDK are required. The first dependency restore can be large and take several minutes or longer; run it on the contributor's stable connection. Vendored BetterRecall source is already included. No model weights are downloaded by setup or validation.

From the checkout, run the full handoff:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\Scripts\Test-All.ps1
```

Repeat with cached dependencies and the already installed default Rust toolchain:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\Scripts\Test-All.ps1 -Offline
```

The script writes `outputs/qa/<timestamp>/RESULTS.md`, `results.json`, separate stage logs, app logs under `isolated-app-data/logs/`, optional performance CSV and one ZIP beside the report folder. It uses isolated app settings and has timeouts; it stops only processes it started. The checked-in `Cargo.lock` pins dependencies for reproducible builds; restore and full build stages use `--locked`. Compiler warnings remain visible in the lint log. Failures produce exit 1; skipped/blocked/pending work is labelled explicitly.

For a cached backend-only run, use `Test-All.ps1 -BackendOnly -Offline -BuildJobs 1`. It copies the unchanged backend crate sources into an isolated workspace, runs their tests, and checks that production builds reject missing trust roots. GUI checks are explicitly skipped in this mode. `-CompatibleNetwork` disables Cargo HTTP/2 for connections that reset multiplexed transfers. Logs stream while each stage runs. The Windows UI uses the direct GPUI Windows bootstrap to keep unused OS platform backends out of dependency resolution.

For the contributor's already-running local model:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\Scripts\Test-All.ps1 `
  -ModelEndpoint http://127.0.0.1:8080/v1/chat/completions `
  -ModelName deskmatey -ModelProcessId 1234 -ProbeBetterRecall
```

Use the actual llama-server process ID. The script samples it without stopping it. This exercises a short model exchange, the model-backed GUI smoke path and a BetterRecall status probe. It does not unlock BetterRecall or inspect real history. `-SkipGui` is for build hosts; it leaves window/GPU behaviour unverified.

Run the app after a successful build:

```powershell
.\target\release\deskmatey.exe
```

Demo mode is on initially. Start the model runtime separately on loopback with the contributor's GGUF and Qwen tool parser, then turn off Demo replies and save the endpoint/model alias in Settings. Only literal loopback IP addresses are accepted; proxies, redirects, credentials in the URL and cloud hosts are rejected. The app currently connects to the server; it does not manage/download model weights or launch llama.cpp itself.

Settings and small rotating event logs live in `%LOCALAPPDATA%\DeskMatey`; `--data-dir <folder>` isolates them. Chat, titles, queries, OCR, thumbnails and model output are not written to app diagnostics. The external model server has its own logging policy. The app's Clear chat erases its in-memory transcript/context. It does not erase BetterRecall's store.

## Artist handoff

Copy `assets/characters/placeholder/character.json` into a character folder and replace its empty animation lists with ordered paths to PNG/WebP frames. `idle` is required; add any animation names to the same manifest so the model's tool schema matches the artwork. Example:

```json
{"schema":1,"name":"Matey","persona":"Your approved persona card.","animations":{"idle":["idle/000.png","idle/001.png"],"wave":["wave/000.png"]},"frame_ms":160}
```

Launch with `deskmatey.exe --character C:\Art\Matey\character.json`. Frames must stay inside that folder after path resolution. Limits: 256 total frames, 4 MiB per frame, 16 MiB compressed data, 8 megapixels total decoded area, 2048 px maximum dimension. Cached frames are reused; reduced motion selects a static frame. Final mascot/Live2D rigging is not included. AIRI/3D and audio remain later work.

## Current limits and V1 work

- On 2026-12-14, the full runner passed lint, all **53 workspace tests**, the encrypted signing CLI workflow, production-root rejection, optimized build, headless demo and native demo/pop-out smoke checks. Manual checks covered text entry/reply, fixed mascot sizing, quiet/resume, pop-out opening/dragging/closing, dark/light rendering, reduced-motion control, settings save and clean exit. Desktop/memory permissions stayed off. These are initial checks, not complete UI or model certification.
- Manual testing caught a pop-out crash caused by synchronous Windows rendering during a Shell update; opening the window is now deferred. A long reply also squeezed the mascot; the image now keeps its size and the text wraps. The scripted GUI smoke now opens and renders the pop-out to cover that regression.
- The local runtime is an adapter, not bundled model inference. Trained weights, prompt quality, latency and the combined 0.8B model/app 1.25 GB target remain unverified. Short smoke samples do not establish sustained memory use.
- `view_latest` reports `unavailable` until the capture subscription is implemented. Custom BetterRecall pipe names/install homes are not exposed yet. History/thumbnail interoperability, lock transitions and permission changes need a live test against the intended BetterRecall version.
- Desktop glances are on-demand only. Automatic event reactions, recent window switches, typing/mouse rates and media state are not implemented. There is no global input recorder.
- Persona/language selection UI, Enter-to-send, tray/single-instance behaviour, startup integration, monitor/DPI handling, high contrast/system theme updates, focus/accessibility checks and longer idle/soak runs still need work.
- The signed release foundation is implemented, not a shipping installer/updater. Production roots must be provisioned; production startup currently uses its embedded v1 root. Persisted trust updates/rollback protection and transactional installation belong in the updater milestone. No production keys were created or copied.
- Final art, animation polish, model integration, independent security review and explicit V1 release approval are still required. Do not present the preview as polished V1.
