"""Scoped curriculum coverage; publication is not comprehension."""
from brilliance_curriculum import LINUX
from brilliance_enrollment import eligibility
from learning_status import inventory
from research_publication import ResearchPublication
from hashlib import sha256

def coverage(memory,scope,subject):
    ready,_=eligibility(subject)
    # Inventory is bounded by the existing 100-objective per-scope capacity.
    rows=inventory(memory,scope,100)
    by_subject={}
    for row in rows:
        by_subject.setdefault(row["subject"].casefold(),row)
    # Verify current retained evidence, not merely a historical approval.
    retained=set()
    with memory._db() as db:
        for row in db.execute("""SELECT o.id,k.content,k.source,c.digest,c.id AS candidate_id,c.url
            FROM learning_objectives o JOIN research_candidates c
            ON c.objective_id=o.id AND c.scope=o.scope
            JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
            JOIN knowledge k ON k.id=r.knowledge_id AND k.scope=r.scope
            WHERE o.scope=? AND r.decision='approved'""",(scope,)):
            if (row["source"]=="research:"+row["candidate_id"]+":"+row["url"]
                and sha256(row["content"].encode("utf-8")).hexdigest()==row["digest"]):
                retained.add(row["id"])
    domains=[]
    for name,items in LINUX:
        objectives=[]
        for item in items:
            row=by_subject.get(item.casefold())
            state=row["state"] if row else "not_enrolled"
            if state=="published" and row["id"] not in retained:
                state="published_evidence_changed_or_removed"
            objectives.append({"subject":item,"routable":item in ready,"state":state})
        domains.append({"name":name,"objectives":objectives})
    return domains

def coverage_report(memory,scope,arg):
    if arg.casefold().split()!=["coverage","linux"]:
        return "Usage: /phrex learn coverage Linux"
    domains=coverage(memory,scope,"linux")
    all_items=[i for d in domains for i in d["objectives"]]
    total=len(all_items)
    def count(items,key,value):
        return sum(i[key]==value for i in items)
    lines=[f"Linux curriculum coverage: {count(all_items,'routable',True)}/{total} routable; {count(all_items,'state','published')}/{total} retained published evidence."]
    for domain in domains:
        items=domain["objectives"]
        lines.append(domain["name"]+": "+", ".join(i["subject"]+" ["+i["state"]+"]" for i in items))
    lines.append("Coverage is not factual verification or comprehension.")
    return "\n".join(lines)
