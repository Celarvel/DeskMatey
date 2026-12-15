# DeskMatey hybrid release signing

Release signing authenticates the publisher and payload; it does not encrypt the downloaded app. Private signing keys are encrypted at rest. User-data encryption is separate, and BetterRecall keeps ownership of its own protected store and keys.

`matey-security` reuses the pinned AGPL `br-trust` implementation. A release requires both ECDSA P-256 and ML-DSA-65 signatures. Classical-only roots/signatures are rejected. Signed manifest fields include product `com.celarvel.deskmatey`, channel, version, monotonic release sequence, trust version, expiry and every payload file's SHA-256/size. A valid BetterRecall release cannot substitute for a DeskMatey release. Inventory checks reject missing, modified, linked/reparse and additional payload files.

`matey-sign` is an offline administration utility, never part of the shipped companion. Its encrypted PKCS#8 P-256 and ML-DSA seed handling, key generation and trust administration are adapted from BetterRecall's `br-sign`. Keygen always enables encryption and the PQ half; private-key loading rejects unencrypted PEM. Passphrases are read from `DESKMATEY_SIGN_PASSPHRASE` and wrapped in the upstream zeroizing types. The app, test harness and source package contain no private keys or passphrases. Keep keys outside the checkout and test artifacts.

The tool supports `keygen`, `trust init`, `trust next`, `trust sign`, `trust verify`, `sign-layout` and `verify-layout`; `--help` prints syntax. Provision a separate DeskMatey trust set, normally multiple offline root holders and a separately scoped release key. Retain threshold/root rotation and revocation procedures from BetterRecall. Do not use the QA testkit to generate production keys. Its ephemeral keys are for unit tests only.

Production app builds require the `production` feature and these two build inputs, both **public** material:

```powershell
$env:DESKMATEY_TRUST_ROOT = 'C:\SigningPublic\trust-1.json'
$env:DESKMATEY_TRUST_ROOT_SIG = 'C:\SigningPublic\trust-1.sig.json'
cargo build -p matey-app --release --features production
```

Without either input, production builds fail. Normal development builds are unsigned previews and can run without production roots. Do not distribute them as authenticated production releases.

Stage only the production executable and immutable release files in a fresh layout folder. The offline signer generates the canonical manifest and signs it, then verifies signatures and file hashes before saving the signature:

```powershell
matey-sign sign-layout C:\ReleaseStage C:\SigningPublic C:\OfflineKeys\release.pem 1.0.0 1 2027-03-01T00:00:00Z stable
matey-sign verify-layout C:\ReleaseStage C:\SigningPublic stable
```

The passphrase environment variable is intentionally absent from this example. Supply it privately in the offline signing environment; never put a secret in a script, command argument, repository or log. Set strict file permissions on that environment and clear the variable after use. Signing does not upload or publish anything.

At production startup, the app verifies its embedded trust root, metadata and complete payload before creating a window; rejection exits 86. The verifier API supports sequential signed trust rotation, revocation, channel restrictions, expiry and a caller-provided minimum sequence. The production app currently anchors v1 directly and there is no updater: fetching/storing newer trust chains, persisting minimum sequence, recovery policy and transactional installs remain required before release. This is not Windows Authenticode signing and is not a security audit.

The backend suite passed on 2026-12-14: positive hybrid signatures, altered files, missing PQ signatures, wrong products/channels, expiry, rollback sequence, revocation and planted files. The real offline CLI also passed an encrypted-key/trust/sign/verify workflow using disposable fixtures, including rejection of a wrong passphrase and a modified payload. The runner verified that production builds refuse missing trust roots. Native packaging/startup validation remains pending. Publishing remains blocked by `RELEASE_HOLD.md`.
