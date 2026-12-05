"""Run the CI Sentinel Slack delivery worker as a separate local process."""
import os
import argparse
import time
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import SlackOutbox, CHANNEL
from ci_sentinel_lifecycle_worker import cycle as lifecycle_cycle
from circuit_presentation import console, module
from chroma import sentinel_delivery_tone
from standalone_chroma import role_line
import sys

def notification_blocks(text):
    # Delivery-only styling: original outbox text and acknowledgement remain authoritative.
    lines=text.splitlines()
    sections=[]
    pending=[]
    for line in lines:
        if len(line)>1800:
            return []
        candidate=module('CI SENTINEL // OBSERVED EVENT',pending+[line])
        if len(candidate)>2400 and pending:
            sections.append(module('CI SENTINEL // OBSERVED EVENT',pending))
            pending=[]
        pending.append(line)
    if pending:
        sections.append(module('CI SENTINEL // OBSERVED EVENT',pending))
    chunks=console(sections)
    if len(chunks)>50:
        return []
    return [{'type':'rich_text','elements':[{'type':'rich_text_preformatted','elements':[{'type':'text','text':p}]}]} for p in chunks]


def delivery_line(kind, state, *, color=False):
    if kind not in ("delivery","lifecycle"):
        raise ValueError("Unknown Sentinel notification kind")
    tone=sentinel_delivery_tone(state)
    role={"success":"SUCCESS","warning":"WARNING"}.get(tone,"SENTINEL")
    return role_line(role, f"CI Sentinel {kind}: {state}", color)

def acceptance(send):
    """One labeled transport probe; never creates or modifies incidents."""
    try:
        result=send(CHANNEL,"*CODEPHREX | CI Sentinel — ACCEPTANCE TEST*\nControlled local Slack worker delivery probe. No CI failure or repair action occurred.")
    except Exception:
        return 1
    if result.get("ok") is True and result.get("channel")==CHANNEL and isinstance(result.get("ts"),str) and result["ts"]:
        print("ACCEPTANCE_SENT ts="+result["ts"],flush=True)
        return 0
    return 1

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--acceptance",action="store_true")
    args=parser.parse_args()
    token=os.environ.get("SLACK_BOT_TOKEN")
    if not token:
        raise SystemExit("SLACK_BOT_TOKEN is required")
    path=os.environ.get("PHREX_CI_DB","ci-incidents.sqlite3")
    # Avoid automatic transport retries: uncertain acceptance must be quarantined.
    client=WebClient(token=token,timeout=15,retry_handlers=[])
    def send(channel,text):
        try:
            blocks=notification_blocks(text)
            options={'blocks':blocks} if blocks else {}
            return client.chat_postMessage(channel=channel,text=text,unfurl_links=False,unfurl_media=False,**options).data
        except SlackApiError as exc:
            if exc.response.status_code==429:
                return {"ok":False,"error":"ratelimited","retry_after":exc.response.headers.get("Retry-After",60)}
            raise
    if args.acceptance:
        return acceptance(send)
    IncidentStore(path)
    outbox=SlackOutbox(path)
    while True:
        result=outbox.dispatch_one(send)
        if result!="idle":
            print(delivery_line("delivery",result,color=sys.stdout.isatty() and "NO_COLOR" not in os.environ),flush=True)
        # Each queue gets one delivery opportunity; neither can starve the other.
        lifecycle=lifecycle_cycle(path,send)
        if lifecycle["enqueued"] or lifecycle["delivery"]!="idle":
            print(delivery_line("lifecycle",lifecycle["delivery"],color=sys.stdout.isatty() and "NO_COLOR" not in os.environ)+f" | enqueued={lifecycle['enqueued']}",flush=True)
        time.sleep(2 if result=="idle" and lifecycle["delivery"]=="idle" else .25)

if __name__=="__main__":
    raise SystemExit(main())
