# BetterRecall source reuse

Pinned repository: https://github.com/Celarvel/BetterRecall

Commit: `e2bb9acf8eb2d709fdb3f478b1ec89ff26430e08` (retrieved 2026-12-12).

- `gpui-ce/` is the complete `rust/vendor/gpui-ce/` tree, checked against Git blob IDs at download. Its package declares Apache-2.0. The source includes BetterRecall's wrapped-text and retained-view rendering changes; retain the supplied `PATCHES.md` and licence files.
- `br-trust/` is the unchanged AGPL-3.0-only upstream crate. Its workspace version inherits this checkout's development version; its code and dependency declarations are retained.
- `br-sign/` is the original AGPL source reference, excluded from this workspace because its complete BetterRecall installer/integrity dependencies are not vendored. The DeskMatey offline utility lives in `crates/matey-sign`.
- `betterrecall-ui/` contains the Fluent source. Its build exposes tokens, typography, icons and the first controls group through `FluentToggleSwitch`; remaining reference modules are retained but not compiled. Calendar/input/host-specific dependencies are omitted. The host supplies simple flex helpers and the original brush transitions. No new design system is substituted.
- `betterrecall-ipc/` preserves `br-core`'s `pipe_client.rs`, `pipe_stream.rs`, `process_info.rs` and `cancel.rs`. Selected `br-contracts/layout.rs` path/SID helpers and a small line-error type replace the full contracts dependency. Win32 wrappers are provided by this host; upstream path-bearing diagnostic messages are suppressed. Server image/session/start-time checks, anonymous impersonation and overlapped I/O cancellation are retained.
- `crates/matey-sign/src/upstream.rs` selects the upstream `br-sign/src/main.rs` key and trust administration functions; `pq_keys.rs` retains the original ML-DSA key handling. Its test uses an OS temporary directory instead of the upstream K: scratch-drive default. The app-specific wrapper forces encrypted hybrid key generation; the PEM reader rejects plaintext keys; the passphrase environment name is DeskMatey-specific. BetterRecall installer/update commands are not exposed. DeskMatey manifests use the shared `br-trust` signature primitives.

Copied Celarvel source remains AGPL-3.0-only with its copyright notices. The repository's existing `LICENSE` applies to DeskMatey. Third-party notices in the vendored GPUI tree are retained. `SNAPSHOT.sha256.json` records the delivered vendor files, including intentional adaptations; it is a development consistency check, not a release signature or production trust root.

The root `.gitattributes` disables text conversion for `vendor/` so Windows checkouts preserve the exact bytes covered by the snapshot hashes.
