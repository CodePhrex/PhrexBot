from severity import indicator
from navigation import destination
from personality import describe
from templates import template_for
from emoji import command_emoji, STATUS_ICONS, status_icon
import re
from links import github_link
from datetime import datetime, timezone
from brand import NAME, DIVISION, TAGLINE, EMOJI

def escape_slack(value):
    # Escape Slack control characters and neutralize untrusted formatting.
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").translate(str.maketrans({"*":"＊", "_":"＿", "~":"～", "`":"｀", ":":"："}))

def report_symbol(state, command):
    if command == "status":
        return status_icon(state)
    if command == "alerts":
        if state.endswith("none returned"):
            return ":information_source:"
        if re.search(r"\((failure|timed_out|action_required)\)", state):
            return EMOJI["critical"]
    return indicator(state, command) or ":information_source:"

def project_links(url, command):
    if command == "status":
        match = re.fullmatch(r"https://github\.com/CodePhrex/([A-Za-z0-9_.-]+)", url)
        if not match or match.group(1) in {".", ".."}:
            return ""
        return f"\n*Explore:* {STATUS_ICONS['pulls']} <{url}/pulls|Pull requests> · {STATUS_ICONS['workflows']} <{url}/actions|CI workflows>"
    return ""

def workflow_links(url, state, command):
    if command != "alerts":
        return ""
    match = re.fullmatch(r"https://github\.com/CodePhrex/([A-Za-z0-9_.-]+)", url)
    if not match:
        return ""
    try:
        base = github_link(match.group(1), "builds")
    except ValueError:
        return ""
    runs = re.findall(r"\b([0-9]{1,20}) \((failure|timed_out|action_required)\)", state)
    seen = set()
    links = []
    for run, outcome in runs:
        if run not in seen:
            seen.add(run)
            links.append(f"<{base}/runs/{run}|Run {run}>")
        if len(links) == 6:
            break
    return "\n*Investigate:* " + " · ".join(links) if links else ""

def status_summary(lines):
    """Count only recognized status rows, never infer CI or project health."""
    counts = {"open": 0, "clear": 0, "unknown": 0}
    for line in lines:
        match = re.fullmatch(r"([\w.-]+): (.*?) \| (https://github\.com/[\w.-]+/[\w.-]+)", line)
        if match:
            state = match.group(2)
            key = {"Open pull requests present": "open", "No open pull requests": "clear"}.get(state, "unknown")
            counts[key] += 1
        elif re.fullmatch(r"[\w.-]+: Data unavailable", line):
            counts["unknown"] += 1
    if not sum(counts.values()):
        return None
    return {"type": "section", "fields": [
        {"type": "plain_text", "text": f"{STATUS_ICONS['projects']} Projects reported\n{sum(counts.values())}"},
        {"type": "plain_text", "text": f"{STATUS_ICONS['open']} Open PRs present\n{counts['open']}"},
        {"type": "plain_text", "text": f"{STATUS_ICONS['clear']} No open PRs\n{counts['clear']}"},
        {"type": "plain_text", "text": f"{STATUS_ICONS['unknown']} Other / unavailable\n{counts['unknown']}"}]}

def digest_circuit(output):
    """Frame the digest while preserving native repository navigation and metadata."""
    from circuit_presentation import masthead, module, spine, footer
    from ascii_presentation import literal_block
    return [*output[:2], literal_block(masthead()+"\n"+spine()+"\n"+module("EXECUTIVE DIGEST",[
        "Repository workflow and pull request snapshot",
        "Results reflect returned data, not overall project health.",
    ])), *output[2:-2], literal_block(spine()+"\n"+footer()), *output[-2:]] if len(output)+2 <= 50 else output

def blocks(text, command='help'):
    heading, classification = template_for(command)
    output = [{"type": "header", "text": {"type": "plain_text", "text": heading}}]
    output.append({"type": "divider"})
    lines = text.splitlines()
    if lines and lines[0] == "CODEPHREX | COMMAND CENTER":
        lines = lines[1:]
    if command == 'status':
        summary = status_summary(lines[:20])
        if summary:
            output.extend([summary, {"type": "divider"}])
    for line in lines[:20]:
        match = re.fullmatch(r"([\w.-]+): (.*?) \| (https://github\.com/[\w.-]+/[\w.-]+)", line)
        if match:
            alias, state, url = match.groups()
            symbol = report_symbol(state, command)
            state = describe(state, command)
            label, target = destination(url, command)
            output.append({"type": "section", "text": {"type": "mrkdwn", "verbatim": True, "text": symbol + " *" + escape_slack(alias.upper()[:100]) + "*\n" + escape_slack(state[:400]) + project_links(url, command) + workflow_links(url, match.group(2), command)}, "accessory": {"type": "button", "text": {"type": "plain_text", "text": label}, "url": target, "action_id": "open_repository_" + str(len(output))}})
            if indicator(match.group(2), command) and len(output) < 45:
                output.append({"type": "context", "elements": [{"type": "mrkdwn", "text": symbol + " Workflow result"}]})
        else:
            if command == "status" and re.fullmatch(r"[\w.-]+: Data unavailable", line):
                line = STATUS_ICONS["unknown"] + " " + line.replace(": Data unavailable", ": " + describe("Data unavailable",command))
            output.append({"type": "section", "text": {"type": "plain_text", "text": (line.replace(": Data unavailable", ": " + describe("Data unavailable", command)) if re.fullmatch(r"[\w.-]+: Data unavailable", line) else line)[:2900] or " "}})
    if len(lines) > 20:
        output.append({"type": "section", "text": {"type": "plain_text", "text": "Additional rows omitted; filter by project."}})
    output.append({"type": "context", "elements": [{"type": "plain_text", "text": DIVISION.upper() + " | " + classification}]})
    output.append({"type": "context", "elements": [{"type": "mrkdwn", "text": command_emoji(command) + " " + TAGLINE}, {"type": "plain_text", "text": "Read-only snapshot | " + datetime.now(timezone.utc).isoformat(timespec="seconds")}]})
    return digest_circuit(output) if command == 'digest' else output


def status_payload(text, command):
    """Color status reports without moving interactive controls into attachments."""
    from chroma import COLORS
    from visual_presentation import context
    if command.strip().lower().split()[:1] != ["status"]:
        raise ValueError("Expected status command")
    prepared=blocks(text,"status")
    # Convert only repository navigation buttons into equivalent trusted inline
    # links. All other renderers retain their existing interactive layout.
    for block in prepared:
        accessory=block.pop("accessory",None)
        if accessory is not None:
            url=accessory.get("url","")
            if re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",url) and not any(p in {".",".."} for p in url.split("/")[-2:]):
                block["text"]["text"]+="\n"+STATUS_ICONS["repository"]+" <"+url+"|Open repository>"
            else:
                # Never discard a control or transform an unexpected destination.
                return {"text":text,"blocks":blocks(text,"status"),"response_type":"ephemeral"}
    # Explicit attachment avoids duplicate visible top-level text.
    return {"attachments":[{"color":COLORS["operational"],
            "fallback":text,"blocks":[context("🔵 Operational Intelligence"),*prepared]}],
            "response_type":"ephemeral","unfurl_links":False,"unfurl_media":False}
