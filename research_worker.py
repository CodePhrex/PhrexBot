"""One bounded research cycle, disabled by default; never publishes knowledge."""
import re
from learning_leases import LearningLeases
from research_quarantine import ResearchQuarantine
from research_isolation import acquire_bounded
from source_intake import SourceCandidate

# Explicit vocabulary, not a cloud classifier or a search query.
SOURCE_TERMS = {
    "python-docs": {"python","cpython","python3"},
    "nist-csf": {"nist","csf","cybersecurity"},
    "sqlite-docs": {"sqlite","sqlite3"},
}

def tokens(text):
    return set(re.findall(r"[a-z0-9]+",text.lower()))

def select_source(subject):
    from brilliance_routes import reviewed_route
    route=reviewed_route(subject)
    if route is not None:
        return route
    words=tokens(subject)
    # Unreviewed Linux-specific subjects must not fall through to legacy routes.
    if words & {"linux","bash","gnu","systemd","ubuntu","debian"}:
        return None
    choices=[source for source,terms in SOURCE_TERMS.items() if words & terms]
    return choices[0] if len(choices)==1 else None

def relevant(subject,candidate):
    """Conservative lexical gate, not a factual verification or semantic score."""
    if not isinstance(candidate,SourceCandidate):
        return False
    source=select_source(subject)
    if source is None or candidate.source_id!=source:
        return False
    words=tokens(subject)-{"learn","about","the","and","of","for","a","an","in","to","on"}
    evidence=tokens(candidate.content)
    return bool(words) and words.issubset(evidence)

def run_once(memory,scope,*,enabled=False):
    """Run at most one acquisition; caller must authorize scope and scheduling."""
    if enabled is not True:
        return {"status":"disabled"}
    leases=LearningLeases(memory)
    quarantine=ResearchQuarantine(memory)
    lease=leases.claim(scope,seconds=120)
    if lease is None:
        return {"status":"idle"}
    ident,token=lease["id"],lease["token"]
    def fail(reason):
        accepted=leases.finish(scope,ident,token,success=False)
        return {"status":reason if accepted else "lease_lost","objective_id":ident}
    source=select_source(lease["subject"])
    if source is None:
        return fail("unsupported_subject")
    try:
        candidate=acquire_bounded(source,timeout=30)
        if not relevant(lease["subject"],candidate):
            return fail("insufficient_relevance")
        cid=quarantine.stage(scope,ident,token,candidate)
    except (ValueError,RuntimeError,OSError,TimeoutError):
        return fail("acquisition_rejected")
    if cid is None:
        return {"status":"lease_lost","objective_id":ident}
    return {"status":"quarantined","objective_id":ident,"candidate_id":cid,"source_id":source}
