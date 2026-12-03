"""Readiness diagnostic only. Cannot authorize or execute a repair candidate."""
from ci_sentinel_runtime_preflight import preflight, CHECKS
from ci_sentinel_regression_profile import PRODUCTION_PROFILES
from ci_sentinel import REPOSITORIES

def readiness(repository, wsl):
    report = {"state": "disabled", "containment_passed": False,
              "production_enabled": False, "reason": "repository_not_allowed"}
    if repository not in REPOSITORIES:
        return report
    try:
        result = preflight(wsl)
        checks = result.get("checks")
        passed = (result.get("passed") is True
                  and result.get("production_enabled") is False
                  and isinstance(checks, dict) and set(checks) == CHECKS
                  and all(v is True for v in checks.values()))
    except Exception:
        passed = False
    report["containment_passed"] = passed
    if not passed:
        report["reason"] = "containment_unverified"
    elif repository not in PRODUCTION_PROFILES:
        report["reason"] = "no_accepted_profile"
    else:
        report["reason"] = "independent_isolation_not_established"
    return report
