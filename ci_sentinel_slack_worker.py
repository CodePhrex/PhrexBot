"""Run the CI Sentinel Slack delivery worker as a separate local process."""
import os
import time
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import SlackOutbox

def main():
    token=os.environ.get("SLACK_BOT_TOKEN")
    if not token:
        raise SystemExit("SLACK_BOT_TOKEN is required")
    path=os.environ.get("PHREX_CI_DB","ci-incidents.sqlite3")
    IncidentStore(path)
    outbox=SlackOutbox(path)
    # Avoid automatic transport retries: uncertain acceptance must be quarantined.
    client=WebClient(token=token,timeout=15,retry_handlers=[])
    def send(channel,text):
        try:
            return client.chat_postMessage(channel=channel,text=text,unfurl_links=False,unfurl_media=False).data
        except SlackApiError as exc:
            if exc.response.status_code==429:
                return {"ok":False,"error":"ratelimited","retry_after":exc.response.headers.get("Retry-After",60)}
            raise
    while True:
        result=outbox.dispatch_one(send)
        if result!="idle":
            print("CI Sentinel delivery:",result,flush=True)
        time.sleep(2 if result=="idle" else .25)

if __name__=="__main__":
    main()
