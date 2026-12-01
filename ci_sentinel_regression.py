"""Regression evidence gate. No built-in executor or integration authority."""
import sqlite3
from contextlib import closing
from ci_sentinel import REPOSITORIES
from ci_sentinel_validation import ValidationLedger
from ci_sentinel_candidate_review import inspect_candidate

def validate(path, item, root, git, profiles, runner=None, *,
             isolation_accepted=False, inspector=inspect_candidate):
    """Only a trusted local controller may supply profiles and isolated runner.

    Runner must compare original failing baseline and candidate in separate
    isolated environments, independently of the candidate agent.
    """
    repo = item.get("repository")
    if repo not in REPOSITORIES or isolation_accepted is not True or runner is None:
        return "disabled"
    profile = profiles.get(repo)
    if not isinstance(profile, str) or not profile or len(profile)>128:
        return "disabled"
    ledger = ValidationLedger(path)
    if ledger.inspect(item, root, git, inspector) != "review_required":
        return "quarantined"
    key = tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))
    with closing(sqlite3.connect(path)) as db:
        row = db.execute("""SELECT patch_sha256 FROM ci_candidate_validation
            WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?""",key).fetchone()
    digest = row[0]
    try:
        evidence = runner(dict(item), digest, profile)
    except Exception:
        evidence = None
    # Recheck the actual candidate, not the runner's claimed fingerprint.
    if ledger.inspect(item, root, git, inspector) != "review_required":
        return "quarantined"
    passed = (isinstance(evidence, dict)
              and evidence.get("head_sha") == key[3]
              and evidence.get("patch_sha256") == digest
              and evidence.get("profile") == profile
              and evidence.get("baseline_failed") is True
              and evidence.get("candidate_passed") is True
              and evidence.get("isolated") is True)
    status = "passed" if passed else "unverified"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        cur = db.execute("""UPDATE ci_candidate_validation SET regression_status=?
            WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?
            AND patch_sha256=? AND disposition='review_required'
            AND EXISTS (SELECT 1 FROM ci_repair r WHERE
            r.repository=? AND r.run_id=? AND r.attempt=? AND r.head_sha=?
            AND r.state='dispatched' AND r.receipt=?)""",
            (status,*key,digest,*key,item.get("receipt")))
        return status if cur.rowcount == 1 else "quarantined"
