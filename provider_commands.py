"""Private, content-free provider reports; no external requests."""
import sqlite3
from threading import Lock
from time import monotonic
import requests
from cloud_provider import GroqProvider
from adaptive_routing import PROVIDERS as REGISTRY
from adaptive_metrics import measure

_benchmark_lock = Lock()

def benchmark(cloud, identity):
    if not _benchmark_lock.acquire(blocking=False):
        return "Benchmark already running."
    try:
        engines = cloud.engines if isinstance(cloud, ProviderChain) else [("single", cloud)]
        lines = ["PHREX | Provider benchmark (one public greeting per configured provider)"]
        deadline = monotonic() + 90
        for _, engine in engines:
            if monotonic() >= deadline:
                lines.append("Remaining providers not tested; admission budget exhausted.")
                break
            label = next((name for name, cls in [("Groq", GroqProvider)] + [(v[0],v[1]) for v in REGISTRY.values()] if isinstance(engine, cls)), None)
            if label is None:
                continue
            start = monotonic()
            try:
                result = measure(label, lambda: engine.answer("hello", public_approved=True, **identity))
                status = "response generated" if isinstance(result,str) and result.strip() else "no answer"
            except PermissionError:
                return "Benchmark authorization denied."
            except (RuntimeError, requests.RequestException):
                status = "unavailable"
            lines.append(f"{label}: {status}; {int((monotonic()-start)*1000)}ms")
        return "\n".join(lines) if len(lines)>1 else "No eligible runtime cloud providers."
    finally:
        _benchmark_lock.release()
from adaptive_routing import cloud_configuration, ProviderChain
from historical_metrics import History
from runtime_paths import data_root
from token_usage import PROVIDERS
from contextlib import closing
from datetime import datetime, timezone

def provider_report(question, *, user, team, expected_team, administrators, cloud=None):
    if not expected_team or team != expected_team or not user or user == "*" or user not in administrators:
        return "Administrator access required."
    command = " ".join(question.lower().split())
    if command == "providers dashboard":
        from os import getenv
        identity = dict(user=user, team=team, expected_team=expected_team,
                        administrators=administrators, cloud=cloud)
        sections = ["PHREX | Unified Intelligence Dashboard",
                    "Neural Lite: " + ("enabled; readiness unverified" if getenv("PHREX_NEURAL_LITE_ENABLED") == "true" else "disabled"),
                    "Prompt screening: local public-input boundary; external screening inactive",
                    "Voice transcription and synthesis: adapter foundations only; inactive",
                    "Model quotas: local rolling reservation estimates; not provider billing data"]
        for subcommand in ("providers health", "providers quota", "providers metrics", "providers timing"):
            sections.append(provider_report(subcommand, **identity))
        return "\n\n".join(sections)
    if command == "providers timing":
        from timing_dashboard import timing_report
        try:
            return timing_report(data_root() / "inference-timing.db")
        except (sqlite3.Error, OSError, ValueError, KeyError):
            return "PHREX | Inference timing\nTiming observations unavailable."
    if command == "providers benchmark":
        if cloud is None:
            return "PHREX | Provider benchmark\nNo eligible runtime cloud providers; cloud disabled or unavailable."
        return benchmark(cloud, dict(user_id=user, team_id=team, expected_team=expected_team, administrators=administrators))
    lines = [{"providers": "PHREX | Intelligence Center", "providers health": "PHREX | Provider health", "providers quota": "PHREX | Provider quotas", "providers metrics": "PHREX | Historical performance"}.get(command, "PHREX | Intelligence Center")]
    if command in ("providers", "providers health", "providers quota"):
        from os import getenv
        status = "disabled" if getenv("PHREX_CLOUD_ENABLED") != "true" else ("configured; live readiness unverified" if cloud is not None else "enabled; no active runtime provider")
        configured = cloud
        lines.append("Configuration: " + status)
        if command == "providers":
            lines.append("Supported cloud providers: Groq, Gemini, Cerebras, OpenRouter")
            lines.append("Neural Core: local inference; use /phrex health inference")
        if command == "providers quota":
            if configured is None:
                lines.append("No active runtime cloud quotas.")
            engines = configured.engines if isinstance(configured, ProviderChain) else [(type(configured).__name__.removesuffix("Provider"), configured)]
            for name, engine in engines:
                model_quota = getattr(engine, "model_quota", None)
                if model_quota is not None:
                    from groq_registry import MODELS
                    for model, capability in MODELS.items():
                        if capability != "chat":
                            continue
                        try:
                            snapshot = model_quota.snapshot(model)
                            if snapshot is None:
                                lines.append(model + ": no reservation database")
                                continue
                            for window, row in snapshot.items():
                                lines.append(f"{model} rolling {window}: {row['remaining_requests']} requests and {row['remaining_tokens']} reserved-token capacity remaining")
                        except RuntimeError:
                            lines.append(model + ": model quota unavailable")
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
            if command == "providers health" and cloud is None:
                lines.append("No active runtime cloud circuits.")
            if isinstance(cloud, ProviderChain):
                lines.append("Runtime order: " + ", ".join(name for name, _ in cloud.engines))
            engines = cloud.engines if isinstance(cloud, ProviderChain) else [(type(cloud).__name__.removesuffix("Provider"), cloud)]
            for name, engine in engines:
                circuit = getattr(engine, "circuit", None)
                if circuit is not None:
                    lines.append(name + ": " + circuit.status())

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
    return "Available: providers | providers health | providers quota | providers metrics | providers timing | providers benchmark | providers dashboard."
