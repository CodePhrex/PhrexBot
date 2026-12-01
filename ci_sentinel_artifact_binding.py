"""Artifact binding contract; does not independently prove Git provenance."""
from dataclasses import dataclass
import hashlib
import re
from ci_sentinel import REPOSITORIES
from ci_sentinel_canonical_artifact import canonicalize
from ci_sentinel_artifact import inspect_archive

@dataclass(frozen=True)
class ArtifactPair:
    repository: str
    head_sha: str
    patch_sha256: str
    baseline: bytes
    candidate: bytes
    baseline_sha256: str
    candidate_sha256: str

def bind_pair(repository, head_sha, expected_patch_sha256, patch, baseline, candidate):
    """Bind immutable bytes; trusted Git reconstruction is a separate prerequisite."""
    if repository not in REPOSITORIES:
        return None
    if not isinstance(head_sha,str) or not re.fullmatch("[a-f0-9]{40}",head_sha):
        return None
    if not isinstance(expected_patch_sha256,str) or not re.fullmatch("[a-f0-9]{64}",expected_patch_sha256):
        return None
    if type(patch) is not bytes or not 0<len(patch)<=1024*1024:
        return None
    if hashlib.sha256(patch).hexdigest()!=expected_patch_sha256:
        return None
    base=canonicalize(baseline)
    fixed=canonicalize(candidate)
    if base is None or fixed is None or base==fixed:
        return None
    return ArtifactPair(repository,head_sha,expected_patch_sha256,base,fixed,
                        hashlib.sha256(base).hexdigest(),hashlib.sha256(fixed).hexdigest())

def verify_pair(pair):
    """Check artifact integrity, not authorization or provenance."""
    if type(pair) is not ArtifactPair or pair.repository not in REPOSITORIES:
        return False
    if not isinstance(pair.head_sha,str) or not re.fullmatch("[a-f0-9]{40}",pair.head_sha):
        return False
    if not isinstance(pair.patch_sha256,str) or not re.fullmatch("[a-f0-9]{64}",pair.patch_sha256):
        return False
    if pair.baseline==pair.candidate:
        return False
    for data,digest in ((pair.baseline,pair.baseline_sha256),(pair.candidate,pair.candidate_sha256)):
        if type(data) is not bytes or inspect_archive(data) is None:
            return False
        if hashlib.sha256(data).hexdigest()!=digest or canonicalize(data)!=data:
            return False
    return True
