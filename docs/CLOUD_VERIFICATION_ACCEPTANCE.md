# Standalone Neural Cloud verification acceptance

Source-level scope: independent cloud credential authority, fixed public probe, separate loopback port, asynchronous start/result, compact unsaved CHROMA presentation, service lifecycle opt-in. This is not a deployment authorization or a claim of live inference.

## Read-only release preflight

- Compare the reviewed release and package manifests, verify provenance, hashes, least-privilege filesystem ACLs and the existing exclusive Windows service identity.
- Service package and standalone client package must each include the modules listed by `standalone_client_cloud_preflight`. The Windows service deployment inventory lists cloud service modules even when disabled because the service imports cloud support.
- The static configuration assessment uses the same validation as the host registration; it returns only a state and remaining credential seconds. It does not read a credential store, return raw credentials or descriptors, start listeners, or call a provider.
- A valid configuration is not a verified service, provider entitlement, or inference result. File presence is not integrity or ACL verification.

## Acceptance gates (authorized environment only)

1. Review the package, service identity, ACLs, exclusive activation and recovery plan; confirm separate authorization for any actual host change.
2. Confirm static cloud settings are explicitly enabled and valid, an approved quota-controlled provider is configured, and the credential is independent of project, Slack and diagnostic identities.
3. Verify service startup and shutdown without automatic inference. Invalid or expired client credentials and out-of-scope commands must fail closed. Existing Slack and runtime diagnostics must remain functional.
4. Obtain an explicit authorized single-probe request; observe a provider name, verification outcome and bounded elapsed time. Check the quota and cooldown policy. Do not claim readiness from configuration or from a simulated result.
5. Verify expiry rejects requests and results, and that shutdown closes the endpoint and discards observations. An already admitted remote request is not forcibly canceled.
6. Record results and rollback compatibility; do not infer production acceptance from CI alone.

Static descriptors expire after at most one hour and do not renew automatically. Registry-backed diagnostic credentials and cloud descriptors must be independently administered; duplicate static digest detection does not prove that a registry-backed credential is different. No registry configuration, credential provisioning, production operation or acceptance has been performed by this source change.

## Credential lifecycle (source level)

The static endpoint now uses a nondecreasing effective clock anchored to wall time and monotonic elapsed time, and a service-owned expiration monitor emits state transitions only. A host-only in-memory renewal controller enforces exact principal continuity, fresh digest, bounded replay history, expiry extension, valid lifetime and terminal revocation. Generation leases are internal, not authentication credentials. The replacement API is not exposed to service configuration or network requests: live renewal requires an independently authorized management channel and generation-bound admission/results. An expired or revoked controller cannot be silently renewed. Static service configuration remains static.


Generation-bound gateway admission now captures the authenticated cloud credential generation under the rotation lock. Cloud commands require that internal generation, and job result publication/retrieval is restricted to it. New credentials cannot read old observations; in-flight work admitted before a rotation may still finish externally, but its stale result is discarded. The static service registration still exposes no replacement channel. Renewal remains an independently authorized host management design, not a client command.

## Host-only renewal confirmation (source contract)

The unregistered renewal manager requires a host-authenticated local principal from the distinct cloud-credential-admin authority. Explicit renewal and terminal revocation grants are independent; client, Slack, diagnostics and ordinary local identities do not qualify. One proposed descriptor may be confirmed by the same authorized administrator within 60 monotonic seconds, provided the generation and expiry are still valid. This is explicit confirmation, not MFA or dual-person approval. Proposal IDs are not credentials. Replays, stale generations and expired approvals fail closed, and revocation clears pending proposals. Audits emit fixed event names, never identities, proposal IDs or descriptors. The trusted host must separately authenticate the administrator and supply the policy. No service, CLI, network, Windows credential or production management integration is included.

Host management session isolation is covered by the source-only [host management boundary design](CLOUD_HOST_MANAGEMENT_DESIGN.md). The session must be bound to an independently authenticated connection by a future reviewed host adapter; it is not an authenticator or enabled service feature.

## Reproducible app-source candidate (PUC-03.7a)

The CI Linux job produces a review-only ZIP after its test suite succeeds. The builder reads regular tracked root Python modules, requirements and selected acceptance documents from one committed Git tree (not the working directory), requires the service/standalone preflight module inventory, and verifies a deterministic SHA-256 manifest. The Windows matrix tests remain independently required. A pull request artifact can reference a GitHub-generated test merge commit; prefer an accepted main-branch push artifact and independently match its commit to the reviewed release.

This is the application-source component of a future release, not an installer or full Windows package. It contains no wrapper executable, virtual environment, live configuration, token store, runtime databases, installation scripts or production authorization. Manifest hashes check consistency, not provenance/signature. Verified wrapper, runtime dependency resolution, host configuration and staged acceptance remain required before a complete deployment candidate can be approved. Do not copy the bundle into a running service.

## Windows runtime dependency candidate (PUC-03.7b)

CI resolves binary wheels for Windows x64 Python 3.13 after the existing Python 3.12 regression suite. The candidate hashes every resolved wheel and creates an exact pinned requirements lock and manifest tied to the source commit and requirements digest. A fresh CI virtual environment installs from that wheelhouse only with pip hash enforcement, runs pip check and the full test suite; the wheelhouse is uploaded only after success. It records the actual runner Python patch version, not a claim to match the installed host patch version. The snapshot is not a globally immutable dependency resolution: future CI builds may resolve different versions within requirements.txt ranges. Use the reviewed artifact and lock for staging, not a new resolution. The artifact is not a Python interpreter, Windows service wrapper or installation authorization; artifact provenance, wrapper digest, interpreter compatibility and host acceptance remain separate gates.
