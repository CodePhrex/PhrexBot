"""Bounded local graph-assisted retrieval. Connections are assertions, not proof."""
import re
from collections import deque
from learning_objectives import LearningObjectives
from neural_memory import NeuralMemory
from neural_nexus import revision
from nexus_provenance import NexusProvenance
from knowledge_retrieval import KnowledgeRetrieval

def retrieve(memory,scope,query,*,enabled=False,limit=10,budget=4000,depth=2):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled","records":[]}
    query=NeuralMemory._validate(query,512)
    if type(limit) is not int or not 1<=limit<=20 or type(budget) is not int or not 1<=budget<=16000 or type(depth) is not int or not 1<=depth<=3:
        raise ValueError("Invalid retrieval bounds")
    terms=list(dict.fromkeys(re.findall(r"[^\W_]+",query.casefold())))[:16]
    if not terms:
        return {"status":"ok","records":[],"connections":[],"truncated":False}
    expression=" OR ".join('"'+term+'"' for term in terms)
    KnowledgeRetrieval(memory)
    NexusProvenance(memory)
    with memory._db() as db:
        db.execute("BEGIN")
        seeds=db.execute("""SELECT k.* FROM knowledge_fts JOIN knowledge k ON k.rowid=knowledge_fts.rowid
            WHERE knowledge_fts MATCH ? AND k.scope=?
            ORDER BY bm25(knowledge_fts,3.0,1.0),k.id LIMIT ?""",(expression,scope,min(5,limit))).fetchall()
        if not seeds:
            return {"status":"ok","records":[],"connections":[],"truncated":False}
        edges=db.execute("SELECT * FROM nexus_edges WHERE scope=? ORDER BY id LIMIT 501",(scope,)).fetchall()
        if len(edges)>500:
            raise ValueError("Graph capacity exceeded")
        cache={r["id"]:r for r in seeds}
        def record(node):
            if node not in cache:
                cache[node]=db.execute("SELECT * FROM knowledge WHERE scope=? AND id=?",(scope,node)).fetchone()
            return cache[node]
        adjacency={}
        for edge in edges:
            a,b=record(edge["origin"]),record(edge["target"])
            if a is None or b is None or revision(a)!=edge["origin_revision"] or revision(b)!=edge["target_revision"]:
                continue
            adjacency.setdefault(a["id"],[]).append((b["id"],edge))
            adjacency.setdefault(b["id"],[]).append((a["id"],edge))
        selected={r["id"]:{"kind":"lexical","distance":0,"via_edge":None} for r in seeds}
        queue=deque(selected)
        connections={}
        truncated=False
        while queue:
            node=queue.popleft()
            distance=selected[node]["distance"]
            if distance>=depth:
                continue
            for target,edge in adjacency.get(node,[]):
                if target not in selected:
                    if len(selected)>=limit:
                        truncated=True
                        continue
                    selected[target]={"kind":"graph","distance":distance+1,"via_edge":edge["id"]}
                    queue.append(target)
                if edge["id"] not in connections:
                    if len(connections)>=50:
                        truncated=True
                        continue
                    connections[edge["id"]]={k:edge[k] for k in ("id","origin","target","relation")}
        # Attachments are additional records, not traversal nodes or validated facts.
        for edge_id,edge in connections.items():
            attached=[]
            for item in db.execute("""SELECT knowledge_id,knowledge_revision FROM nexus_evidence
                WHERE scope=? AND edge_id=? ORDER BY attached_at,knowledge_id LIMIT 10""",(scope,edge_id)):
                evidence=record(item["knowledge_id"])
                if evidence is None or revision(evidence)!=item["knowledge_revision"]:
                    continue
                node=evidence["id"]
                if node not in selected:
                    if len(selected)>=limit:
                        truncated=True
                        continue
                    selected[node]={"kind":"attached_evidence","distance":None,"via_edge":edge_id}
                attached.append(node)
            edge["evidence_ids"]=attached
        results=[]
        for node,meta in selected.items():
            if budget<=0:
                truncated=True
                break
            row=record(node)
            content=row["content"][:min(2000,budget)]
            budget-=len(content)
            results.append({"id":node,"subject":row["subject"],"source":row["source"],
                            "revision":revision(row),"content":content,**meta})
            if len(content)<len(row["content"]):
                truncated=True
        returned={row["id"] for row in results}
        links=[]
        for edge in connections.values():
            if edge["origin"] in returned and edge["target"] in returned:
                edge["evidence_ids"]=[n for n in edge["evidence_ids"] if n in returned]
                links.append(edge)
        return {"status":"ok","records":results,"connections":links,"truncated":truncated,
                "method":"lexical seeds, bounded asserted links and attached evidence; not logical inference"}
