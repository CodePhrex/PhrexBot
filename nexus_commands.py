"""Explicit scoped Nexus operations; caller enforces administrator authorization."""
from neural_nexus import NeuralNexus
from nexus_provenance import NexusProvenance
from learning_objectives import LearningObjectives

USAGE="Usage: /phrex nexus [status | neighbors ID | inspect EDGE | link ORIGIN RELATION TARGET confirm | evidence EDGE RECORD confirm | detach EDGE RECORD confirm | unlink EDGE confirm | explore ID [1-3] | discover ID | retrieve QUERY]"

def nexus_command(memory,scope,arg):
    scope=LearningObjectives._scope(scope)
    words=arg.split()
    if words and words[0] in {"explore","discover","retrieve"}:
        from nexus_explorer import explore_command
        return explore_command(memory,scope,arg)
    graph=NeuralNexus(memory)
    provenance=NexusProvenance(memory)
    if not words or words==["status"]:
        with memory._db() as db:
            edges=db.execute("SELECT COUNT(*) FROM nexus_edges WHERE scope=?",(scope,)).fetchone()[0]
            evidence=db.execute("SELECT COUNT(*) FROM nexus_evidence WHERE scope=?",(scope,)).fetchone()[0]
        return f"NEURAL NEXUS | {edges} stored asserted relationships; {evidence} evidence attachments. Not verified facts."
    if len(words)==2 and words[0]=="neighbors":
        rows=graph.neighbors(scope,words[1],limit=10)
        return "Neural Nexus | asserted links (up to 10)\n"+"\n".join(r["id"]+" | "+r["origin"]+" "+r["relation"]+" "+r["target"] for r in rows) if rows else "No available relationships."
    if len(words)==2 and words[0]=="inspect":
        row=provenance.inspect(scope,words[1])
        if row is None:
            return "Relationship unavailable."
        return "Neural Nexus | "+row["edge_id"]+"\n"+row["origin"]+" "+row["relation"]+" "+row["target"]+"\n"+row["status"]+"\n"+"\n".join(e["knowledge_id"]+" | "+e["knowledge_revision"] for e in row["evidence"])+"\nEvidence attachment is not factual verification."
    if len(words)==5 and words[0]=="link" and words[-1]=="confirm":
        edge,created=graph.link(scope,words[1],words[3],words[2],confirm=True)
        return ("Asserted relationship created. ID " if created else "Relationship already exists. ID ")+edge
    if len(words)==4 and words[-1]=="confirm":
        if words[0]=="evidence":
            created=provenance.attach(scope,words[1],words[2],actor=scope.split(":")[1],confirm=True)
            return "Evidence attached." if created else "Evidence already attached."
        if words[0]=="detach":
            return "Evidence detached." if provenance.detach(scope,words[1],words[2],confirm=True) else "Evidence unavailable."
    if len(words)==3 and words[0]=="unlink" and words[-1]=="confirm":
        return "Relationship removed." if graph.unlink(scope,words[1],confirm=True) else "Relationship unavailable."
    return USAGE
