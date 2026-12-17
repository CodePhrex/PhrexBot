"""Bounded retrieval assessment against current approved evidence, not model comprehension."""
from hashlib import sha256
from brilliance_curriculum import LINUX
from brilliance_enrollment import eligibility
from learning_objectives import LearningObjectives
from research_publication import ResearchPublication
from knowledge_retrieval import KnowledgeRetrieval
from source_intake import source_url

def assess(memory,scope,subject):
    scope=LearningObjectives._scope(scope)
    eligibility(subject)
    ResearchPublication(memory)
    targets={item.casefold():set() for _,items in LINUX for item in items}
    with memory._db() as db:
        for row in db.execute("""SELECT o.subject,k.id,k.content,k.source,c.id AS candidate_id,c.source_id,c.url,c.digest
          FROM learning_objectives o JOIN research_candidates c ON c.objective_id=o.id AND c.scope=o.scope
          JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
          JOIN knowledge k ON k.id=r.knowledge_id AND k.scope=r.scope
          WHERE o.scope=? AND r.decision='approved' ORDER BY c.id LIMIT 100""",(scope,)):
            key=row["subject"].casefold()
            if key not in targets:
                continue
            try:
                valid=source_url(row["source_id"])==row["url"]
            except ValueError:
                continue
            if valid and row["source"]=="research:"+row["candidate_id"]+":"+row["url"] and sha256(row["content"].encode("utf-8")).hexdigest()==row["digest"]:
                targets[key].add(row["id"])
    retriever=KnowledgeRetrieval(memory)
    results=[]
    for _,items in LINUX:
        for item in items:
            expected=targets[item.casefold()]
            if not expected:
                results.append({"subject":item,"status":"no_retained_evidence","rank":None})
                continue
            rows=retriever.search(scope,item,limit=5,budget=16000)
            rank=next((i for i,r in enumerate(rows,1) if r["id"] in expected),None)
            results.append({"subject":item,"status":"retrieved" if rank is not None else "retrieval_miss","rank":rank})
    return results

def assessment_report(memory,scope,arg):
    if arg.casefold().split()!=["assess","linux"]:
        return "Usage: /phrex learn assess Linux"
    rows=assess(memory,scope,"linux")
    tested=sum(r["status"]!="no_retained_evidence" for r in rows)
    hits=sum(r["status"]=="retrieved" for r in rows)
    lines=[f"Linux retrieval assessment: {tested}/{len(rows)} objectives testable; {hits}/{tested} retrieved within top 5 (content budget 16000).",
           "Retrieval hit rate: "+(f"{100*hits/tested:.1f}%" if tested else "not assessed")]
    lines.extend(r["subject"]+": "+r["status"]+(f" (rank {r['rank']})" if r["rank"] is not None else "") for r in rows if r["status"]!="no_retained_evidence")
    lines.append("Measures record retrieval only, not factual accuracy, reasoning or mastery. Untestable objectives are not passes.")
    return "\n".join(lines)
