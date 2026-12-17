"""Administrator-only experience command routing (authorization by memory_commands)."""
import re
from experience_store import ExperienceStore
from experience_lessons import ExperienceLessons,TEMPLATES

USAGE="Usage: /phrex experience [status|history|lessons|propose ID|approve ID confirm|reject ID confirm|evaluate|retrieve QUERY]"
def experience_command(memory,scope,arg):
    store=ExperienceStore(memory)
    lessons=ExperienceLessons(memory)
    if arg in ("","status","evaluate"):
        from experience_evaluation import evaluate_experiences
        r=evaluate_experiences(memory,scope,enabled=True,limit=1000)
        return ("Experiential Intelligence: recorded observations only.\n"
                +str(r["total"])+" experiences; "+str(r["eligible"])+" eligible.\n"
                +"Outcomes: "+"; ".join(f"{k}: {v}" for k,v in r["outcomes"].items())+"\n"
                +"Lessons: "+"; ".join(f"{k}: {v}" for k,v in r["lesson_states"].items())+"\n"
                +"Review coverage: "+str(r["review_coverage_percent"] if r["review_coverage_percent"] is not None else "unavailable")+"%. Not factual accuracy.")
    if arg=="history":
        rows=store.inventory(scope,limit=10)
        return "Recorded experiences:\n"+"\n".join(f"{r['id']} | {r['kind']} | {r['outcome']}" for r in rows) if rows else "No recorded experiences."
    if arg=="lessons":
        rows=lessons.inventory(scope,limit=5)
        return "Experiential lessons:\n"+"\n".join(f"{r['id']} | {r['state']} | {r['lesson']}" for r in rows) if rows else "No experiential lessons."
    match=re.fullmatch(r"propose ([a-f0-9]{32})",arg)
    if match:
        ident,created=lessons.propose(scope,match[1],enabled=True)
        return ("Lesson quarantined. ID " if created else "Lesson already exists. ID ")+ident
    match=re.fullmatch(r"(approve|reject) ([a-f0-9]{32}) confirm",arg)
    if match:
        decision={"approve":"approved","reject":"rejected"}[match[1]]
        return "Lesson "+decision+". No knowledge publication." if lessons.review(scope,match[2],scope.split(":")[1],decision,confirm=True) else "Lesson unavailable."
    if arg.startswith("retrieve "):
        from experience_retrieval import retrieve_experiences
        r=retrieve_experiences(memory,scope,arg[9:].strip(),enabled=True,limit=5,budget=1200)
        return "Approved experiential matches (recorded observations only):\n"+"\n".join(f"{x['lesson_id']} | {x['lesson']}" for x in r["lessons"]) if r["lessons"] else "No matching approved lessons."
    return USAGE
