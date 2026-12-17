"""Unified administrator learning overview; no implicit enrollment."""
from brilliance_enrollment import enrollment_command
from brilliance_coverage import coverage
from brilliance_assessment import assess

def unified(memory,scope,action,arg):
    if action=="master":
        words=arg.casefold().split()
        if words==["linux"]:
            return enrollment_command(memory,scope,"enroll Linux")
        if words==["linux","confirm"]:
            return enrollment_command(memory,scope,"enroll Linux confirm")
        return "Usage: /phrex master Linux [confirm]"
    if arg:
        return "Usage: /phrex brilliance"
    domains=coverage(memory,scope,"Linux")
    items=[i for d in domains for i in d["objectives"]]
    results=assess(memory,scope,"Linux")
    tested=sum(r["status"]!="no_retained_evidence" for r in results)
    hits=sum(r["status"]=="retrieved" for r in results)
    return ("PHREX BRILLIANCE | Linux\n"
        +str(len(domains))+" domains; "+str(len(items))+" objectives; "
        +str(sum(i["routable"] for i in items))+" routable.\n"
        +str(sum(i["state"]=="published" for i in items))+" retained published evidence; "
        +str(sum(i["state"]=="quarantined" for i in items))+" quarantined.\n"
        +"Retrieval assessment: "+str(hits)+"/"+str(tested)+" testable objectives retrieved.\n"
        +"Use /phrex master Linux for enrollment preview. No mastery or factual accuracy claim.")
