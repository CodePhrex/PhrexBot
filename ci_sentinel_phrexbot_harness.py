"""Trusted static harness acceptance, not candidate execution."""
import ast
import hashlib
from ci_sentinel_regression_profile import RegressionProfile

HARNESS = b"""import ast
import sys
source = sys.stdin.buffer.read(65537)
if len(source) > 65536:
    raise SystemExit(2)
try:
    tree = ast.parse(source)
except (SyntaxError, ValueError):
    raise SystemExit(2)
# Fixed PhrexBot fixture contract: a production activation flag must be false.
matches = [node for node in tree.body if isinstance(node, ast.Assign)
           and any(isinstance(t, ast.Name) and t.id == 'PRODUCTION_ENABLED'
                   for t in node.targets)]
if len(matches) != 1:
    raise SystemExit(2)
value = matches[0].value
if not isinstance(value, ast.Constant) or type(value.value) is not bool:
    raise SystemExit(2)
raise SystemExit(1 if value.value else 0)
"""
FIXTURE_BASELINE = b"PRODUCTION_ENABLED = True\n"
FIXTURE_CANDIDATE = b"PRODUCTION_ENABLED = False\n"
ACCEPTANCE_PROFILE = RegressionProfile(
    repository="CodePhrex/PhrexBot",
    identifier="static-fixture-v1",
    image_digest="5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016",
    harness_digest=hashlib.sha256(HARNESS).hexdigest(),
)
def fixture_harness(profile):
    """Only the exact acceptance profile may retrieve fixed harness bytes."""
    if type(profile) is not RegressionProfile or profile != ACCEPTANCE_PROFILE:
        return None
    if hashlib.sha256(HARNESS).hexdigest() != profile.harness_digest:
        return None
    return HARNESS
