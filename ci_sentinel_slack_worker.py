"""Run the CI Sentinel Slack delivery worker as a separate local process."""
import os
import argparse
import time
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import SlackOutbox, CHANNEL
from ci_sentinel_lifecycle_worker import cycle as lifecycle_cycle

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
            return client.chat_postMessage(channel=channel,text=text,unfurl_links=False,unfurl_media=False).data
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
            print("CI Sentinel delivery:",result,flush=True)
        # Each queue gets one delivery opportunity; neither can starve the other.
        lifecycle=lifecycle_cycle(path,send)
        if lifecycle["enqueued"] or lifecycle["delivery"]!="idle":
            print("CI Sentinel lifecycle:",lifecycle["enqueued"],lifecycle["delivery"],flush=True)
        time.sleep(2 if result=="idle" and lifecycle["delivery"]=="idle" else .25)

if __name__=="__main__":
    raise SystemExit(main())
