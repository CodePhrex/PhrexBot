# SENTINEL-FINAL — release acceptance

One candidate, one integrated acceptance cycle. Freeze unrelated features until this cycle closes.

## Stage 1 — isolated CI (required)
- Same Git commit throughout source, Windows x64 wheel lock, wrapper and final candidate.
- Exact Python 3.13.17; fresh offline environment using hash-locked binary wheels.
- Full Ubuntu/Windows regression suite, plus packaged Python syntax, standalone catalog, and synthetic loopback Sentinel dashboard checks. Three allowlisted dashboard assets must be present; only a temporary read-only incident fixture is served, never production data or a repair worker.
- Official Python installer SHA-256 from https://www.python.org/downloads/release/python-31317/; the installer and WinSW binary are review components, not executed.
- Final manifest and CI acceptance report identify the same staging archive. Successful CI is not live readiness.

The final candidate includes the nested source and runtime package, upstream interpreter installer and evidence. No host-specific service configuration, credentials, live provider state, database contents or automatic deployment are included.

## Stage 2 — controlled production acceptance (not performed by CI)

| Gate | Required evidence |
| --- | --- |
| Provenance | Final archive and nested manifests match the reviewed main commit; preserve rollback baseline. |
| Runtime lifecycle | Independently authorized staging and deployment; dedicated least-privilege identity, protected paths and credentials, clean start/stop/restart; verified service version and listener ownership. |
| CHROMA | Installed matching client starts; history opt-in and privacy behavior; catalog and approved runtime diagnostics operate. |
| Neural Core | A bounded generation completes through the installed service; model availability alone is insufficient. |
| Neural Cloud | Explicitly authorized provider configuration and successful bounded generation through the intended service identity, without exposing credentials. |
| Project intelligence | Authorized read-only project report succeeds; unauthenticated and out-of-scope requests are rejected. |
| Slack | Authorized command response, startup/shutdown notification and redacted logs verified. |
| Sentinel | Heartbeat and incident dashboard, guarded simulated repair, policy denial, audit and recovery evidence; no uncontrolled remediation. |
| Recovery | Preserve data, prove rollback/recovery with correct version and restricted permissions. |

Do not infer a successful gate from configuration, inventory, socket response, unit tests, or an old installation. Record each result against the exact candidate; unknown and not tested are not passed. Keep the release classification as review-only until the responsible operator independently completes and approves production acceptance. Issue #418 is the acceptance tracking record.
