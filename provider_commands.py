"""Private, content-free provider reports; no external requests."""
import sqlite3
from adaptive_routing import cloud_configuration, ProviderChain
from historical_metrics import History
from runtime_paths import data_root
from token_usage import PROVIDERS
from contextlib import closing
from datetime import datetime, timezone

def provider_report(question, *, user, team, expected_team, administrators, cloud=None):
    if not expected_team or team != expected_team or not user or user == "*" or user not in administrators:
        return "Administrator access required."
    command = question.strip().lower()
    lines = ["PHREX | Intelligence Center"]
    if command in ("providers", "providers health", "providers quota"):
        status, configured = cloud_configuration()
        lines.append("Configuration: " + status)
        if command == "providers quota":
            engines = configured.engines if isinstance(configured, ProviderChain) else [(type(configured).__name__.removesuffix("Provider"), configured)]
            for name, engine in engines:
                quota = getattr(engine, "quota", None)
                if quota is not None:
                    try:
                        q = quota.snapshot()
                        lines.append(f"{name}: {q['requests']} requests; {q['remaining_requests']} remaining; {q['reserved_tokens']} reserved tokens; {q['remaining_reserved_tokens']} remaining (UTC day)")
                    except RuntimeError:
                        lines.append(name + ": quota unavailable")
            try:
                path = data_root()/"token-usage.db"
                if path.is_file():
                    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
                        rows = db.execute("SELECT provider,samples,tokens FROM usage WHERE day=?", (datetime.now(timezone.utc).date().isoformat(),)).fetchall()
                    for name, samples, tokens in rows:
                        if name in PROVIDERS and type(samples) is int and type(tokens) is int and min(samples,tokens)>=0:
                            lines.append(f"{name}: {tokens} reported tokens across {samples} observations")
                else:
                    lines.append("No token observations recorded.")
            except (sqlite3.Error, OSError, ValueError, KeyError):
                lines.append("Token observations unavailable.")
        else:
            lines.append("Live readiness not tested by this command.")
            if isinstance(cloud, ProviderChain):
                lines.append("Runtime order: " + ", ".join(name for name, _ in cloud.engines))
        return "\n".join(lines)
    if command == "providers metrics":
        try:
            path = data_root()/"inference-history.db"
            rows = History(path).summary(7) if path.is_file() else {}
            for name, row in rows.items():
                lines.append(f"{name}: {row['successes']}/{row['attempts']} completed; median {row['median_ms']}ms; p95 {row['p95_ms']}ms (7 days)")
            if not rows:
                lines.append("No historical observations.")
            lines.append("Aggregate cloud and individual provider counts overlap.")
        except (sqlite3.Error, OSError, ValueError, KeyError):
            lines.append("Historical metrics unavailable.")
        return "\n".join(lines)
    return "Available: providers | providers health | providers quota | providers metrics. Benchmark not available."
