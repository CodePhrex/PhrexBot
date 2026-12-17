"""Transport-neutral dispatch for trusted authenticated adapters.

This module is not a listener or authenticator. Credentials and identity
are supplied exclusively by trusted host code, never command arguments.
"""
from types import MappingProxyType
import re
from standalone_identity import Authorization, Principal
from standalone_runtime_diagnostics import runtime_health
from standalone_capabilities import resolve, available
from standalone_commands import CommandResult
from project_reports import project_report
from standalone_knowledge_policy import ACTIONS as KNOWLEDGE_ACTIONS

class Dispatcher:
    def __init__(self, authorization, *, connected=False, repos=None, token=None, fetch=None, runtime_snapshot=None, runtime_remaining=None, cloud_job=None, knowledge_snapshot=None):
        if type(authorization) is not Authorization or type(connected) is not bool:
            raise ValueError("Invalid dispatch policy")
        if connected:
            if not callable(fetch) or not isinstance(token,str) or not token.strip():
                raise ValueError("Connected runtime requires an explicit fetch adapter")
            if type(repos) is not dict or not 1<=len(repos)<=50:
                raise ValueError("Invalid project inventory")
            for alias,repo in repos.items():
                if not isinstance(alias,str) or not re.fullmatch(r"[a-z0-9_.-]{1,100}",alias) or alias in (".",".."):
                    raise ValueError("Invalid project alias")
                if not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or any(p in (".","..") for p in repo.split("/")):
                    raise ValueError("Invalid project repository")
        if runtime_snapshot is not None and not callable(runtime_snapshot):
            raise ValueError("Invalid runtime snapshot adapter")
        if runtime_remaining is not None and not callable(runtime_remaining):
            raise ValueError("Invalid runtime expiry adapter")
        if cloud_job is not None:
            from standalone_client_cloud_job import CloudJob
            if type(cloud_job) is not CloudJob:
                raise ValueError("Invalid cloud job adapter")
        if knowledge_snapshot is not None and not callable(knowledge_snapshot):
            raise ValueError("Invalid knowledge status adapter")
        self._knowledge_snapshot=knowledge_snapshot
        self._cloud_job=cloud_job
        self._runtime_remaining=runtime_remaining
        self._runtime_snapshot=runtime_snapshot
        self._authorization=authorization
        self._connected=connected
        self._repos=MappingProxyType(dict(repos)) if connected else MappingProxyType({})
        self._token=token if connected else None
        self._fetch=fetch if connected else None

    def execute(self, principal, command, *, generation=None):
        denied=CommandResult("denied","PHREX | Access denied","critical","Command not authorized.")
        if type(principal) is not Principal:
            return denied
        resolved=resolve(command,knowledge=self._knowledge_snapshot is not None)
        if resolved is None:
            return CommandResult("unavailable","PHREX | Command unavailable","warning","Unsupported command or syntax.")
        spec,args=resolved
        if not self._authorization.permits(principal,spec.capability):
            return denied
        if spec.connected and not self._connected:
            return CommandResult("unavailable","PHREX | Offline","warning","This command requires connected mode.")
        if spec.action in ("cloud-verify","cloud-result"):
            if self._cloud_job is None:
                return CommandResult("unavailable","PHREX | Cloud verification","warning","Authorized cloud verification unavailable.")
            return self._cloud_job.execute(principal,spec.action,generation=generation)
        if spec.action in KNOWLEDGE_ACTIONS:
            if self._knowledge_snapshot is None:
                return CommandResult("unavailable","PHREX | Knowledge status","warning","Authorized knowledge gateway unavailable.")
            return self._knowledge_snapshot(spec.action)
        if spec.action=="runtime-health":
            return runtime_health(self._runtime_snapshot, remaining=self._runtime_remaining)
        if spec.action in ("help","capabilities"):
            entries=tuple(e for e in available(self._authorization,principal,connected=self._connected,knowledge=self._knowledge_snapshot is not None)
                          if (e.action!="runtime-health" or self._runtime_snapshot is not None)
                          and (e.action not in ("cloud-verify","cloud-result") or self._cloud_job is not None)
                          and (e.action not in KNOWLEDGE_ACTIONS or self._knowledge_snapshot is not None))
            text="Available commands: "+", ".join(e.action+(" [project]" if e.max_arguments else "") for e in entries)
            text+="\nMode: "+("connected" if self._connected else "offline")
            text+="\nProvider readiness: untested."
            return CommandResult("ok","PHREX | Command Center","neutral",text)
        if args and args[0] not in self._repos:
            return CommandResult("unavailable","PHREX | Project unavailable","warning","Unknown configured project.")
        canonical=" ".join((spec.action,*args))
        try:
            result=project_report(canonical,dict(self._repos),self._token,fetch=self._fetch,
                                  snapshot=lambda: "",help_text="",strict=True)
        except PermissionError:
            return CommandResult("denied","PHREX | Project access denied","critical","GitHub denied the selected read operation.")
        except Exception:
            return CommandResult("unavailable","PHREX | Report unavailable","warning","Project report could not be generated.")
        # Bound response size without logging provider data or credentials.
        if not isinstance(result,str) or not result.strip() or len(result)>24000:
            return CommandResult("unavailable","PHREX | Report unavailable","warning","Report exceeds response budget.")
        return CommandResult("ok","PHREX | "+spec.action.upper(),"operational",result)
