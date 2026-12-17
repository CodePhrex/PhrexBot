"""Static command reference; examples are illustrative, not live telemetry."""
import json

GROUPS = json.loads("[[\"Project intelligence\",[[\"status [project]\",\"Open PR presence and repository navigation.\",\"status\",\"Projects reported; open PRs present; repository links.\"],[\"builds [project]\",\"Latest workflow status or conclusion.\",\"builds\",\"Project: success / in_progress / unavailable.\"],[\"progress [project]\",\"Latest returned commit.\",\"progress\",\"Project: Latest commit abc1234.\"],[\"digest [project]\",\"Workflow and PR overview.\",\"digest\",\"Latest workflow: success; no open PRs.\"],[\"alerts [project]\",\"Failures among latest 10 completed workflows.\",\"alerts\",\"Failed/action-required runs; investigation links.\"],[\"approvals [project]\",\"First 10 open PRs, excluding drafts; not a mergeability verdict.\",\"approvals\",\"PR #42 (1 requested reviewers/teams).\"],[\"security [project]\",\"Up to 10 open Dependabot alerts, subject to permissions.\",\"security\",\"Open alerts: 2; high: 1, low: 1.\"],[\"tasks\",\"Read configured local task snapshot, not live task telemetry.\",\"tasks\",\"Snapshot timestamp; task names and status; stale warning if applicable.\"],[\"dashboard\",\"Administrator: executive project and task overview.\",\"dashboard\",\"Executive intelligence sections and repository links.\"]]],[\"Execution controls\",[[\"queue\",\"Your queued requests.\",\"queue\",\"Request ID; queued; elapsed seconds.\"],[\"executing\",\"Your active or generating requests.\",\"executing\",\"Request ID; executing; elapsed seconds.\"],[\"health\",\"Your request health; administrators receive production health.\",\"health\",\"Handler responsive; or production health sections.\"],[\"cancel <ID>\",\"Request cancellation of your own execution at a checkpoint.\",\"cancel abc123def456\",\"Cancellation requested or request unavailable.\"],[\"retry <ID>\",\"Administrator: retry an eligible owned request.\",\"retry abc123def456\",\"New execution progress or Retry unavailable.\"],[\"health inference\",\"Administrator: start local inference diagnostic.\",\"health inference\",\"Diagnostic started; reference ID.\"],[\"health inference result\",\"Administrator: retrieve your latest diagnostic in this runtime.\",\"health inference result\",\"Running, completed diagnostic, or no result.\"]]],[\"History and performance\",[[\"history\",\"Your latest 20 retained executions.\",\"history\",\"ID; UTC timestamp; outcome; queue and execution seconds.\"],[\"metrics [days]\",\"Your execution statistics; default 7, range 1–30.\",\"metrics 14\",\"Recorded executions; outcomes; completion rate; latency.\"],[\"diagnostics [days]\",\"Your metrics, failure codes and heuristic guidance; 1–30 days, default 7.\",\"diagnostics 7\",\"Failure codes; admission observations; guidance.\"],[\"performance [days]\",\"Your metrics and heuristic recommendations; 1–30 days, default 7.\",\"performance 30\",\"Completion rate; latency percentiles; recommendations.\"]]],[\"Provider intelligence — administrator\",[[\"providers\",\"Configured intelligence providers and runtime order.\",\"providers\",\"Configuration; supported providers; Neural Core.\"],[\"providers health\",\"Configuration and circuit state; not a live readiness probe.\",\"providers health\",\"Provider circuits and configuration.\"],[\"providers quota\",\"Local reservation estimates and recorded token usage; not billing data.\",\"providers quota\",\"Remaining requests and reserved-token capacity.\"],[\"providers metrics\",\"Seven-day historical provider performance.\",\"providers metrics\",\"Completed/attempted; median and p95 latency.\"],[\"providers timing\",\"Recorded inference timing observations.\",\"providers timing\",\"Timing report or observations unavailable.\"],[\"providers benchmark\",\"Send one public greeting per eligible configured cloud provider; may consume quota.\",\"providers benchmark\",\"Provider: response generated; elapsed milliseconds.\"],[\"providers dashboard\",\"Unified provider, quota, timing and feature status.\",\"providers dashboard\",\"Unified Intelligence Dashboard sections.\"]]],[\"Conversational intelligence\",[[\"<question>\",\"Administrator: ask a natural-language question; configured inference required.\",\"Give me a project status update\",\"Evidence-based response or availability notice.\"],[\"hello / hi / hey / thanks / thank you\",\"Administrator: instant greeting or acknowledgment; use one phrase.\",\"hello\",\"Hello. Systems online. Ready to assist.\"],[\"help\",\"Display this command reference; empty command also works.\",\"help\",\"Categorized command guide.\"]]]]")

GROUPS.append(["Neural Memory — administrator",[["teach subject | information","Administrator: save personal knowledge; opt-in storage required.","teach DNS | DNS resolves names","Saved entry ID."],["remember subject | information","Administrator: same as teach.","remember Networking | Example fact","Saved entry ID."],["recall subject","Administrator: search personal knowledge; previews only.","recall DNS","Matching entries and IDs."],["correct ID | information","Administrator: replace owned entry content.","correct 0123456789abcdef0123456789abcdef | Fix","Corrected or unavailable."],["forget ID confirm","Administrator: delete owned entry from active database; backups may retain copies.","forget 0123456789abcdef0123456789abcdef confirm","Removed or unavailable."],["knowledge","Administrator: count personal entries.","knowledge","Personal entry count."],["memory status","Administrator: report personal entry count.","memory status","Personal entry count or disabled."]]])

GROUPS.append(["Document ingestion — administrator",[["ingest filename","Administrator: import a supported local text file.","ingest network.md","Document ID and new chunk count."],["ingest status","Administrator: inspect ingestion availability.","ingest status","Configured or disabled."],["inbox","Administrator: inspect inbox availability.","inbox","Configured or unavailable."],["documents [history]","Administrator: list up to ten imported documents.","documents history","Document IDs and filenames."],["documents remove ID confirm","Administrator: remove document knowledge; retain file.","documents remove ID confirm","Removed or unavailable."]]])

GROUPS.append(["Knowledge retrieval — administrator", [["search subject", "Administrator: ranked local knowledge search; opt-in required.", "search DNS", "Ranked personal knowledge previews and IDs."]]])

GROUPS.append(["Private knowledge — administrator", [["explain question", "Explain using authorized local knowledge; opt-in required.", "explain DNS", "Private answer and retrieved source IDs."]]])

GROUPS.append(["Learning objectives — administrator", [["learn subject", "Queue a learning objective; opt-in required. Research execution depends on configuration.", "learn DNS security", "Queued objective ID."], ["learn status", "Show objective counts and execution availability.", "learn status", "Effective lifecycle counts."], ["learn history", "List up to ten personal objectives.", "learn history", "Objective IDs and states."], ["learn cancel ID", "Cancel your queued objective.", "learn cancel 0123456789abcdef0123456789abcdef", "Cancelled or unavailable."]]])

GROUPS.append(["Research review — administrator", [["learn candidates [page]", "List up to ten research candidates per page; review opt-in required.", "learn candidates", "Candidate IDs and review states."], ["learn review ID [page]", "Read the candidate in 1800-character pages before approval.", "learn review ID 1", "Source, digest and content page."], ["learn approve ID confirm", "Publish explicitly reviewed research; not a guarantee of accuracy.", "learn approve ID confirm", "Published knowledge ID or unavailable."], ["learn reject ID confirm", "Reject a candidate without publishing.", "learn reject ID confirm", "Rejected or unavailable."], ["learn sources", "List configured source endpoints.", "learn sources", "Approved source registry."]]])

GROUPS.append(["Brilliance — administrator", [
["master Linux [confirm]","Preview or explicitly enroll routable objectives.","master Linux","Readiness preview."],
["brilliance","Report evidence coverage and retrieval results.","brilliance","Scoped learning overview."],
["learn plan Linux","Preview curriculum.","learn plan Linux","Domains and objectives."],
["learn enroll Linux [confirm]","Preview or confirm enrollment.","learn enroll Linux","Routable and blocked counts."],
["learn coverage Linux","Inspect retained evidence coverage.","learn coverage Linux","Objective states."],
["learn verify phrase","Compare exact text in retained research.","learn verify Linux kernel architecture","Publisher matches, not proof."],
["learn assess Linux","Assess retrieval of intact approved records.","learn assess Linux","Testable objectives and hits."]
]])

GROUPS.append(["Neural Nexus — administrator", [
["nexus [status]","Count stored asserted links; Nexus opt-in required.","nexus","Relationship and attachment counts."],
["nexus neighbors ID","List up to ten asserted relationships.","nexus neighbors ID","Edge IDs and endpoint IDs."],
["nexus inspect EDGE","Inspect current relationship evidence.","nexus inspect EDGE","Revision-bound evidence IDs."],
["nexus link ORIGIN RELATION TARGET confirm","Assert a relationship between owned records.","nexus link ID supports ID confirm","Relationship ID."],
["nexus evidence EDGE RECORD confirm","Attach a separate owned evidence record.","nexus evidence EDGE ID confirm","Attached or unavailable."],
["nexus detach EDGE RECORD confirm","Remove an evidence attachment.","nexus detach EDGE ID confirm","Detached or unavailable."],
["nexus unlink EDGE confirm","Remove an asserted relationship.","nexus unlink EDGE confirm","Removed or unavailable."]
]])

GROUPS.append(["Neural Nexus exploration — administrator", [
["nexus explore ID [1-3]","Explore a bounded graph of asserted connections.","nexus explore ID 2","Numbered nodes and directed links."],
["nexus discover ID","Rank local lexical relationship proposals.","nexus discover ID","Unconfirmed proposals."],
["nexus retrieve QUERY","Preview graph-assisted retrieval; metadata only.","nexus retrieve Linux kernel","Scoped record IDs and retrieval kinds."]
]])

GROUPS.append(["Experiential Intelligence — administrator", [
["experience [status]","Inspect recorded experience counts; opt-in required.","experience","Experience and lesson coverage."],
["experience history","List ten scoped observations.","experience history","Experience IDs and classifications."],
["experience lessons","List five reviewed or quarantined lessons.","experience lessons","Lesson IDs and review states."],
["experience propose ID","Quarantine a deterministic lesson.","experience propose ID","Candidate ID."],
["experience approve ID confirm","Approve a scoped lesson; no publication.","experience approve ID confirm","Approved or unavailable."],
["experience reject ID confirm","Reject a scoped lesson.","experience reject ID confirm","Rejected or unavailable."],
["experience evaluate","Measure review coverage, not factual accuracy.","experience evaluate","Recorded observation coverage."],
["experience retrieve QUERY","Retrieve approved scoped lessons.","experience retrieve recovery","Relevant reviewed lessons."]
]])

GROUPS[1][1].extend([
    ["health cloud", "Explicitly granted administrator: probe one cloud provider; may consume quota.", "health cloud", "Cloud diagnostic started or unavailable."],
    ["health cloud result", "Explicitly granted administrator: retrieve your cloud diagnostic in this runtime.", "health cloud result", "Running, observed cloud result, or no result."]
])

from textwrap import wrap
from html import escape
from circuit_presentation import console, module

INTRO = "PHREX | Command Reference\nAll commands require workspace authorization. Administrator commands require additional access. [project] is an optional configured alias; omit it for all configured projects. [days] is optional. Use the full 12-character request ID for cancel/retry. Outputs below are illustrative; actual data and availability vary."
WIDTH = 68

def panel(title, lines):
    border = "+" + "-" * WIDTH + "+"
    result = [border]
    for line in [title, None, *lines]:
        if line is None:
            result.append(border)
        else:
            for part in wrap(line, width=WIDTH-2, break_long_words=True, break_on_hyphens=False) or [""]:
                result.append("| " + part.ljust(WIDTH-2) + " |")
    return "\n".join(result + [border])

def entry(row):
    syntax, purpose, example, output = row
    return f"/phrex {syntax}\nUse: {purpose}\nExample: /phrex {example}\nExpected: {output}"

def panels():
    yield panel("CODEPHREX | PHREX COMMAND CENTER", [
        "https://codephrex.com", f"{sum(len(rows) for _, rows in GROUPS)} command entries",
        *INTRO.splitlines()])
    for title, rows in GROUPS:
        # One command per panel avoids Slack section limits on large categories.
        for i, row in enumerate(rows, 1):
            yield panel(f"{title} [{i}/{len(rows)}]", entry(row).splitlines())

def help_text():
    return "\n\n".join(panels())

def help_blocks():
    sections=[module("COMMAND REFERENCE", [
        f"{sum(len(rows) for _,rows in GROUPS)} command entries",
        *[line for paragraph in INTRO.splitlines()
          for line in wrap(paragraph,width=WIDTH-2,break_long_words=False)]])]
    for title, rows in GROUPS:
        for i, item in enumerate(rows,1):
            sections.append(module(f"{title} [{i}/{len(rows)}]",
                [line for paragraph in entry(item).splitlines()
                 for line in wrap(paragraph,width=WIDTH-2,break_long_words=False,break_on_hyphens=False)]))
    return [{"type":"rich_text","elements":[{"type":"rich_text_preformatted",
        "elements":[{"type":"text","text":p}]}]} for p in console(sections)]

def help_payload():
    """One colored category attachment at a time; no duplicate top-level text."""
    from chroma import COLORS, command_tone
    from visual_presentation import header, plain_sections
    count=sum(len(rows) for _,rows in GROUPS)
    intro=f"{count} command entries | {len(GROUPS)} categories\nhttps://codephrex.com\n"+INTRO
    attachments=[{"color":COLORS["neutral"],"fallback":"PHREX | Command Center\n"+intro,
                  "blocks":[header("PHREX | COMMAND CENTER"),*plain_sections(intro)]}]
    for title,rows in GROUPS:
        # Derive accents from registered command syntax, not returned content.
        tones={command_tone(row[0]) for row in rows}
        tone=next(iter(tones)) if len(tones)==1 else "neutral"
        if tone not in COLORS:
            tone="neural" if title.startswith("Conversational") else "neutral"
        body="\n\n".join(entry(row) for row in rows)
        attachments.append({"color":COLORS[tone],"fallback":title+"\n"+body,
                            "blocks":[header(title),*plain_sections(body)]})
    if len(attachments)>30 or sum(len(a["blocks"]) for a in attachments)>50:
        raise ValueError("Command reference exceeds presentation budget")
    return {"attachments":attachments,"response_type":"ephemeral",
            "unfurl_links":False,"unfurl_media":False}
