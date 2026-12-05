"""Bounded textual graph visualization and local retrieval previews for Slack."""
from html import escape
from nexus_traversal import explore
from nexus_discovery import discover
from nexus_retrieval import retrieve

def label(value):
    # Never emit raw markup, line breaks or control characters from knowledge.
    return escape(" ".join("".join(c if c.isprintable() else " " for c in value).split())[:48],quote=False)

def explore_command(memory,scope,arg):
    words=arg.split()
    if len(words) in (2,3) and words[0]=="explore":
        if len(words)==3 and words[2] not in ("1","2","3"):
            return "Usage: /phrex nexus explore ID [1-3]"
        depth=int(words[2]) if len(words)==3 else 2
        graph=explore(memory,scope,words[1],depth=depth,limit=8)
        if graph is None:
            return "Knowledge record unavailable."
        nodes=graph["nodes"]
        aliases={n["id"]:str(i+1) for i,n in enumerate(nodes)}
        lines=["NEURAL NEXUS | Graph explorer","Asserted relationships; not logical inference."]
        for n in nodes:
            lines.append("  "*n["distance"]+aliases[n["id"]]+". "+label(n["subject"])+" | "+n["id"])
        for edge in graph["edges"][:10]:
            lines.append(aliases[edge["origin"]]+" --"+edge["relation"]+"--> "+aliases[edge["target"]])
        if graph["truncated"] or len(graph["edges"])>10:
            lines.append("Bounded preview; additional connections omitted.")
        return "\n".join(lines)
    if len(words)==2 and words[0]=="discover":
        result=discover(memory,scope,words[1],limit=5)
        if result is None:
            return "Knowledge record unavailable."
        lines=["NEURAL NEXUS | Lexical proposals",f"Examined {result['examined']} recent records; no links created."]
        for row in result["proposals"]:
            lines.append(row["id"]+" | "+label(row["subject"])+" | "+format(row["score"],".2f"))
        if not result["proposals"]:
            lines.append("No proposals.")
        if result["window_truncated"]:
            lines.append("Recent-record window limited.")
        lines.append("Similarity is not factual validation. Review before linking.")
        return "\n".join(lines)
    if words and words[0]=="retrieve":
        query=arg.partition(" ")[2].strip()
        if not query:
            return "Usage: /phrex nexus retrieve QUERY"
        result=retrieve(memory,scope,query,enabled=True,limit=5,budget=1000,depth=2)
        lines=["NEURAL NEXUS | Graph-assisted retrieval","Local records and asserted links; not verified facts."]
        for row in result["records"]:
            lines.append(row["id"]+" | "+row["kind"]+" | "+label(row["subject"]))
        if not result["records"]:
            lines.append("No matching records.")
        if result["truncated"]:
            lines.append("Bounded preview; content not displayed.")
        return "\n".join(lines)
    return "Usage: /phrex nexus explore ID [1-3], discover ID, or retrieve QUERY"
