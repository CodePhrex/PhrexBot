"""Read-only package and configuration inventory; no connection or activation."""
from pathlib import Path
from standalone_client_cloud_config import configuration_observation

# These files are required by the new service imports, even when the endpoint
# is disabled. Client modules are assessed separately against the CLI package.
SERVICE_MODULES = (
    "standalone_client_cloud_registration.py", "standalone_client_cloud_config.py",
    "standalone_client_cloud_preflight.py", "standalone_client_cloud_rotation.py",
    "standalone_client_cloud_lifecycle.py",
    "standalone_client_cloud_transport.py", "standalone_client_cloud_job.py",
    "standalone_client_cloud_policy.py", "standalone_client_cloud_credentials.py",
    "standalone_cloud_verification.py", "standalone_cloud_authorization.py",
    "cloud_diagnostic_worker.py", "gateway_auth.py", "gateway_http.py",
    "gateway_protocol.py", "gateway_audit.py", "standalone_commands.py",
    "standalone_capabilities.py", "standalone_dispatch.py", "standalone_identity.py",
    "standalone_credentials.py", "adaptive_routing.py", "cloud_provider.py",
    "gemini_provider.py", "openrouter_provider.py", "cerebras_provider.py",
    "groq_registry.py", "groq_selection.py", "model_quota.py", "cloud_quota.py",
    "prompt_screening.py", "token_usage.py", "adaptive_metrics.py", "historical_metrics.py",
    "response_attribution.py", "neural_engine.py", "command_reference.py", "circuit_presentation.py"
)
CLIENT_MODULES = (
    "standalone_cli.py", "standalone_live.py", "standalone_catalog.py",
    "standalone_client_cloud_client.py", "standalone_client_cloud_credentials.py",
    "standalone_client_cloud_policy.py", "standalone_cloud_presentation.py",
    "standalone_runtime_client.py", "standalone_credentials.py", "standalone_chroma.py",
    "gateway_auth.py", "gateway_protocol.py", "standalone_commands.py",
    "standalone_identity.py"
)


def _inventory(root, modules):
    if root is None:
        return {"state": "not assessed", "missing": []}
    path = Path(root)
    if not path.is_absolute():
        raise ValueError("Explicit absolute package directory required")
    missing = []
    for name in modules:
        try:
            item = path / name
            if not item.is_file() or item.is_symlink():
                missing.append(name)
        except OSError:
            missing.append(name)
    return {"state": "incomplete" if missing else "required files present", "missing": missing}


def assess_cloud_package(*, service_root, client_root=None, env=None, clock=None):
    """Only inspect named file presence and provided configuration; no host discovery."""
    config = {"configuration": "not assessed", "credential_remaining_seconds": None}
    if env is not None:
        config = configuration_observation(env, **({} if clock is None else {"clock": clock}))
    return {"service_package": _inventory(service_root, SERVICE_MODULES),
            "client_package": _inventory(client_root, CLIENT_MODULES),
            **config, "package_integrity": "not assessed", "runtime_registration": "not assessed",
            "live_inference": "not assessed", "installation_authorized": False}


def main(argv=None):
    """Explicit package-only CLI; does not load production environment or secrets."""
    import argparse
    import json
    parser = argparse.ArgumentParser(description="Read-only PHREX cloud package inventory")
    parser.add_argument("--service-root", required=True)
    parser.add_argument("--client-root")
    args = parser.parse_args(argv)
    try:
        report = assess_cloud_package(service_root=args.service_root, client_root=args.client_root)
    except (OSError, ValueError):
        print(json.dumps({"error": "Package inventory unavailable", "installation_authorized": False}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["service_package"]["state"] == "required files present" and report["client_package"]["state"] != "incomplete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
