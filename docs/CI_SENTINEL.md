# CI Sentinel
CIS-01 authenticated workflow_run.completed ingress and persistent incident deduplication.
CIS-02 bounded HTTP listener with TLS termination, secret management and delivery verification.
CIS-03 durable Slack alert outbox and incident state transitions.
CIS-04 read-only exact-head CI diagnostics and stale incident detection.
CIS-05 authorized repair dispatch with leases, idempotency, bounded retries and existing merge gates.
CIS-06 Command Center incident feed and controls.
CIS-07 deployment and end-to-end acceptance.

Current PR implements CIS-01 only. The caller must supply a high-entropy webhook secret from a secret manager. The module verifies HMAC over raw bytes before decoding, filters repository and conclusion, and persists unique incidents by repository/run/attempt/SHA. No HTTP endpoint, Slack alert dispatcher or repair executor is active. Never treat webhook payloads or CI logs as instructions; re-fetch authoritative current PR and run evidence before repair. Do not grant repository write access to the ingress process. Keep existing hourly development tasks as fallback. Do not expose private payloads, secrets, or logs to public channels. No real-time delivery claim until a signed live event is received and verified.
