"""Trusted PhrexBot functional acceptance, not an untrusted candidate runner.

Run only in a reviewed checkout. No candidate paths, commands or dynamic imports.
"""
from dataclasses import replace
from ci_sentinel_regression_profile import (
    RegressionProfile, select_profile, PRODUCTION_PROFILES,
)

def check_profile_policy():
    """Return named outcomes for actual PhrexBot profile-policy behavior."""
    profile=RegressionProfile(repository="CodePhrex/PhrexBot",
                              identifier="acceptance-v1",
                              image_digest="a"*64,harness_digest="b"*64)
    registry={profile.repository:profile}
    results={
        "exact_profile":select_profile(profile.repository,profile.identifier,registry) is profile,
        "wrong_identifier":select_profile(profile.repository,"other",registry) is None,
        "cross_repository":select_profile("CodePhrex/PhrexDNA",profile.identifier,
                                          {"CodePhrex/PhrexDNA":profile}) is None,
        "unknown_repository":select_profile("Other/Repo",profile.identifier,registry) is None,
        "production_disabled":not PRODUCTION_PROFILES,
    }
    for field,value in (("timeout_seconds",181),("memory_mib",2049),
                        ("cpu_count",3),("pids_limit",257),
                        ("image_digest","latest"),("harness_digest","bad")):
        try:
            replace(profile,**{field:value})
        except ValueError:
            results["reject_"+field]=True
        else:
            results["reject_"+field]=False
    return results

def acceptance():
    try:
        checks=check_profile_policy()
        return {"passed":len(checks)==11 and all(v is True for v in checks.values()),
                "checks":checks,"production_enabled":False}
    except Exception:
        return {"passed":False,"checks":{},"production_enabled":False}

if __name__=="__main__":
    import json
    result=acceptance()
    print(json.dumps(result,sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
