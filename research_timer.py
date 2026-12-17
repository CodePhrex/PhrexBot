"""Service-owned research timer; one thread under the existing runtime lock."""
import threading
from research_scheduler import tick

EVENTS = {
    "quarantined": "Research candidate ready for review",
    "unsupported_subject": "Research subject unsupported",
    "insufficient_relevance": "Research relevance insufficient",
    "acquisition_rejected": "Research acquisition rejected",
    "lease_lost": "Research execution lease lost",
    "configuration_rejected": "Research configuration rejected",
    "database_unavailable": "Research database unavailable",
    "execution_error": "Research execution failed",
}

class ResearchTimer:
    def __init__(self,config,audit):
        # Copy only scheduler configuration, not the service's credentials.
        keys=("PHREX_LEARNING_OBJECTIVES_ENABLED","PHREX_RESEARCH_REVIEW_ENABLED",
              "PHREX_RESEARCH_EXECUTION_ENABLED","PHREX_RESEARCH_INTERVAL_SECONDS",
              "PHREX_RESEARCH_USER","SLACK_TEAM_ID","PHREX_ADMIN_USERS","PHREX_MEMORY_DB")
        self.config={k:config[k] for k in keys if k in config}
        self.audit=audit
        self.stop=threading.Event()
        self.thread=None

    def start(self):
        if self.thread is not None:
            raise RuntimeError("Research timer already started")
        if self.config.get("PHREX_RESEARCH_EXECUTION_ENABLED")!="1":
            return self
        try:
            interval=int(self.config.get("PHREX_RESEARCH_INTERVAL_SECONDS","300"))
            if not 60<=interval<=3600:
                raise ValueError()
        except (ValueError,TypeError):
            self.audit.warning("Research configuration rejected")
            return self
        self.thread=threading.Thread(target=self._run,args=(interval,),name="phrex-research",daemon=True)
        self.thread.start()
        return self

    def _run(self,interval):
        self.audit.info("Research scheduler started")
        try:
            while not self.stop.is_set():
                try:
                    result=tick(self.config)
                    message=EVENTS.get(result.get("status"))
                    if message:
                        if result["status"]=="quarantined":
                            self.audit.info(message)
                        else:
                            self.audit.warning(message)
                except Exception:
                    self.audit.warning("Research execution failed")
                if self.stop.wait(interval):
                    break
        finally:
            self.audit.info("Research scheduler stopped")

    def set(self):
        self.stop.set()

    def join(self,seconds=35):
        if self.thread is not None:
            self.thread.join(seconds)
            if self.thread.is_alive():
                self.audit.warning("Research scheduler shutdown incomplete")
                return False
        return True
