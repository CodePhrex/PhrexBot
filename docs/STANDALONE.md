# PHREX Standalone Intelligence — approved architecture
## Goal
Keep one intelligence service and make Slack an optional adapter. Preserve current production Slack behavior until independent runtime acceptance passes.
## Roadmap
- PS-01 Transport-independent command contracts, extraction and parity tests.
- PS-02 Authenticated local gateway, OS identity/ACL or scoped credentials, loopback only by default, bounded requests, audit and revocation.
- PS-03 Standalone CLI.
- PS-04 Windows desktop (.NET 10/WPF target; toolchain verification required).
- PS-05 Native CHROMA components and command presentation compliance.
- PS-06 Reactive signature orb driven by actual runtime state.
- PS-07 Intelligence dashboards and Nexus explorer.
- PS-08 Offline/connected/hybrid runtime modes.
- PS-09 Optional Slack adapter with independent lifecycle.
- PS-10 Production security and acceptance.
## Security invariants
No implicit mapping of local users to Slack owners; no fabricated Slack identities. Existing team:user scopes remain isolated until an explicit authenticated migration/linking design is approved. Never trust an identity supplied by command text or arbitrary client JSON. Do not expose service credentials, open external listeners, enable private cloud inference, or broaden repair authority. No second writer service or bypass of runtime lock. Preserve approved research review, source scope, and authorization gates. Offline mode must not make network requests. Do not claim model readiness merely from process status.
## PS-01A scope
Extract bounded read-only local command catalog/dispatch contract. Supports help and runtime capabilities only; all other commands explicitly unavailable. No gateway, network, persistence, credentials, Slack identity, model execution or production lifecycle changes. Catalog lists existing reference entries as reference only, not supported standalone capabilities. Local identity verification and privileged commands are future work. Contract is internal and not an authentication boundary.
## Acceptance
Unit tests run with Slack imports blocked and environment cleared; no network or state writes; deterministic structured output; unknown commands fail closed; existing Slack behavior preserved. Later acceptance requires service startup without Slack configuration, independent local authenticated commands and offline inference verification, controlled shutdown, no scope leakage, and optional Slack reconnect without stopping the engine.

## Standalone Neural Cloud verification
See [cloud verification acceptance](CLOUD_VERIFICATION_ACCEPTANCE.md) for scope, read-only inventory and outstanding Windows/live acceptance gates.
