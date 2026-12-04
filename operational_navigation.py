"""Trusted operational report navigation; never linkify generated AI text."""
import re
from visual_presentation import plain_sections, header, context, divider
from renderer import escape_slack

ROW = re.compile(r"([A-Za-z0-9_.-]+): (.*?) \| (https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
STATE = {"success": ":large_green_circle:", "failure": ":red_circle:",
         "timed_out": ":red_circle:", "queued": ":large_yellow_circle:",
         "in_progress": ":large_yellow_circle:", "action_required": ":large_yellow_circle:"}

def operational_blocks(answer):
    output = [header("PHREX Intelligence"), context("Operational Intelligence · Repository monitor"), divider()]
    counts = {"success": 0, "failure": 0, "pending": 0, "unknown": 0}
    for line in answer.splitlines():
        match = ROW.fullmatch(line)
        if not match or any(p in (".", "..") for p in match.group(3).split("/")[-2:]):
            continue
        state = match.group(2)
        outcome = state.removeprefix("Latest workflow: ").split("; ", 1)[0] if state.startswith("Latest workflow: ") else ""
        key = "success" if outcome == "success" else "failure" if outcome in ("failure", "timed_out") else "pending" if outcome in ("queued", "in_progress", "action_required") else "unknown"
        counts[key] += 1
    if sum(counts.values()):
        output.append({"type": "section", "fields": [{"type": "plain_text", "text": f"{label}: {value}"} for label, value in (("Repositories", sum(counts.values())), ("Passed", counts["success"]), ("Failed", counts["failure"]), ("Pending", counts["pending"]), ("Unknown", counts["unknown"]))]})
    output.append(context("Latest workflow outcomes do not establish overall project health."))
    lines = answer.splitlines()
    if lines and lines[0] == "CODEPHREX | COMMAND CENTER":
        lines = lines[1:]
    for index, line in enumerate(lines[:40]):
        match = ROW.fullmatch(line)
        if not match or any(p in (".","..") for p in match.group(3).split("/")[-2:]):
            if line.strip():
                output.extend(plain_sections(line))
            continue
        alias, state, url = match.groups()
        outcome = state.removeprefix("Latest workflow: ").split("; ",1)[0] if state.startswith("Latest workflow: ") else ""
        symbol = STATE.get(outcome, ":white_circle:")
        links = " · ".join(f"<{url}{suffix}|{label}>" for suffix,label in (
            ("","Repository"),("/pulls","Pull requests"),("/actions","CI workflows"),("/releases","Releases")))
        output.append({"type":"section","text":{"type":"mrkdwn","verbatim":True,
            "text":symbol+" *"+escape_slack(alias.upper())+"*\n"+escape_slack(state)+"\n"+links},
            "accessory":{"type":"button","text":{"type":"plain_text","text":"Open repository"},
                         "url":url,"action_id":"open_repository_"+str(index)}})
    if len(lines)>40:
        output.extend(plain_sections("Additional rows omitted; filter by project."))
    output.append(context("Read-only GitHub snapshot"))
    if len(output)>49:
        return plain_sections(answer)
    return output
