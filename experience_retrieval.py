"""Read-only retrieval of approved, revision-bound experiential lessons."""
import re
from learning_objectives import LearningObjectives
from experience_lessons import TEMPLATES,_revision

STOP=frozenset(("the","and","for","with","was","were","from","before","that","this","into","its","are","have","has","not","how","what","when","can","should","about"))
def tokens(text):
    return set(re.findall(r"[a-z0-9]{3,}",text.lower()))-STOP

def retrieve_experiences(memory,scope,query,*,enabled=False,limit=5,budget=2000):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled","lessons":[]}
    if not isinstance(query,str) or not query.strip() or len(query)>512 or any(ord(c)<32 or ord(c)==127 for c in query):
        raise ValueError("Invalid retrieval query")
    if type(limit) is not int or not 1<=limit<=20 or type(budget) is not int or not 256<=budget<=8000:
        raise ValueError("Invalid retrieval bounds")
    terms=tokens(query)
    if not terms:
        return {"status":"ok","lessons":[],"examined":0,"truncated":False,"verification":"recorded_observations_only"}
    matches=[]
    with memory._db() as db:
        db.execute("BEGIN")
        rows=db.execute("""SELECT l.id AS lesson_id,l.revision,l.template_version,l.lesson,l.reviewer,l.reviewed_at,
            e.* FROM experience_lessons l JOIN operational_experiences e ON e.scope=l.scope AND e.id=l.experience_id
            WHERE l.scope=? AND l.state='approved' ORDER BY l.created_at DESC,l.id LIMIT 1001""",(scope,)).fetchall()
        for row in rows[:1000]:
            template=TEMPLATES.get((row["kind"],row["outcome"]))
            if template is None or row["template_version"]!=1 or row["lesson"]!=template or row["revision"]!=_revision(row) or row["reviewer"]!=scope.split(":")[1] or not row["reviewed_at"]:
                continue
            matched=terms & tokens(template+" "+row["kind"].replace("_"," ")+" "+row["outcome"])
            if not matched:
                continue
            matches.append({"lesson_id":row["lesson_id"],"experience_id":row["id"],"revision":row["revision"],"lesson":template,"source":row["source"],"kind":row["kind"],"outcome":row["outcome"],"matched_terms":len(matched),"recorded_at":row["recorded_at"]})
    matches.sort(key=lambda r:(-r["matched_terms"],r["lesson_id"]))
    result=[]
    used=0
    seen=set()
    for item in matches:
        # Identical fixed templates do not count as independent corroboration.
        if item["lesson"] in seen:
            continue
        if len(result)>=limit or used+len(item["lesson"])>budget:
            break
        result.append(item)
        seen.add(item["lesson"])
        used+=len(item["lesson"])
    return {"status":"ok","lessons":result,"examined":min(len(rows),1000),"truncated":len(rows)>1000 or len(seen)<len({r["lesson"] for r in matches}),"lesson_chars":used,"verification":"recorded_observations_only"}
