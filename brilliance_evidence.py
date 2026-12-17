"""Compare exact textual evidence across retained sources, not factual truth."""
import re
from hashlib import sha256
from urllib.parse import urlsplit
from learning_objectives import LearningObjectives
from research_publication import ResearchPublication
from source_intake import source_url

# Conservative publisher grouping; distinct hosts alone do not establish independence.
PUBLISHERS={"python-docs":"Python documentation","nist-csf":"NIST",
            "sqlite-docs":"SQLite","linux-kernel":"Linux kernel documentation",
            "linux-man":"Linux manual pages","linux-bash":"GNU"}

def normalize(text):
    return " ".join(text.casefold().split())

def compare(memory,scope,phrase):
    scope=LearningObjectives._scope(scope)
    if not isinstance(phrase,str) or not 12<=len(phrase.strip())<=200 or len(normalize(phrase).split())<3 or any(ord(c)<32 for c in phrase):
        raise ValueError("Use a phrase of 3 or more words, 12 to 200 characters")
    needle=normalize(phrase)
    ResearchPublication(memory)
    matches={}
    examined=0
    with memory._db() as db:
        for row in db.execute("""SELECT k.content,k.source,c.id,c.source_id,c.url,c.digest
            FROM research_reviews r JOIN research_candidates c ON c.id=r.candidate_id AND c.scope=r.scope
            JOIN knowledge k ON k.id=r.knowledge_id AND k.scope=r.scope
            WHERE r.scope=? AND r.decision='approved' ORDER BY c.id LIMIT 100""",(scope,)):
            publisher=PUBLISHERS.get(row["source_id"])
            if not publisher:
                continue
            try:
                if source_url(row["source_id"])!=row["url"]:
                    continue
            except ValueError:
                continue
            if row["source"]!="research:"+row["id"]+":"+row["url"] or sha256(row["content"].encode("utf-8")).hexdigest()!=row["digest"]:
                continue
            examined+=1
            if re.search(r"(?<!\w)"+re.escape(needle)+r"(?!\w)",normalize(row["content"])):
                matches.setdefault(publisher,set()).add(row["source_id"])
    return {"examined":examined,"publishers":{p:sorted(ids) for p,ids in sorted(matches.items())},
            "status":"multiple_publisher_text_match" if len(matches)>1 else "single_publisher_text_match" if matches else "no_exact_match"}

def comparison_report(memory,scope,arg):
    parts=arg.split(maxsplit=1)
    if len(parts)!=2 or parts[0].casefold()!="verify":
        return "Usage: /phrex learn verify phrase (3 or more words)"
    result=compare(memory,scope,parts[1])
    lines=["Evidence comparison: "+result["status"],"Retained research records examined: "+str(result["examined"])]
    lines.extend(p+" | "+", ".join(ids) for p,ids in result["publishers"].items())
    lines.append("Exact textual overlap only. Publisher independence, factual accuracy, contradiction and comprehension are not established; no match is not disproof.")
    return "\n".join(lines)
