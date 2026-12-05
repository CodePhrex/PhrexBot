"""Best-effort lifecycle notifications, independent of ordinary log forwarding."""
import json
import os
import re
from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4
from threading import Thread
from runtime_paths import data_root
from chroma import COLORS, lifecycle_tone

CHANNEL = "C0CM8QC7601"
STYLES = {
    "online": ("🟢 PHREX | SYSTEM ONLINE", "#22c55e"),
    "offline": ("🟠 PHREX | SYSTEM OFFLINE", "#eab308"),
    "interrupted": ("🔴 PHREX | RUNTIME INTERRUPTED", "#ef4444"),
    "recovered": ("✅ PHREX | SYSTEM RECOVERED", "#22c55e"),
}

def verified(client, team, channel):
    if channel != CHANNEL or not team:
        return False
    auth = client.auth_test()
    info = client.conversations_info(channel=channel)["channel"]
    return (auth.get("team_id") == team and info.get("id") == channel
            and info.get("name") == "phrex-logs"
            and all(info.get(k) is v for k,v in (
                ("is_private",True),("is_member",True),("is_shared",False),
                ("is_ext_shared",False),("is_archived",False))))

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def payload(event, session, elapsed, configured, repositories, controlled):
    title, _ = STYLES[event]
    color = COLORS[lifecycle_tone(event)].lower()
    facts = [("Session", session[-4:]), ("Timestamp (UTC)", timestamp()),
             ("Runtime", "Windows service" if controlled else "Interactive"),
             ("Session elapsed", f"{max(0,int(elapsed))}s"),
             ("Configured repositories", str(repositories)),
             ("Neural Core", "Configured; readiness untested" if configured else "Not configured")]
    if event in ("online","recovered"):
        description = "Socket connect returned successfully; provider readiness not tested."
    elif event == "offline":
        description = "Socket runtime returned and cleanup completed." 
        if controlled:
            description += " Controlled inference drain completed."
    else:
        description = "Runtime exited with an error or the prior session lacks a clean shutdown marker."
    if event == "recovered":
        description += " Previous session lacked a clean shutdown marker."
    blocks = [{"type":"header","text":{"type":"plain_text","text":title}},
              {"type":"section","text":{"type":"plain_text","text":description}},
              {"type":"section","fields":[{"type":"plain_text","text":k+": "+v} for k,v in facts]}]
    # A top-level text string renders above attachment blocks and duplicates the notice.
    # Keep the fallback inside the attachment for clients without rich rendering.
    fallback = "\n".join([title, description, *(k+": "+v for k,v in facts)])
    return {"attachments":[{"color":color,"fallback":fallback,"blocks":blocks}],
            "unfurl_links":False,"unfurl_media":False,"mrkdwn":False}

class Lifecycle:
    def __init__(self, client, team, configured, repositories, controlled, audit, folder=None):
        self.client, self.team, self.audit = client,team,audit
        self.channel = os.getenv("PHREX_LOG_CHANNEL","").strip()
        self.configured, self.repositories, self.controlled = bool(configured),repositories,controlled
        self.started = monotonic()
        self.session = uuid4().hex[:12]
        self.path = (data_root() if folder is None else folder) / "lifecycle-session.json"
        self.previous_unclean = False
        self.online = False
        try:
            if self.path.is_file():
                row = json.loads(self.path.read_text(encoding="utf-8"))
                self.previous_unclean = (isinstance(row,dict) and row.get("version")==1
                    and row.get("state") in ("starting","online","interrupted")
                    and isinstance(row.get("session"),str)
                    and re.fullmatch(r"[0-9a-f]{12}",row["session"]) is not None)
        except Exception:
            self.audit.warning("Lifecycle state unreadable")
        self.store("starting")

    def store(self, state):
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with tmp.open("w",encoding="utf-8") as stream:
                json.dump({"version":1,"session":self.session,"state":state,"timestamp":timestamp()},stream)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(self.path)
        except Exception:
            self.audit.warning("Lifecycle state unavailable")

    def announce(self, event):
        # Bound wait at shutdown; never retry an ambiguous post.
        if self.channel != CHANNEL:
            return
        def send():
            try:
                if verified(self.client,self.team,self.channel):
                    self.client.chat_postMessage(channel=self.channel, **payload(
                        event,self.session,monotonic()-self.started,self.configured,self.repositories,self.controlled))
            except Exception:
                self.audit.warning("Lifecycle notification unavailable")
        worker = Thread(target=send,name="phrex-lifecycle-notice",daemon=True)
        worker.start()
        worker.join(timeout=3)

    def connected(self):
        if self.online:
            return
        self.online = True
        self.store("online")
        self.announce("recovered" if self.previous_unclean else "online")

    def finished(self, clean):
        self.store("offline" if clean else "interrupted")
        if self.online or not clean:
            self.announce("offline" if clean else "interrupted")
