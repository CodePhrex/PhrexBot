"""Offline-first standalone terminal prototype; no production config access."""
import argparse
import getpass
import http.client
import json
import os
import sys
from time import monotonic
from standalone_capabilities import COMMANDS
from standalone_conversation import Conversation
from standalone_telemetry import Heartbeat, InferenceStats, banner
from standalone_chroma import role_line, role_prefix, user_prompt, ProcessingDisplay, turn_header, ResponseStream, result_role, relative_timestamp
from contextlib import nullcontext
from standalone_session import local_session, project_inventory
import standalone_neural_core as neural_core
from uuid import uuid4
from dataclasses import asdict
from standalone_commands import CommandResult
from standalone_identity import Principal,Realm,Grant,Capability,Authorization
from standalone_dispatch import Dispatcher
from gateway_protocol import CommandRequest,encode_request,decode_response,MAX_RESPONSE_BYTES
from gateway_auth import credential_digest

def offline(command):
    # Ephemeral catalog-only principal; not an authenticated OS identity.
    principal=Principal(Realm.LOCAL,"offline-demo","session")
    return Dispatcher(Authorization([Grant(principal,Capability.CATALOG)])).execute(principal,command)

def connected(command,port,secret):
    try:
        credential_digest(secret)
        request=CommandRequest(uuid4().hex,command)
        body=encode_request(request)
    except ValueError:
        return CommandResult("invalid","PHREX | Invalid request","warning","Invalid credential or command format.")
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=8)
    try:
        conn.request("POST","/v1/command",body=body,headers={
            "Authorization":"Bearer "+secret,"Content-Type":"application/json"})
        response=conn.getresponse()
        if response.status!=200:
            return CommandResult("denied" if response.status in (401,403) else "unavailable",
                "PHREX | Gateway rejected request","warning","HTTP "+str(response.status))
        if response.getheader("Content-Type")!="application/json":
            raise ValueError("Invalid content type")
        raw=response.read(MAX_RESPONSE_BYTES+1)
        return decode_response(raw,request.request_id)
    except (OSError,http.client.HTTPException,ValueError):
        return CommandResult("unavailable","PHREX | Gateway unavailable","warning","Local gateway request failed.")
    finally:
        conn.close()

def safe_text(value):
    # Neutralize terminal control sequences, including C1 and bidi controls.
    return "".join(c if c in "\n\t" or (c.isprintable() and not 0x7f<=ord(c)<=0x9f) else "?" for c in value)

def render(result,*,color=False,json_output=False):
    if json_output:
        return json.dumps(asdict(result),ensure_ascii=True)
    role=result_role(result.status,result.tone)
    title=safe_text(result.title).replace("\n"," ").replace("\t"," ")
    bar=role_prefix(role,color)
    return "\n".join([turn_header(role,title,color),
        *(bar+" "+line for line in safe_text(result.text).splitlines())])


def main(argv=None):
    parser=argparse.ArgumentParser(description="PHREX standalone intelligence prototype")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--port",type=int,help="Explicit local gateway port; otherwise offline")
    mode.add_argument("--session",action="store_true",help="Start an ephemeral catalog-only loopback gateway")
    mode.add_argument("--project-session",action="store_true",help="Explicitly authorize read-only GitHub project reports")
    mode.add_argument("--neural",action="store_true",help="Explicit local Neural Core session; no private memory or tools")
    parser.add_argument("--runtime-port",type=int,help="Opt in to independent production diagnostics on a loopback port")
    parser.add_argument("--cloud-port",type=int,help="Opt in to independent cloud verification on a separate loopback port")
    parser.add_argument("--knowledge-port",type=int,help="Opt in to independent, read-only knowledge status on a separate loopback port")
    parser.add_argument("--live-projects",action="store_true",help="Opt in to read-only project reports within local live inference")
    parser.add_argument("--project",action="append",default=[],help="Approved project alias; repeat to select multiple")
    parser.add_argument("--tokens",type=int,choices=range(32,513),metavar="32-512",default=None)
    parser.add_argument("--keep-alive",choices=("0","2m","5m"),default=None)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--no-color",action="store_true")
    parser.add_argument("--live",action="store_true",help="Interactive Windows conversation workspace")
    parser.add_argument("--save-history",action="store_true",help="Opt in to local plaintext transcript storage")
    credentials=parser.add_mutually_exclusive_group()
    credentials.add_argument("--remember-token",action="store_true",help="Prompt and save the project token in Windows Credential Manager")
    credentials.add_argument("--prompt-token",action="store_true",help="Bypass the saved project token")
    credentials.add_argument("--forget-token",action="store_true",help="Delete only the PHREX saved project token and exit")
    parser.add_argument("command",nargs="*")
    args=parser.parse_args(argv)
    if args.forget_token:
        if args.command or args.project or args.port is not None or args.runtime_port is not None or args.cloud_port is not None or args.knowledge_port is not None or args.session or args.project_session or args.neural or args.live or args.live_projects or args.save_history or args.json or args.tokens is not None or args.keep_alive is not None:
            parser.error("--forget-token must be used alone")
        if not sys.stdin.isatty(): parser.error("Credential management requires an interactive console")
        from standalone_credentials import forget
        try:
            print("Stored PHREX credential removed." if forget() else "No stored PHREX credential.")
            return 0
        except OSError:
            print("Credential deletion failed.",file=sys.stderr)
            return 2
    if (args.remember_token or args.prompt_token) and not (args.project_session or args.live_projects):
        parser.error("Credential options require project routing")
    if args.runtime_port is not None and (not args.neural or not args.live or not 1024<=args.runtime_port<=65535):
        parser.error("--runtime-port requires --neural --live and a port from 1024 to 65535")
    if args.cloud_port is not None:
        if not args.neural or not args.live or not 1024<=args.cloud_port<=65535:
            parser.error("--cloud-port requires --neural --live and a port from 1024 to 65535")
        if args.cloud_port==args.runtime_port:
            parser.error("--cloud-port must differ from --runtime-port")
    if args.knowledge_port is not None:
        if not args.neural or not args.live or not 1024<=args.knowledge_port<=65535:
            parser.error("--knowledge-port requires --neural --live and a port from 1024 to 65535")
        if args.knowledge_port in (args.runtime_port,args.cloud_port):
            parser.error("--knowledge-port must differ from --runtime-port and --cloud-port")
    args.credential_source="not applicable"
    if args.live_projects and not (args.live and args.neural):
        parser.error("--live-projects requires --neural --live")
    if args.save_history and not args.live:
        parser.error("--save-history requires --live")
    if args.live and (not args.neural or args.command or args.json):
        parser.error("--live requires interactive --neural without a command or JSON")
    if args.port is not None and not 1<=args.port<=65535:
        parser.error("Invalid gateway port")
    if args.json and not args.command:
        parser.error("--json requires a command")
    secret=None
    github_token=None
    if args.project and not (args.project_session or args.live_projects):
        parser.error('--project requires --project-session or --live-projects')
    if args.project_session or args.live_projects:
        try:
            project_inventory(args.project)
        except ValueError:
            parser.error('Select one or more distinct approved project aliases')
    if args.port is not None or args.project_session or args.live_projects:
        if not sys.stdin.isatty():
            parser.error("Connected mode requires an interactive credential prompt")
        # Refuse environments where getpass would echo the secret.
        import warnings
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error",getpass.GetPassWarning)
                if args.project_session or args.live_projects:
                    from standalone_credentials import acquire
                    github_token,args.credential_source=acquire(lambda: getpass.getpass("Independent fine-grained GitHub token (read-only): "),remember=args.remember_token,force=args.prompt_token)
                else:
                    secret=getpass.getpass("Gateway credential: ")
            if secret is not None:
                credential_digest(secret)
        except (OSError,ValueError,EOFError,KeyboardInterrupt,getpass.GetPassWarning):
            print(role_line("WARNING","Credential input unavailable."),file=sys.stderr)
            return 2
    if not args.neural and (args.tokens is not None or args.keep_alive is not None):
        parser.error("Inference options require --neural")
    if args.neural:
        if args.live:
            from standalone_live import run_live
            runtime_dispatch=None
            if args.runtime_port is not None:
                from standalone_runtime_client import RuntimeClient
                from standalone_runtime_credentials import load as load_runtime
                runtime_dispatch=RuntimeClient(args.runtime_port,load_runtime,connected)
            live_options={}
            if runtime_dispatch is not None:
                live_options["runtime_dispatch"]=runtime_dispatch
            if args.cloud_port is not None:
                from standalone_client_cloud_client import CloudClient
                from standalone_client_cloud_credentials import load as load_cloud
                live_options["cloud_dispatch"]=CloudClient(args.cloud_port,load_cloud,connected)
            if args.knowledge_port is not None:
                from standalone_knowledge_client import KnowledgeClient
                from standalone_knowledge_credentials import load as load_knowledge
                live_options["knowledge_dispatch"]=KnowledgeClient(args.knowledge_port,load_knowledge,connected)
            if args.live_projects:
                try:
                    from standalone_reconnect import ProjectConnection
                    from standalone_credentials import load
                    # Only an explicitly saved credential may be reloaded automatically.
                    reload_token=load if args.credential_source.startswith("Windows Credential Manager") else None
                    with ProjectConnection(args.project,github_token,local_session,connected,reload_token=reload_token) as connection:
                        github_token=None
                        return run_live(args,neural_core,natural_prompt,neural_command,
                            project_dispatch=connection, **live_options)
                except (OSError,ValueError):
                    print("Project session unavailable.",file=sys.stderr)
                    return 2
            return run_live(args,neural_core,natural_prompt,neural_command,**live_options)
        return run_neural_terminal(args)
    try:
        with local_session(projects=args.project,github_token=github_token) if (args.session or args.project_session) else nullcontext(None) as session:
            return run_terminal(args,session.port if session else args.port,session.secret if session else secret)
    except (OSError,ValueError):
        print(role_line("ERROR","Local session gateway unavailable or invalid configuration."),file=sys.stderr)
        return 2

def run_terminal(args,port,credential):
    color=sys.stdout.isatty() and not args.no_color and "NO_COLOR" not in os.environ
    def run(command):
        result=offline(command) if port is None else connected(command,port,credential)
        print(render(result,color=color,json_output=args.json))
        return 0 if result.status=="ok" else 1
    if args.command:
        return run(" ".join(args.command))
    print("PHREX | STANDALONE — "+("PROJECT SESSION — READ ONLY" if args.project_session else ("SESSION GATEWAY — OFFLINE CAPABILITIES" if args.session else ("OFFLINE" if port is None else "LOCAL GATEWAY"))))
    print("Type help for available commands; exit to leave.")
    while True:
        try:
            command=input(user_prompt(color))
        except (EOFError,KeyboardInterrupt):
            print()
            return 0
        if command.strip().lower() in ("exit","quit"):
            return 0
        run(command)

from standalone_catalog import help_text, reserved

def neural_command(command):
    """Local process-owned capability; never exposed through project gateways."""
    action,_,prompt=command.strip().partition(" ")
    action=action.lower()
    if action in ("","help"):
        return CommandResult("ok","PHREX | Command Center","neutral",help_text(command))
    if action=="capabilities" and not prompt:
        return CommandResult("ok","PHREX | Neural Core","neutral",help_text("help"))
    if action=="model" and not prompt:
        ready=neural_core.model_available()
        return CommandResult("ok" if ready else "unavailable","PHREX | Model inventory",
            "operational" if ready else "warning",neural_core.MODEL+(" — inventory verified; generation not tested." if ready else " — unavailable or digest mismatch."))
    if action!="ask" or not prompt.strip():
        return CommandResult("denied","PHREX | Access denied","critical","Unsupported Neural Core command.")
    try:
        answer=neural_core.generate(prompt)
    except (neural_core.CoreUnavailable,ValueError):
        return CommandResult("unavailable","PHREX | Neural Core unavailable","warning","Local inference failed or prompt invalid.")
    return CommandResult("ok","PHREX | Neural Core — "+neural_core.MODEL,"operational",answer)

def natural_prompt(command):
    """Natural language is inference only, never command execution."""
    text=command.strip()
    action,_,rest=text.partition(" ")
    action=action.lower()
    if action=="ask":
        return rest.strip() or None
    if not text or reserved(text) or action in COMMANDS or action in ("model","exit","quit","clear","repair","exec","run","teach","remember","delete","shutdown") or text.startswith(("/","!","-")):
        return None
    return text

def run_neural_terminal(args):
    conversation=Conversation() if not args.command else None
    color=sys.stdout.isatty() and not args.no_color and "NO_COLOR" not in os.environ
    def run(command):
        if command.strip().lower()=="clear":
            if conversation is not None:
                conversation.clear()
            print(render(CommandResult("ok","PHREX | Session context","neutral","Conversation context cleared."),color=color,json_output=args.json),flush=True)
            return 0
        prompt=natural_prompt(command)
        if prompt is None:
            result=neural_command(command)
            print(render(result,color=color,json_output=args.json),flush=True)
            return 0 if result.status=="ok" else 1
        # Keep machine-readable stdout to one JSON object.
        if args.json and args.tokens is None and args.keep_alive is None:
            result=neural_command("ask "+prompt)
            print(render(result,json_output=True),flush=True)
            return 0 if result.status=="ok" else 1
        started=monotonic()
        pieces=[]
        stats=InferenceStats()
        first=None
        heartbeat=None
        progress=ProcessingDisplay(lambda text: print(text,end="",flush=True),color)
        response=ResponseStream(lambda text: print(text,end="",flush=True),color)
        if not args.json:
            progress.update("Verifying model and awaiting response...")
            if sys.stdout.isatty():
                heartbeat=Heartbeat(progress.update,interval=0.5 if color else 3)
                heartbeat.start()
        options={"num_predict":args.tokens or 256,"keep_alive":args.keep_alive or "2m"}
        if conversation is not None:
            options["conversation"]=conversation
        if not args.json:
            options["stats"]=stats
        iterator=neural_core.stream_generate(prompt,**options)
        try:
            for fragment in iterator:
                if first is None:
                    first=monotonic()-started
                    if heartbeat is not None:
                        heartbeat.close()
                    progress.close()
                    if not args.json:
                        print(role_line("TELEMETRY",f"First response: {first:.1f}s | Request: {relative_timestamp(first)}",color),flush=True)
                        print(turn_header("PHREX","Neural Core - "+neural_core.MODEL,color,elapsed=0),flush=True)

                pieces.append(fragment)
                if not args.json:
                    response.feed(safe_text(fragment))
            response.close()
            if not "".join(pieces).strip():
                raise neural_core.CoreUnavailable("Empty answer")
        except KeyboardInterrupt:
            if heartbeat is not None:
                heartbeat.close()
            progress.close()
            response.close()
            if not args.json:
                print("\n"+role_line("WARNING","Request interrupted; provider cancellation not confirmed.",color),flush=True)
            else:
                print(render(CommandResult("unavailable","PHREX | Interrupted","warning","Request interrupted."),json_output=True))
            return 130
        except (neural_core.CoreUnavailable,ValueError):
            if heartbeat is not None:
                heartbeat.close()
            progress.close()
            response.close()
            if not args.json:
                print("\n"+role_line("ERROR","Inference incomplete - local provider unavailable or response limit reached.",color),flush=True)
            else:
                print(render(CommandResult("unavailable","PHREX | Neural Core unavailable","warning","Local inference incomplete."),json_output=True))
            return 1
        finally:
            if heartbeat is not None:
                heartbeat.close()
            progress.close()
            iterator.close()
        if conversation is not None:
            conversation.remember(prompt,"".join(pieces))
        if args.json:
            print(render(CommandResult("ok","PHREX | Neural Core — "+neural_core.MODEL,"operational","".join(pieces)),json_output=True))
        else:
            details=stats.summary()
            print("\n"+turn_header("SUCCESS",f"Complete: {monotonic()-started:.1f}s | {neural_core.MODEL}",color,elapsed=0),flush=True)
            if details:
                print(role_line("TELEMETRY",details,color),flush=True)
        return 0
    if args.command:
        return run(" ".join(args.command))
    print(banner(neural_core.MODEL,args.tokens or 256,args.keep_alive or "2m",color=color))
    print("Ask naturally or use ask. Temporary session context only; no private memory, tools or cloud fallback.")
    print("Type help for commands; clear resets context; Ctrl+C interrupts a request; exit to leave.")
    while True:
        try:
            command=input(user_prompt(color))
        except (EOFError,KeyboardInterrupt):
            print()
            return 0
        if command.strip().lower() in ("exit","quit"):
            return 0
        run(command)

if __name__=="__main__":
    raise SystemExit(main())
