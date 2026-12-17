"""Discover the shared reference without granting operational privileges."""
from command_reference import GROUPS
from standalone_knowledge_policy import ACTIONS as KNOWLEDGE_ACTIONS

LOCAL = {"help", "capabilities", "model", "clear", "ask"}
SESSION = ("/sessions", "/new", "/open", "/rename", "/delete", "/history", "/status", "/credentials", "/verify", "/startup", "/inference", "/cloud")
PROJECT = {"status", "builds", "progress", "digest", "alerts", "approvals", "security"}

def reserved(command):
    first = command.strip().lower().split(maxsplit=1)
    if not first or first[0] == "explain":
        return False
    return first[0] in ("cloud", "/cloud") or first[0] in KNOWLEDGE_ACTIONS or first[0] in {syntax.split()[0].lower() for _, rows in GROUPS
                         for syntax, *_ in rows if not syntax.startswith("<")}

def help_text(command="help", *, live=False, projects=False, saved=False, knowledge=False):
    parts=command.strip().split(maxsplit=1)
    term=parts[1].strip().lower() if len(parts)>1 else ""
    if term.startswith("search "):
        term=term[7:].strip()
    total=sum(len(rows) for _,rows in GROUPS)
    lines=[f"PHREX | Unified reference: {total} documented entries",
           "Discovery only: full-service commands require their authorized runtime.",
           "LOCAL: help, help all, help search TERM, capabilities, model, clear, ask PROMPT",
           "Use ask PROMPT to discuss a command. Explain remains local inference; private explain requires full service."]
    if live:
        lines.append("Project routing: "+("enabled; credential readiness not guaranteed" if projects else "disabled; use --live-projects"))
        lines.append("Saved conversations: "+("enabled" if saved else "disabled; use --save-history"))
        lines.append("LIVE: "+", ".join(SESSION)+"; saved operations require --save-history.")
        lines.append("Neural Cloud: /cloud status (read-only); /cloud verify, /cloud result (separate --cloud-port); /cloud help.")
        lines.append("Read-only knowledge status: "+("gateway configured; authorization unverified" if knowledge else "disabled; use --knowledge-port with authorized service")+". Commands: memory status, nexus status, learn status, brilliance status.")
        lines.append("Up/Down recall | PgUp/PgDn browse | Tab complete | Esc exit")
    if not term:
        lines.extend(f"{name} ({len(rows)})" for name,rows in GROUPS)
        lines.append("Use help all or help CATEGORY to view syntax and purpose.")
        return "\n".join(lines)
    found=0
    for name,rows in GROUPS:
        matches=[row for row in rows if term=="all" or term in name.lower() or
                 term in " ".join(row[:2]).lower()]
        if not matches: continue
        lines.append("\n"+name.upper())
        for syntax,purpose,*_ in matches:
            first=syntax.split()[0].lower()
            if syntax in ("help","<question>"):
                mode="LOCAL"
            elif live and syntax in ("memory status","nexus [status]","learn status","brilliance","knowledge"):
                mode="KNOWLEDGE STATUS GATEWAY" if knowledge else "FULL SERVICE / KNOWLEDGE GATEWAY"
            elif first in PROJECT:
                mode="PROJECT ENABLED" if projects else "PROJECT SESSION"
            elif live and syntax=="health":
                mode="LOCAL SERVICE STATE"
            else:
                mode="FULL SERVICE"
            lines.append(f"[{mode}] {syntax} - {purpose}")
            found+=1
    if not found: lines.append("No matching reference entries.")
    return "\n".join(lines)

def completions(prefix, *, live=False):
    names=LOCAL | {syntax.split()[0].lower() for _,rows in GROUPS for syntax,*_ in rows
                   if not syntax.startswith("<")}
    if live: names=names | set(SESSION) | {"/help","/clear","/exit"}
    return tuple(sorted(name for name in names if name.startswith(prefix.lower())))
