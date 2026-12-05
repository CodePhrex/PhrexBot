"""Bounded local lexical association proposals; never writes graph edges."""
import re
from neural_nexus import NeuralNexus,ident,revision
from learning_objectives import LearningObjectives

STOP=frozenset("the a an of to in on for and or is are was were be with as by from that this it at".split())
def terms(text):
    return set(re.findall(r"[a-z0-9]{3,}",text.casefold())[:512])-STOP

def discover(memory,scope,node,*,limit=10):
    scope=LearningObjectives._scope(scope)
    node=ident(node)
    if type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid discovery limit")
    NeuralNexus(memory)
    with memory._db() as db:
        db.execute("BEGIN")
        root=db.execute("SELECT * FROM knowledge WHERE scope=? AND id=?",(scope,node)).fetchone()
        if root is None:
            return None
        # Explicitly bounded recent-record window; never claim exhaustive discovery.
        rows=db.execute("SELECT * FROM knowledge WHERE scope=? AND id!=? ORDER BY created_at DESC,id LIMIT 201",(scope,node)).fetchall()
        truncated=len(rows)>200
        rows=rows[:200]
        linked=set()
        for edge in db.execute("SELECT origin,target FROM nexus_edges WHERE scope=? AND (origin=? OR target=?)",(scope,node,node)):
            linked.add(edge["target"] if edge["origin"]==node else edge["origin"])
        base=terms(root["subject"]+" "+root["content"][:4000])
        results=[]
        for row in rows:
            if row["id"] in linked:
                continue
            other=terms(row["subject"]+" "+row["content"][:4000])
            shared=base & other
            if len(shared)<2:
                continue
            score=len(shared)/len(base|other)
            results.append({"id":row["id"],"subject":row["subject"],"revision":revision(row),
                            "shared_terms":sorted(shared)[:10],"score":score,"relation":"related_to",
                            "status":"unconfirmed_lexical_proposal"})
        results.sort(key=lambda r:(-r["score"],r["id"]))
        return {"root":node,"root_revision":revision(root),"examined":len(rows),
                "window_truncated":truncated,"proposals":results[:limit],
                "method":"lexical Jaccard overlap, not semantic validation"}
