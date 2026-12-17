"""Bounded semantic association proposals from existing local vector cache only."""
import math
import struct
from neural_nexus import NeuralNexus,ident,revision
from learning_objectives import LearningObjectives
from knowledge_vectors import KnowledgeVectors
from local_embeddings import LocalEmbeddings

def decode(row):
    dimensions=row["dimensions"]
    if type(dimensions) is not int or not 1<=dimensions<=4096:
        return None
    data=row["vector"]
    if not isinstance(data,bytes) or len(data)!=dimensions*4:
        return None
    try:
        return KnowledgeVectors.normalize(struct.unpack("<"+"f"*dimensions,data))
    except (ValueError,OverflowError,struct.error):
        return None

def semantic_proposals(memory,scope,node,model,*,enabled=False,limit=10,threshold=0.65):
    scope=LearningObjectives._scope(scope)
    node=ident(node)
    if enabled is not True:
        return {"status":"disabled","proposals":[]}
    # Constructor validates model name, but makes no network requests.
    LocalEmbeddings(model)
    if type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid proposal limit")
    if type(threshold) not in (int,float) or not math.isfinite(threshold) or not 0<=threshold<=1:
        raise ValueError("Invalid similarity threshold")
    NeuralNexus(memory)
    KnowledgeVectors(memory)
    with memory._db() as db:
        db.execute("BEGIN")
        root=db.execute("SELECT * FROM knowledge WHERE scope=? AND id=?",(scope,node)).fetchone()
        if root is None:
            return {"status":"unavailable","proposals":[]}
        vector=db.execute("SELECT dimensions,vector FROM knowledge_vectors WHERE entry_id=? AND model=?",(node,model)).fetchone()
        query=decode(vector) if vector else None
        if query is None:
            return {"status":"root_vector_unavailable","proposals":[]}
        rows=db.execute("""SELECT k.*,v.dimensions,v.vector FROM knowledge k
            JOIN knowledge_vectors v ON k.id=v.entry_id
            WHERE k.scope=? AND k.id!=? AND v.model=? AND v.dimensions=?
            ORDER BY k.created_at DESC,k.id LIMIT 201""",(scope,node,model,len(query))).fetchall()
        linked=set()
        for edge in db.execute("SELECT origin,target FROM nexus_edges WHERE scope=? AND (origin=? OR target=?)",(scope,node,node)):
            linked.add(edge["target"] if edge["origin"]==node else edge["origin"])
        proposals=[]
        invalid=0
        for row in rows[:200]:
            if row["id"] in linked:
                continue
            values=decode(row)
            if values is None:
                invalid+=1
                continue
            score=max(-1.0,min(1.0,math.fsum(a*b for a,b in zip(query,values))))
            if score>=threshold:
                proposals.append({"id":row["id"],"subject":row["subject"],"revision":revision(row),
                                  "score":score,"relation":"related_to","status":"unconfirmed_semantic_proposal"})
        proposals.sort(key=lambda item:(-item["score"],item["id"]))
        return {"status":"ok","root":node,"root_revision":revision(root),"model":model,
                "examined":min(len(rows),200),"invalid_vectors":invalid,"window_truncated":len(rows)>200,
                "threshold":threshold,"proposals":proposals[:limit],
                "method":"cached cosine similarity, not factual validation or model identity attestation"}
