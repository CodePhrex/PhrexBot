"""Explicit evidence attachments for asserted Nexus edges; never certify truth."""
from datetime import datetime,timezone
from neural_nexus import NeuralNexus,ident,revision
from learning_objectives import LearningObjectives

class NexusProvenance:
    def __init__(self,memory):
        self.memory=memory
        NeuralNexus(memory)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS nexus_evidence(
                scope TEXT NOT NULL,edge_id TEXT NOT NULL,knowledge_id TEXT NOT NULL,
                knowledge_revision TEXT NOT NULL,actor TEXT NOT NULL,attached_at TEXT NOT NULL,
                PRIMARY KEY(scope,edge_id,knowledge_id))""")
            db.execute("CREATE INDEX IF NOT EXISTS nexus_evidence_record ON nexus_evidence(scope,knowledge_id)")
            db.execute("""CREATE TRIGGER IF NOT EXISTS nexus_evidence_edge_delete AFTER DELETE ON nexus_edges
                BEGIN DELETE FROM nexus_evidence WHERE scope=old.scope AND edge_id=old.id; END""")
            for event in ("DELETE","UPDATE"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS nexus_evidence_record_{event.lower()} AFTER {event} ON knowledge
                    BEGIN DELETE FROM nexus_evidence WHERE scope=old.scope AND knowledge_id=old.id; END""")

    @staticmethod
    def _current_edge(db,scope,edge_id):
        edge=db.execute("SELECT * FROM nexus_edges WHERE scope=? AND id=?",(scope,edge_id)).fetchone()
        if edge is None:
            return None
        endpoints={r["id"]:r for r in db.execute("SELECT * FROM knowledge WHERE scope=? AND id IN (?,?)",(scope,edge["origin"],edge["target"]))}
        if len(endpoints)!=2 or revision(endpoints[edge["origin"]])!=edge["origin_revision"] or revision(endpoints[edge["target"]])!=edge["target_revision"]:
            return None
        return edge

    def attach(self,scope,edge_id,knowledge_id,*,actor,confirm=False):
        scope=LearningObjectives._scope(scope)
        edge_id,knowledge_id=ident(edge_id),ident(knowledge_id)
        if confirm is not True or actor!=scope.split(":")[1]:
            raise ValueError("Unconfirmed or invalid evidence actor")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            edge=self._current_edge(db,scope,edge_id)
            row=db.execute("SELECT * FROM knowledge WHERE scope=? AND id=?",(scope,knowledge_id)).fetchone()
            if edge is None or row is None:
                raise ValueError("Relationship or evidence unavailable")
            if knowledge_id in (edge["origin"],edge["target"]):
                raise ValueError("Evidence must be a separate record")
            rev=revision(row)
            old=db.execute("SELECT knowledge_revision FROM nexus_evidence WHERE scope=? AND edge_id=? AND knowledge_id=?",(scope,edge_id,knowledge_id)).fetchone()
            if old and old["knowledge_revision"]==rev:
                return False
            if old:
                raise ValueError("Stale evidence attachment")
            if db.execute("SELECT COUNT(*) FROM nexus_evidence WHERE scope=? AND edge_id=?",(scope,edge_id)).fetchone()[0]>=10:
                raise ValueError("Evidence attachment capacity reached")
            db.execute("INSERT INTO nexus_evidence VALUES (?,?,?,?,?,?)",(scope,edge_id,knowledge_id,rev,actor,datetime.now(timezone.utc).isoformat()))
            return True

    def inspect(self,scope,edge_id):
        scope=LearningObjectives._scope(scope)
        edge_id=ident(edge_id)
        with self.memory._db() as db:
            db.execute("BEGIN")
            edge=self._current_edge(db,scope,edge_id)
            if edge is None:
                return None
            evidence=[]
            for row in db.execute("""SELECT e.knowledge_id,e.knowledge_revision,e.actor AS attached_by,e.attached_at,
                    k.subject,k.content,k.source,k.created_at,k.actor
                    FROM nexus_evidence e JOIN knowledge k ON k.scope=e.scope AND k.id=e.knowledge_id
                    WHERE e.scope=? AND e.edge_id=? ORDER BY e.attached_at,e.knowledge_id LIMIT 10""",(scope,edge_id)):
                if revision(row)==row["knowledge_revision"]:
                    evidence.append({k:row[k] for k in ("knowledge_id","knowledge_revision","attached_by","attached_at","source")})
            return {"edge_id":edge_id,"relation":edge["relation"],"origin":edge["origin"],"target":edge["target"],
                    "status":"asserted_with_attached_evidence" if evidence else "asserted_without_attached_evidence","evidence":evidence}

    def detach(self,scope,edge_id,knowledge_id,*,confirm=False):
        scope=LearningObjectives._scope(scope)
        edge_id,knowledge_id=ident(edge_id),ident(knowledge_id)
        if confirm is not True:
            raise ValueError("Explicit confirmation required")
        with self.memory._db() as db:
            return db.execute("DELETE FROM nexus_evidence WHERE scope=? AND edge_id=? AND knowledge_id=?",(scope,edge_id,knowledge_id)).rowcount==1
