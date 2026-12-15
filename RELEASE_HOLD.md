# Source sharing and release policy

Policy updated 2026-12-14:

- App source can be shared on GitHub for collaboration and model-training coordination.
- Model weights, signing keys, internal knowledge notes, user data, application/test logs and build artifacts stay private.
- Keep project documentation in `docs/` tracked. Exclude `Knowledges/` and generated/private artifacts.
- Public application/model releases await a finished, polished V1 and a separate release decision.

This permits source collaboration; it does not enable automated releases, model uploads, telemetry or an updater. Existing upstream repository visibility is unchanged.
