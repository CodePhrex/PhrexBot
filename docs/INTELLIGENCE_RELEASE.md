# Intelligence release candidate

Candidate: ed00f1e6477296276acb60f70a38458e23fa22e1
Previously verified application baseline: 755eeebe040b8562705f8fe25dc3c5228eba4eff.
Compare shows 66 commits ahead, no divergence, no dependency or service configuration changes. Reverify installed baseline before deployment; this document is not evidence of installation.

## Critical service layout

The installed Windows service configuration is authoritative: `PhrexIntelligence.xml` launches `%BASE%\\app\\service_entry.py` with working directory `%BASE%\\app`, where `%BASE%` is `C:\\Program Files\\CodePhrex\\Phrex`. **Deploy application modules into `%BASE%\\app`, never into `%BASE%` itself.** The latter contains the service launcher and runtime, not the live Python module search directory. A service restart and matching hashes in the wrong directory cannot certify an upgrade. Before any update, verify the actual service XML, target module import paths, and protected persistent data location. A failed live acceptance on November 30, 2026 exposed this directory mismatch.

## Application manifest

Modified modules (back up and verify baseline hashes):
- adaptive_routing.py
- async_inference.py
- bot.py
- cloud_provider.py
- inference_telemetry.py
- intelligence.py
- natural.py
- private_presentation.py
- provider_commands.py

New modules (verify absent before copying):
- comparative_benchmark.py
- groq_registry.py
- groq_selection.py
- model_quota.py
- orpheus_transport.py
- prompt_screening.py
- response_attribution.py
- screening_transport.py
- timing_dashboard.py
- timing_history.py
- voice_synthesis.py
- voice_transcription.py
- whisper_transport.py

## Deployment gates

1. Verify candidate CI, clean pinned checkout, full unittest discovery and pip check with the validation environment. Verify actual installed service executable, application directory and running state.
2. In elevated PowerShell, inventory the nine currently installed application-module hashes at `%BASE%\\app`, ensure each existing module is present and all 13 new names absent, and existing protected data root and configuration. Abort on unexpected layout, files, or configuration; preserve the existing application modules exactly in the backup even if Windows installation hashes differ from historical Git blobs. Do not print secrets. Keep cloud disabled; do not change service identity, recovery policy, ACLs or configuration.
3. Create a timestamped protected backup of all nine modified files. Record hashes and candidate hashes for all 22 modules. Verify backup before stopping service.
4. Stop PhrexIntelligence and wait for Stopped (45 seconds maximum); copy only manifest modules from the pinned checkout directly into `%BASE%\\app`. Verify all destination hashes against the checkout and run a fresh Python interpreter import probe from that exact directory, checking the dashboard dispatch and attributed private footer. Start service and wait for Running (45 seconds maximum); recheck after 10 seconds and verify Slack readiness.
5. On copy, hash, start or readiness failure, stop service, restore all nine originals from the verified `%BASE%\\app` backup, remove only the 13 newly introduced `%BASE%\\app` files, verify recorded pre-change hashes, restart and verify readiness. If stop fails, do not modify live files. If rollback fails, escalate and do not claim recovery. Preserve databases and logs; do not overwrite live state with stale backups.
6. Record deployed SHA, hashes, backup path, service state, CI and acceptance evidence. No automatic activation of cloud, screening or voice.

**Important:** The first November 30 deployment copied all 22 modules to `%BASE%` and restarted the service while leaving `%BASE%\\app` unchanged. The runtime consequently continued to use older routing, provider command help and generic progress messages. Correcting the directory is required before interpreting post-upgrade performance results. The root-level copies should not be deleted until live imports and rollback scope are independently checked.

## Acceptance

Follow PERFORMANCE_ACCEPTANCE.md: five trials each, first separate, median and maximum, actual wall time. Verify one progress message maximum and private final footer with successful tier, four-character reference and elapsed time. Instant and error paths may have no tier. Test fallback and unauthorized identities in controlled tests. Verify providers dashboard, timing and quota reports; missing data must be explicit. Check timing DB integrity and service health. Record failed/unverified targets, never infer success from CI.

## Deferred activation

Cloud requires explicit free-tier confirmation, credentials, verified project limits and separately approved activation. Screening and voice transports are foundations only: persistent quota, consent, runtime wiring and live API verification remain open. Autumn is configured but not operational. No exact model/provider attribution or instant tier attribution is claimed. No reboot/sign-out or recovery fault injection without separate approval. This runbook does not execute deployment or certify rollback.
