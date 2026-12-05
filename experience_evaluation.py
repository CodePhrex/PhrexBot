"""Bounded descriptive experience evaluation, not accuracy or causal inference."""
from collections import Counter
from learning_objectives import LearningObjectives
from experience_lessons import TEMPLATES,_revision

def evaluate_experiences(memory,scope,*,enabled=False,limit=100):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled"}
    if type(limit) is not int or not 1<=limit<=1000:
        raise ValueError("Invalid evaluation limit")
    # Both populations and evidence integrity checks share one read snapshot.
    with memory._db() as db:
        db.execute("BEGIN")
        total=db.execute("SELECT COUNT(*) FROM operational_experiences WHERE scope=?",(scope,)).fetchone()[0]
        rows=db.execute("SELECT * FROM operational_experiences WHERE scope=? ORDER BY recorded_at DESC,id LIMIT ?",(scope,limit)).fetchall()
        states=Counter()
        outcomes=Counter()
        eligible=0
        for row in rows:
            outcomes[row["outcome"]]+=1
            template=TEMPLATES.get((row["kind"],row["outcome"]))
            if template is None:
                states["ineligible"]+=1
                continue
            eligible+=1
            lessons=db.execute("SELECT * FROM experience_lessons WHERE scope=? AND experience_id=? AND template_version=1 LIMIT 2",(scope,row["id"])).fetchall()
            if not lessons:
                states["not_proposed"]+=1
                continue
            lesson=lessons[0]
            valid=(len(lessons)==1 and lesson["revision"]==_revision(row) and lesson["lesson"]==template)
            state=lesson["state"]
            if state=="quarantined":
                valid=valid and lesson["reviewed_at"] is None and lesson["reviewer"] is None
            elif state in ("approved","rejected"):
                valid=valid and bool(lesson["reviewed_at"]) and lesson["reviewer"]==scope.split(":")[1]
            else:
                valid=False
            states[state if valid else "invalid"]+=1
    reviewed=states["approved"]+states["rejected"]
    return {
        "status":"ok","total":total,"examined":len(rows),"truncated":total>len(rows),
        "eligible":eligible,"outcomes":{k:outcomes[k] for k in ("success","failure","blocked","unknown")},
        "lesson_states":{k:states[k] for k in ("ineligible","not_proposed","quarantined","approved","rejected","invalid")},
        "reviewed":reviewed,
        "review_coverage_percent":round(100*reviewed/eligible,1) if eligible else None,
        "approved_coverage_percent":round(100*states["approved"]/eligible,1) if eligible else None,
        "verification":"recorded_observations_only",
    }
