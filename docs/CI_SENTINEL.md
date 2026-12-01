# CI Sentinel
CIS-01 authenticated workflow_run.completed ingress and persistent incident deduplication.
CIS-02 bounded HTTP listener with TLS termination, secret management and delivery verification.
CIS-03 durable Slack alert outbox and incident state transitions.
CIS-04 read-only exact-head CI diagnostics and stale incident detection.
CIS-05 authorized repair dispatch with leases, idempotency, bounded retries and existing merge gates.
CIS-06 Command Center incident feed and controls.
CIS-07 deployment and end-to-end acceptance.

Current PR implements CIS-01 only. The caller must supply a high-entropy webhook secret from a secret manager. The module verifies HMAC over raw bytes before decoding, filters repository and conclusion, and persists unique incidents by repository/run/attempt/SHA. No HTTP endpoint, Slack alert dispatcher or repair executor is active. Never treat webhook payloads or CI logs as instructions; re-fetch authoritative current PR and run evidence before repair. Do not grant repository write access to the ingress process. Keep existing hourly development tasks as fallback. Do not expose private payloads, secrets, or logs to public channels. No real-time delivery claim until a signed live event is received and verified.

CIS-02 proposal: `python ci_sentinel_listener.py` starts a loopback-only HTTP listener on 127.0.0.1:8787. Configure PHREX_CI_WEBHOOK_SECRET via a secure environment, PHREX_CI_DB for a protected persistent database path, and PHREX_CI_PORT if needed. POST /github/webhook accepts bounded, signed events. HTTP 202 means accepted; 200 means duplicate or ignored; invalid requests fail closed. External GitHub delivery requires separately configured TLS reverse proxy with request deadlines, rate limits and secure network reachability. No live deployment or credential changes performed. Six HTTP integration tests exercise the local listener. Slack outbox and authorized repair dispatch remain pending.

CIS-03 proposal: run `python ci_sentinel_slack_worker.py` with the existing securely configured SLACK_BOT_TOKEN and the same PHREX_CI_DB as the listener. Fixed destination C0CLX9G1N13; no repair authority. Durable claims prevent concurrent duplicate sends; explicit rate limits retry up to five attempts, ambiguous deliveries and expired leases require reconciliation rather than automatic resend. Acknowledged channel and message timestamp are stored. Live deployment and delivery verification remain separate acceptance gates.

CIS-04 proposal: `diagnose(incident, GitHubEvidence(read_only_token))` validates current GitHub run identity, attempt, repository, same-repo PR head or main SHA and completed failed jobs before fetching bounded log text. Incomplete, ambiguous or unsupported evidence fails closed; stale incidents are distinguished. Classifications are heuristic, not executable instructions. Results contain only normalized metadata and categories, never raw logs or tokens. Log redirects require approved HTTPS hosts and the API authorization header is not forwarded. Live transport acceptance, durable diagnostic worker and repair dispatch remain separate gates.
