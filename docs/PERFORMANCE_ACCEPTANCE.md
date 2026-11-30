# Performance acceptance protocol

Status: pending live production certification. Unit tests do not certify latency.

After verifying deployed hashes and service readiness, run five sequential Slack requests per case, recording elapsed wall time, final response, progress count, and failures. Record first trial separately; do not assume later trials are warm. Do not include private content in shared reports.

| Case | Target | Required result |
| --- | --- | --- |
| hello | under 1s | one private answer, no inference |
| what is quantum computing | under 5s | accurate complete answer or explicit truncation |
| What is the status of my projects? | under 15s | configured repository digest, unavailable rows explicit, no model dependency |
| complex local request | under 60s | grounded answer or explicit failure |

Report all five samples, median and maximum; targets are not guarantees. No more than one progress message per executing natural request, final display reference four characters, full retry IDs preserved. Verify unauthorized user denial using a controlled test identity, not by weakening production authorization. Simulate model failure in tests; do not stop production model services without approval. Cloud remains disabled unless separately authorized. Record source coverage, model residency and resource pressure when available. Mark unmet criteria failed or unverified, not passed. Outstanding: streaming timing, general evidence fallback, Lite recovery and live heartbeat behavior.
