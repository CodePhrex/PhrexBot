"""Scoped, explicitly asserted relationships between current knowledge revisions."""
import re,json
from hashlib import sha256
from datetime import datetime,timezone
from uuid import uuid4
from learning_objectives import LearningObjectives

RELATIONS=frozenset({"related_to","supports","contradicts","depends_on","explains"})
def ident(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{32}",value):
        raise ValueError("Invalid knowledge identity")
    return value

def revision(row):
    return sha256(json.dumps([row["subject"],row["content"],row["source"],row["created_at"],row["actor"]],ensure_ascii=True,separators=(",",":")).encode()).hexdigest()

class NeuralNexus:
    def __init__(self,memory):
        self.memory=memory
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS nexus_edges(
                id TEXT PRIMARY KEY,scope TEXT NOT NULL,origin TEXT NOT NULL,target TEXT NOT NULL,
                relation TEXT NOT NULL,origin_revision TEXT NOT NULL,target_revision TEXT NOT NULL,
                created_at TEXT NOT NULL, UNIQUE(scope,origin,target,relation,origin_revision,target_revision))""")
            db.execute("CREATE INDEX IF NOT EXISTS nexus_origin ON nexus_edges(scope,origin)")
            db.execute("CREATE INDEX IF NOT EXISTS nexus_target ON nexus_edges(scope,target)")
            for event in ("DELETE","UPDATE"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS nexus_invalidate_{event.lower()} AFTER {event} ON knowledge
                    BEGIN DELETE FROM nexus_edges WHERE scope=old.scope AND (origin=old.id OR target=old.id); END""")

    def link(self,scope,origin,target,relation,*,confirm=False):
        scope=LearningObjectives._scope(scope)
        origin,target=ident(origin),ident(target)
        if confirm is not True or origin==target or not isinstance(relation,str) or relation not in RELATIONS:
            raise ValueError("Invalid or unconfirmed relationship")
        if relation=="related_to":
            origin,target=sorted((origin,target))
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            rows={r["id"]:r for r in db.execute("SELECT * FROM knowledge WHERE scope=? AND id IN (?,?)",(scope,origin,target))}
            if len(rows)!=2:
                raise ValueError("Knowledge unavailable")
            revisions=revision(rows[origin]),revision(rows[target])
            existing=db.execute("SELECT id FROM nexus_edges WHERE scope=? AND origin=? AND target=? AND relation=? AND origin_revision=? AND target_revision=?",(scope,origin,target,relation,*revisions)).fetchone()
            if existing:
                return existing["id"],False
            if db.execute("SELECT COUNT(*) FROM nexus_edges WHERE scope=?",(scope,)).fetchone()[0]>=500:
                raise ValueError("Relationship capacity reached")
            edge=uuid4().hex
            db.execute("INSERT INTO nexus_edges VALUES (?,?,?,?,?,?,?,?)",(edge,scope,origin,target,relation,*revisions,datetime.now(timezone.utc).isoformat()))
            return edge,True

    def neighbors(self,scope,node,limit=20):
        scope=LearningObjectives._scope(scope)
        node=ident(node)
        if type(limit) is not int or not 1<=limit<=50:
            raise ValueError("Invalid relationship limit")
        with self.memory._db() as db:
            rows=db.execute("""SELECT * FROM nexus_edges WHERE scope=? AND (origin=? OR target=?)
                ORDER BY created_at DESC,id LIMIT ?""",(scope,node,node,limit))
            result=[]
            for edge in rows:
                endpoints={r["id"]:r for r in db.execute("SELECT * FROM knowledge WHERE scope=? AND id IN (?,?)",(scope,edge["origin"],edge["target"]))}
                if len(endpoints)!=2 or revision(endpoints[edge["origin"]])!=edge["origin_revision"] or revision(endpoints[edge["target"]])!=edge["target_revision"]:
                    continue
                result.append({k:edge[k] for k in ("id","origin","target","relation","created_at")})
            return result

    def unlink(self,scope,edge,*,confirm=False):
        scope=LearningObjectives._scope(scope)
        edge=ident(edge)
        if confirm is not True:
            raise ValueError("Explicit confirmation required")
        with self.memory._db() as db:
            return db.execute("DELETE FROM nexus_edges WHERE scope=? AND id=?",(scope,edge)).rowcount==1
