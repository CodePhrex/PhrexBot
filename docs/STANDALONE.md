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

### Independent console knowledge-status gateway (opt-in)

This is a **status-only** service-to-console connection, not a general-purpose
administrative command bridge. It does not read private knowledge content into
the console, generate inference, queue learning, discover relations, link or
unlink records, publish research, or change configuration. Both the service and
console must be upgraded to a build containing the gateway. The service must
run its controlled Windows lifecycle; no Slack interaction is required to
invoke the console status commands.

The service operator must independently verify the Windows credential recipient
and the intended existing PHREX administrator's exact team/user IDs (not a
wildcard administrator). The existing service allowlist and administrator list
must both permit that user. No identity is supplied in command requests, no
automatic Slack-to-Windows identity linking takes place, and a diagnostics,
GitHub, or cloud credential does not grant knowledge access.

1. As the intended Windows console user (not another account), run the new
   release's Python with the app module, in an interactive PowerShell:
   `python standalone_knowledge_credentials.py provision TEAM_ID USER_ID`
   from its app directory. Confirm `PROVISION`. The secret is saved to the fixed
   Windows Credential Manager target `CodePhrex/PhrexStandalone/KnowledgeStatus/v1`;
   only a digest descriptor is printed. It expires within one hour.
2. The trusted service administrator independently validates the requested scope
   and configures the **protected service configuration** with
   `PHREX_CONSOLE_KNOWLEDGE_ENABLED=true`,
   `PHREX_CONSOLE_KNOWLEDGE_PORT=<chosen unused loopback port>`, and
   `PHREX_CONSOLE_KNOWLEDGE_DESCRIPTOR=<exact JSON digest descriptor>`.
   Do not put these in a user-writable config, grant another user's descriptor,
   or automatically enable this service. Existing `PHREX_MEMORY_DB` and
   feature flags are unchanged. The dedicated listener binds only 127.0.0.1,
   enforces the existing authenticated bounded HTTP transport, and uses a
   distinct capability. The port must not collide with diagnostics or cloud.
3. After the approved service restart and listener verification, launch
   `Phrex-Intelligence.cmd --neural --live --knowledge-port PORT` with the
   chosen port. `--save-history` and authorized `--live-projects` may be used
   independently; status outputs are unsaved and never routed into inference.
   /status reports configured versus disabled, not authorization success.
4. Test `memory status`, `nexus status`, `learn status`,
   `brilliance status`. Nexus requires PHREX_NEXUS_ENABLED=1; learning and
   Brilliance require PHREX_LEARNING_OBJECTIVES_ENABLED=1. Missing, disabled or
   uninitialized storage returns unavailable, not fabricated zeros. Brilliance
   is a bounded Linux curriculum enrollment/historical-publication summary,
   not the full evidence-retention or retrieval assessment. No mastery claim.
5. Test an expired/wrong credential and an unsupported write command; both
   must fail closed. The database is opened with URI mode=ro and query_only;
   no schema initialization is performed. The reports contain scoped counts.
   To revoke promptly, disable the gateway and restart the service through its
   approved process; otherwise the credential expires within one hour. Use
   `python standalone_knowledge_credentials.py forget` to delete only the local
   dedicated credential. Renew by provisioning a fresh descriptor and having
   the trusted operator approve and install it; this first version does not
   provide unattended renewal or a remote management endpoint.

The service and user's actual Windows-console acceptance remains a separate
deployment gate; source tests alone do not establish live service readiness.
