"""Opt-in administrator candidate review commands; literal ephemeral delivery by caller."""
import os
import re
from research_publication import ResearchPublication
from source_intake import APPROVED_SOURCES

PAGE_SIZE=1800
USAGE="Usage: /phrex learn candidates [page], review ID [page], approve ID confirm, reject ID confirm, or sources."

def research_command(memory,arg,body,team,administrators):
    if os.getenv("PHREX_RESEARCH_REVIEW_ENABLED")!="1":
        return "Research review disabled."
    try:
        scope,_=ResearchPublication._identity(body,team,administrators,True)
    except PermissionError:
        return "Research review unavailable."
    gate=ResearchPublication(memory)
    if arg.lower()=="sources":
        return "Configured research sources (not proof of accuracy):\n"+"\n".join(k+" | "+v for k,v in sorted(APPROVED_SOURCES.items()))
    match=re.fullmatch(r"candidates(?: ([1-9]|10))?",arg,re.IGNORECASE)
    if match:
        page=int(match[1] or 1)
        with memory._db() as db:
            rows=db.execute("""SELECT c.id,c.source_id,COALESCE(r.decision,'pending') AS decision
                FROM research_candidates c LEFT JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
                WHERE c.scope=? ORDER BY c.staged_at DESC,c.id LIMIT 10 OFFSET ?""",(scope,(page-1)*10)).fetchall()
        return ("Research candidates — page "+str(page)+"\n"+"\n".join(r["id"]+" | "+r["source_id"]+" | "+r["decision"] for r in rows)) if rows else "No research candidates on this page."
    match=re.fullmatch(r"review ([a-f0-9]{32})(?: ([1-9]))?",arg)
    if match:
        row=gate.review(body,team,administrators,match[1],enabled=True)
        if row is None:
            return "Research candidate unavailable."
        page=int(match[2] or 1)
        total=max(1,(len(row["content"])+PAGE_SIZE-1)//PAGE_SIZE)
        if page>total:
            return "Research review page unavailable."
        return ("Research candidate "+row["id"]+" | "+row["decision"]+"\nSubject: "+row["subject"]+
            "\nSource: "+row["url"]+"\nSHA-256: "+row["digest"]+
            "\nPage "+str(page)+"/"+str(total)+" — unverified source material\n"+
            row["content"][(page-1)*PAGE_SIZE:page*PAGE_SIZE])
    match=re.fullmatch(r"(approve|reject) ([a-f0-9]{32}) confirm",arg)
    if match:
        result=gate.decide(body,team,administrators,match[2],approve=match[1]=="approve",confirm=True,enabled=True)
        if result is None:
            return "Research candidate unavailable or already decided."
        return "Research approved. Knowledge ID "+result["knowledge_id"] if result["decision"]=="approved" else "Research rejected."
    return USAGE
