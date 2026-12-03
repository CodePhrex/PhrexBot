"""Trusted operational report navigation; never linkify generated AI text."""
import re
from circuit_presentation import masthead, module, spine, footer
from ascii_presentation import literal_block
from visual_presentation import plain_sections
from renderer import escape_slack

ROW = re.compile(r"([A-Za-z0-9_.-]+): (.*?) \| (https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
STATE = {"success": ":large_green_circle:", "failure": ":red_circle:",
         "timed_out": ":red_circle:", "queued": ":large_yellow_circle:",
         "in_progress": ":large_yellow_circle:", "action_required": ":large_yellow_circle:"}

def operational_blocks(answer):
    output = [literal_block(masthead()+"\n"+spine()+"\n"+module("OPERATIONAL INTELLIGENCE", [
        "Repository workflow and pull request snapshot",
        "Workflow outcome does not establish project health.",
    ]))]
    lines = answer.splitlines()
    if lines and lines[0] == "CODEPHREX | COMMAND CENTER":
        lines = lines[1:]
    for index, line in enumerate(lines[:40]):
        match = ROW.fullmatch(line)
        if not match or any(p in (".","..") for p in match.group(3).split("/")[-2:]):
            output.extend(plain_sections(line or " "))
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
    output += [literal_block(spine()+"\n"+footer()), {"type":"context","elements":[
        {"type":"mrkdwn","verbatim":True,"text":"<https://codephrex.com|CodePhrex> · Read-only GitHub snapshot"}]}]
    if len(output)>49:
        return plain_sections(answer)
    return output
