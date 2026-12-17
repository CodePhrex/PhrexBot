"""Bounded, snapshot-consistent traversal of asserted Nexus relationships."""
from collections import deque
from neural_nexus import NeuralNexus,ident,revision
from learning_objectives import LearningObjectives

def explore(memory,scope,start,*,depth=2,limit=25):
    scope=LearningObjectives._scope(scope)
    start=ident(start)
    if type(depth) is not int or not 1<=depth<=3 or type(limit) is not int or not 1<=limit<=50:
        raise ValueError("Invalid traversal bounds")
    NeuralNexus(memory)
    with memory._db() as db:
        db.execute("BEGIN")
        root=db.execute("SELECT id,subject FROM knowledge WHERE scope=? AND id=?",(scope,start)).fetchone()
        if root is None:
            return None
        # Scope capacity is 500; reject corrupted/oversized graph rather than scanning indefinitely.
        edges=db.execute("SELECT * FROM nexus_edges WHERE scope=? ORDER BY id LIMIT 501",(scope,)).fetchall()
        if len(edges)>500:
            raise ValueError("Graph capacity exceeded")
        endpoints={start:root}
        revisions={}
        adjacency={}
        for edge in edges:
            a,b=edge["origin"],edge["target"]
            for node in (a,b):
                if node not in revisions:
                    row=db.execute("SELECT * FROM knowledge WHERE scope=? AND id=?",(scope,node)).fetchone()
                    revisions[node]=revision(row) if row else None
                    if row:
                        endpoints[node]={"id":node,"subject":row["subject"]}
            if revisions[a]!=edge["origin_revision"] or revisions[b]!=edge["target_revision"]:
                continue
            adjacency.setdefault(a,[]).append((b,edge))
            adjacency.setdefault(b,[]).append((a,edge))
        visited={start:0}
        queue=deque([start])
        links={}
        truncated=False
        while queue:
            node=queue.popleft()
            if visited[node]>=depth:
                continue
            for other,edge in adjacency.get(node,[]):
                if other not in visited:
                    if len(visited)>=limit:
                        truncated=True
                        continue
                    visited[other]=visited[node]+1
                    queue.append(other)
                links[edge["id"]]={k:edge[k] for k in ("id","origin","target","relation")}
        return {"root":start,"nodes":[{"id":n,"subject":endpoints[n]["subject"],"distance":d} for n,d in visited.items()],
                "edges":list(links.values()),"truncated":truncated,"depth":depth,
                "semantics":"asserted connections; traversal is bidirectional, not logical inference"}
