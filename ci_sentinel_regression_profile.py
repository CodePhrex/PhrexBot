"""Controller-owned regression profile metadata; no candidate execution."""
from dataclasses import dataclass
import re
from ci_sentinel import REPOSITORIES

SHA256 = re.compile(r"^[a-f0-9]{64}$")
PROFILE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

@dataclass(frozen=True)
class RegressionProfile:
    repository: str
    identifier: str
    image_digest: str
    harness_digest: str
    timeout_seconds: int = 30
    memory_mib: int = 512
    cpu_count: int = 1
    pids_limit: int = 128

    def __post_init__(self):
        if self.repository not in REPOSITORIES:
            raise ValueError("unauthorized repository")
        if not isinstance(self.identifier,str) or not PROFILE_ID.fullmatch(self.identifier):
            raise ValueError("invalid profile identifier")
        for digest in (self.image_digest,self.harness_digest):
            if not isinstance(digest,str) or not SHA256.fullmatch(digest):
                raise ValueError("immutable SHA256 digest required")
        for value, ceiling in ((self.timeout_seconds,180),(self.memory_mib,2048),
                               (self.cpu_count,2),(self.pids_limit,256)):
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ValueError("resource limit outside policy")

def select_profile(repository, identifier, profiles):
    """Select only an exact controller-supplied profile, never commands from CI logs."""
    if repository not in REPOSITORIES:
        return None
    profile = profiles.get(repository)
    if type(profile) is not RegressionProfile:
        return None
    if profile.repository != repository or profile.identifier != identifier:
        return None
    return profile

# Empty until repository-specific harnesses and isolation are independently accepted.
PRODUCTION_PROFILES = {}
