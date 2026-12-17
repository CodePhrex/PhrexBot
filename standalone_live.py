"""Windows interactive conversation view; session-only, local inference."""
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import monotonic, sleep
from threading import Thread, Event
from queue import Queue, Empty
import shutil
import sys
import os
import textwrap

from standalone_chroma import clock_label, relative_timestamp, role_line, ROLE_COLORS
from standalone_conversation import Conversation
from standalone_telemetry import InferenceStats
from standalone_catalog import help_text, completions, PROJECT
from standalone_cloud_presentation import cloud_action, cloud_notice, cloud_status_rows, cloud_snapshot_worker, cloud_verification_rows, cloud_verification_worker
from standalone_capabilities import resolve
from standalone_knowledge_policy import action as knowledge_action
from standalone_knowledge_client import knowledge_worker
from standalone_service_status import service_status
from standalone_session_status import ready_label, project_state, session_status, verification_worker, readiness_role, status_rows, inference_probe, compact_rows

def literal(text):
    return "".join(c if c in "\n\t" or c.isprintable() else "?" for c in text)

@dataclass
class Message:
    role: str
    text: str
    wall: datetime = field(default_factory=lambda: datetime.now().astimezone())
    born: float = field(default_factory=monotonic)

class History:
    def __init__(self):
        self.messages = deque(maxlen=100)
        self.requests = deque(maxlen=50)
        self.context = Conversation()
        self.scroll = 0

    def add(self, role, text):
        item=Message(role,literal(text)[:16000])
        self.messages.append(item)
        return item

    def clear(self):
        self.messages.clear()
        self.requests.clear()
        self.context.clear()
        self.scroll=0

    def snapshot(self):
        return [{"role":m.role,"text":m.text,"wall":m.wall.isoformat()} for m in self.messages]

    def restore(self, rows):
        from standalone_history_store import validated
        validated(rows)
        self.clear()
        for row in rows:
            stamp=datetime.fromisoformat(row["wall"])
            age=max(0,(datetime.now(timezone.utc)-stamp).total_seconds())
            self.messages.append(Message(row["role"],literal(row["text"]),stamp,monotonic()-age))
            if row["role"]=="YOU":
                self.requests.append(literal(row["text"])[:2000])
        # Explicitly do not replay saved messages into model context.

    def rows(self, width, now):
        rows=[]
        for item in self.messages:
            rows.append((item.role,f"{item.role} | {clock_label(item.wall)} | {relative_timestamp(now-item.born)}"))
            for line in item.text.expandtabs(4).split("\n"):
                rows.extend((item.role,"  "+part) for part in (textwrap.wrap(line,width=max(1,width-4),replace_whitespace=False,drop_whitespace=False) or [""]))
            rows.append(("", ""))
        return rows

def window_rows(history, width, height, now):
    rows=history.rows(width,now)
    count=max(1,height-7)
    history.scroll=min(max(0,history.scroll),max(0,len(rows)-count))
    end=len(rows)-history.scroll
    return rows[max(0,end-count):end]

def inference_worker(prompt, context, args, core, events, stop):
    """Worker emits data only; the main thread owns all UI and history."""
    iterator=None
    stats=InferenceStats()
    started=monotonic()
    parts=[]
    try:
        iterator=core.stream_generate(prompt,conversation=context,num_predict=args.tokens or 256,
                                      keep_alive=args.keep_alive or "2m",stats=stats)
        for part in iterator:
            if stop.is_set():
                return
            parts.append(part)
            events.put(("chunk",part))
        answer="".join(parts)
        if not answer.strip():
            raise ValueError("Empty answer")
        events.put(("done",(answer,monotonic()-started,stats.summary())))
    except Exception:
        events.put(("error","Local inference incomplete; provider unavailable or response limit reached."))
    finally:
        if iterator is not None:
            iterator.close()
        events.put(("finished",None))

def project_worker(command, dispatch, events):
    """Run only explicitly selected read-only commands, never inference."""
    try:
        entry=resolve(command)
        if entry is None or entry[0].action not in PROJECT:
            events.put(("project_error","Invalid project command syntax."))
        else:
            result=dispatch(command)
            events.put(("project_result",result))
    except Exception:
        events.put(("project_error","Project gateway unavailable."))
    finally:
        events.put(("project_finished",None))

def run_live(args, core, natural_prompt, neural_command, *, project_dispatch=None, runtime_dispatch=None, cloud_dispatch=None, knowledge_dispatch=None):
    if os.name!="nt" or not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Live view requires an interactive Windows console.",file=sys.stderr)
        return 2
    import msvcrt
    import ctypes
    store=None
    key=None
    revision=0
    if args.save_history:
        from standalone_history_store import ConversationStore, default_path
        try:
            store=ConversationStore(default_path())
        except (OSError,ValueError, __import__("sqlite3").Error):
            print("Saved history unavailable; no transcript opened.",file=sys.stderr)
            return 2
    kernel=ctypes.windll.kernel32
    from ctypes import wintypes
    kernel.GetStdHandle.argtypes=[wintypes.DWORD]
    kernel.GetStdHandle.restype=wintypes.HANDLE
    kernel.GetConsoleMode.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.GetConsoleMode.restype=wintypes.BOOL
    kernel.SetConsoleMode.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.SetConsoleMode.restype=wintypes.BOOL
    handle=kernel.GetStdHandle(-11 & 0xffffffff)
    original=wintypes.DWORD()
    if not kernel.GetConsoleMode(handle,ctypes.byref(original)) or not kernel.SetConsoleMode(handle,original.value|4):
        print("Live view requires VT-enabled console output.",file=sys.stderr)
        return 2
    h=History()
    h.add("SYSTEM",("Local inference + authorized read-only project reports. Reports are not saved or sent to the model. " if project_dispatch else "Local inference only; no cloud fallback or tools. ")+("Knowledge status gateway configured; authorization unverified. Status reports are not saved or sent to the model. " if knowledge_dispatch else "")+("Saved history enabled (plaintext on disk). Use /sessions or /new." if store else "No saved transcript."))
    report_view=History()
    showing_report=False
    report_kind="project"
    runtime_rows=()
    from standalone_runtime_freshness import RuntimeObservation
    runtime_observation=RuntimeObservation(enabled=runtime_dispatch is not None)
    gateway_state="checking" if project_dispatch else "disabled"
    startup_result="Startup verification not completed."
    model_state="not probed"
    component_view=History()
    component_rows=()
    inference_state=("WARNING","Inference: not tested")
    showing_components=False
    def persist():
        nonlocal revision
        if store is not None and key is not None:
            try:
                revision=store.save(key,h.snapshot(),revision)
            except (OSError,ValueError,__import__("sqlite3").Error):
                h.add("ERROR","Transcript save failed; disk history may be stale. Reopen before editing if changed.")
    def session_command(command):
        nonlocal key,revision
        action,_,value=command.partition(" ")
        action=action.lower()
        if action not in ("/sessions","/new","/open","/rename","/delete"):
            return False
        if store is None:
            h.add("WARNING","Saved history disabled. Start with --save-history.")
            return True
        try:
            if action=="/sessions":
                rows=store.list()
                h.add("SYSTEM","Saved conversations:\n"+"\n".join(k+" | "+title for k,title,_ in rows) if rows else "No saved conversations.")
            elif action=="/new":
                new_key=store.create(value.strip() or "New conversation")
                h.clear()
                key,revision=new_key,0
                h.add("SYSTEM","New saved conversation: "+key)
                persist()
            elif action=="/open":
                rows,new_revision=store.load(value.strip())
                h.restore(rows)
                key,revision=value.strip(),new_revision
                h.add("SYSTEM","History restored. Model context starts fresh.")
            elif action=="/rename":
                if key is None: raise ValueError("No conversation selected")
                store.rename(key,value.strip())
                h.add("SYSTEM","Conversation renamed.")
            elif action=="/delete":
                target=value.strip()
                store.delete(target)
                if target==key:
                    key=None; revision=0; h.clear()
                h.add("SYSTEM","Saved conversation deleted.")
        except (OSError,ValueError,__import__("sqlite3").Error):
            h.add("WARNING","Saved conversation operation failed; check ID, title or storage availability.")
        return True

    events=Queue()
    stop=Event()
    active=None
    prompt=""
    draft=""
    recalled=None
    current=""
    answer_item=None
    busy=False
    started=0.
    color=not args.no_color and "NO_COLOR" not in os.environ
    last_frame=None
    # Lightweight checks only; never refresh credentials or generate text automatically.
    verification_interval=300.0
    last_verified=None
    next_verification=0.0
    background_check=False
    def start_verification(*,background=False):
        nonlocal active,busy,started,gateway_state,background_check
        background_check=background
        gateway_state="checking" if project_dispatch else "disabled"
        busy=True; started=monotonic()
        active=Thread(target=verification_worker,args=(project_dispatch,events,core),daemon=True)
        active.start()
    def draw():
        nonlocal last_frame
        width,height=shutil.get_terminal_size((100,30))
        width=max(1,width-2)
        if width<28 or height<10:
            frame="Resize terminal to at least 30 x 10."
        else:
            visible=component_view if showing_components else (report_view if showing_report else h)
            if showing_components or (showing_report and report_kind in ("runtime","cloud")):
                all_rows=compact_rows(component_rows if showing_components else runtime_rows,width)
                count=max(1,height-7)
                visible.scroll=min(max(0,visible.scroll),max(0,len(all_rows)-count))
                rows=all_rows[visible.scroll:visible.scroll+count]
            else:
                rows=window_rows(visible,width,height,monotonic())
            def paint(role,value):
                value=literal(value)[:width]
                return "\x1b["+ROLE_COLORS[role]+"m"+value+"\x1b[0m" if color and role in ROLE_COLORS else value
            lines=[paint("PHREX","PHREX | CHROMA LIVE | "+core.MODEL),
                   paint("SYSTEM","Session history | "+("Component readiness" if showing_components else (("Unsaved Neural Cloud status" if report_kind=="cloud" else ("Unsaved production diagnostics" if report_kind=="runtime" else ("Unsaved knowledge status" if report_kind=="knowledge" else "Unsaved project report"))) if showing_report else ("Browsing" if h.scroll else "Live")))+" | "+clock_label(datetime.now().astimezone())),"-"*width]
            lines.extend(paint(role,text) for role,text in rows)
            lines.extend([""]*max(0,height-7-len(rows)))
            status=f"PROCESSING | {monotonic()-started:.1f}s" if busy else (("READY | Neural Cloud status (unsaved)" if report_kind=="cloud" else ("READY | Production diagnostics (unsaved)" if report_kind=="runtime" else ("READY | Knowledge status (unsaved)" if report_kind=="knowledge" else "READY | Project report (unsaved)"))) if showing_report else ready_label(project_dispatch is not None,gateway_state))
            lines.extend([paint("PROCESSING" if busy else readiness_role(project_dispatch is not None,gateway_state),status),
                          paint("YOU","YOU > "+current[-max(1,width-6):]),
                          "Up/Down recall | PgUp/PgDn history | Esc exit"[:width],
                          "/clear resets history + context | /help"[:width]])
            frame="\n".join(lines)
        if frame!=last_frame:
            sys.stdout.write("\x1b[H\x1b[J"+frame)
            sys.stdout.flush()
            last_frame=frame
    try:
        sys.stdout.write("\x1b[?1049h\x1b[?25l")
        start_verification()
        while True:
            while True:
                try: kind,value=events.get_nowait()
                except Empty: break
                if kind=="chunk":
                    if answer_item is None:
                        answer_item=h.add("PHREX","")
                    answer_item.text=(answer_item.text+literal(value))[:16000]
                elif kind=="done":
                    answer,elapsed,details=value
                    h.context.remember(prompt,answer)
                    h.add("SUCCESS",f"Complete: {elapsed:.1f}s"+(" | "+details if details else ""))
                elif kind=="error":
                    h.add("ERROR",value)
                elif kind=="inference_probe":
                    inference_state=value
                    h.add(value[0],value[1])
                    busy=False
                elif kind=="model_verification":
                    model_state=value
                elif kind=="verification_result":
                    last_verified=datetime.now().astimezone()
                    next_verification=monotonic()+verification_interval
                    gateway_state=project_state(value.status) if project_dispatch else "disabled"
                    startup_result="Neural Core: "+model_state+"; inference not verified by inventory\nProject readiness: "+gateway_state+"\n"+value.text
                    if not background_check:
                        h.add(readiness_role(project_dispatch is not None,gateway_state), "PHREX | Verification\n"+startup_result)
                    background_check=False
                    busy=False
                elif kind=="cloud_result":
                    runtime_observation.record(value.status)
                    runtime_rows=cloud_status_rows(value)
                    busy=False
                elif kind=="cloud_verification_result":
                    runtime_rows=cloud_verification_rows(value)
                    busy=False
                elif kind=="runtime_result":
                    runtime_observation.record(value.status)
                    from standalone_runtime_presentation import diagnostic_rows
                    runtime_rows=diagnostic_rows(value)
                    busy=False
                elif kind=="knowledge_result":
                    report_view.add("PHREX" if value.status=="ok" else "WARNING",value.title+"\n"+value.text)
                    busy=False
                elif kind=="project_result":
                    gateway_state=project_state(value.status)
                    report_view.add("PHREX" if value.status=="ok" else "WARNING",value.title+"\n"+value.text)
                elif kind=="project_error":
                    gateway_state="unverified"
                    report_view.add("WARNING",value)
                elif kind=="project_finished":
                    busy=False
                elif kind=="finished":
                    busy=False
                    persist()
            if not busy and not current and not showing_components and not showing_report and monotonic()>=next_verification:
                start_verification(background=True)
            draw()
            if not msvcrt.kbhit():
                sleep(.08)
                continue
            ch=msvcrt.getwch()
            if ch in ("\x00","\xe0"):
                scan=msvcrt.getwch()
                visible=component_view if showing_components else (report_view if showing_report else h)
                compact=showing_components or (showing_report and report_kind in ("runtime","cloud"))
                if scan=="I": visible.scroll=max(0,visible.scroll-10) if compact else visible.scroll+10
                elif scan=="Q": visible.scroll=visible.scroll+10 if compact else max(0,visible.scroll-10)
                elif scan=="H" and h.requests:
                    if recalled is None: draft=current; recalled=len(h.requests)
                    recalled=max(0,recalled-1); current=h.requests[recalled]
                elif scan=="P" and recalled is not None:
                    recalled+=1
                    if recalled>=len(h.requests): recalled=None; current=draft
                    else: current=h.requests[recalled]
                continue
            if ch in ("\x1b","\x03"):
                return 0
            if ch=="\t":
                options=completions(current,live=True)
                if len(options)==1: current=options[0]+" "
                elif options: h.add("SYSTEM","Completions: "+", ".join(options))
                recalled=None; continue
            if ch=="\b": current=current[:-1]; recalled=None; continue
            if ch in ("\r","\n"):
                if busy: continue
                command=current.strip()
                current=""; recalled=None; h.scroll=0
                if not command: continue
                showing_report=False
                showing_components=False
                component_view.scroll=0
                cloud=cloud_action(command)
                if cloud is not None:
                    report_view.clear(); showing_report=True; report_kind="cloud"
                    runtime_rows=cloud_notice(cloud,connected=runtime_dispatch is not None,
                                              verification_connected=cloud_dispatch is not None)
                    if runtime_rows is not None:
                        continue
                    busy=True; started=monotonic()
                    if cloud=="status":
                        runtime_rows=(("PROCESSING","│ Retrieving Neural Cloud configuration snapshot"),)
                        active=Thread(target=cloud_snapshot_worker,args=(runtime_dispatch,events),daemon=True)
                    else:
                        runtime_rows=(("PROCESSING","│ Requesting independent cloud gateway"),)
                        active=Thread(target=cloud_verification_worker,args=(cloud_dispatch,cloud,events),daemon=True)
                    active.start(); continue
                if command.lower().split()[0]=="runtime-health":
                    report_view.clear(); showing_report=True; report_kind="runtime"
                    runtime_rows=(("PROCESSING","│ Retrieving production snapshot"),)
                    if command.lower()!="runtime-health" or runtime_dispatch is None:
                        runtime_rows=(("WARNING","│ Use runtime-health with explicit --runtime-port configuration; no arguments."),)
                        continue
                    busy=True; started=monotonic()
                    def runtime_worker():
                        from standalone_runtime_client import read_snapshot
                        events.put(("runtime_result",read_snapshot(runtime_dispatch)))
                    active=Thread(target=runtime_worker,daemon=True); active.start(); continue
                if knowledge_action(command) is not None:
                    report_kind="knowledge"
                    report_view.clear(); showing_report=True
                    report_view.add("YOU",command)
                    if knowledge_dispatch is None:
                        report_view.add("WARNING","Knowledge status requires explicit --knowledge-port and a dedicated authorized service credential.")
                        continue
                    busy=True; started=monotonic()
                    active=Thread(target=knowledge_worker,args=(command,knowledge_dispatch,events),daemon=True)
                    active.start(); continue
                if project_dispatch is not None and command.lower().split()[0] in PROJECT:
                    report_kind="project"
                    report_view.clear()
                    report_view.add("YOU",command)
                    showing_report=True
                    busy=True; started=monotonic()
                    active=Thread(target=project_worker,args=(command,project_dispatch,events),daemon=True)
                    active.start()
                    continue
                if command.lower() in ("exit","quit","/exit"): return 0
                if session_command(command): continue
                if command.lower() in ("clear","/clear"):
                    h.clear(); h.add("SYSTEM","Session history and model context cleared."); persist(); continue
                if command.lower()=="/inference":
                    busy=True; started=monotonic()
                    def probe_worker():
                        events.put(("inference_probe",inference_probe(core,stop)))
                    active=Thread(target=probe_worker,daemon=True); active.start(); continue
                if command.lower()=="/verify":
                    start_verification(); continue
                if command.lower()=="/startup":
                    h.add("SYSTEM",startup_result+"\nLast verification: "+(last_verified.isoformat(timespec="seconds") if last_verified else "not completed")); continue
                if command.lower()=="/credentials":
                    h.add("SYSTEM","Credential source: "+getattr(args,"credential_source","not applicable")+"\nUse --remember-token to save, --prompt-token to bypass, or --forget-token alone to remove. Restart to reauthenticate."); continue
                if command.lower() in ("capabilities","/status"):
                    result=service_status()
                    component_view.clear()
                    component_rows=tuple((role,"\u2502 "+line) for role,line in status_rows(project_dispatch is not None,gateway_state,store is not None,result.text,model_state,getattr(args,"credential_source","not applicable"),inference_state))
                    component_rows+=(("SYSTEM","Production gateway: "+runtime_observation.label()),)
                    component_rows+=(("SYSTEM","Cloud verification gateway: "+("configured; use /cloud result" if cloud_dispatch is not None else "disabled")),)
                    component_rows+=(("SYSTEM","Knowledge status gateway: "+("configured; authorization unverified" if knowledge_dispatch is not None else "disabled")),)
                    component_rows+=(("TELEMETRY","Last verification: "+(last_verified.isoformat(timespec="seconds") if last_verified else "not completed")),)
                    showing_components=True; continue
                if command.lower().split()[0] in ("help","/help","/history"):
                    h.add("SYSTEM",help_text(command,live=True,projects=project_dispatch is not None,saved=store is not None,knowledge=knowledge_dispatch is not None)+"\nProduction diagnostics: runtime-health, /cloud status (require --runtime-port). Cloud verification: /cloud verify, /cloud result (separate --cloud-port and credential). /cloud help for scope."); continue
                if command.lower()=="health":
                    result=service_status()
                    h.add("SYSTEM" if result.status=="ok" else "WARNING",result.text); continue
                if command.lower()=="model":
                    result=neural_command(command)
                    h.add("SYSTEM" if result.status=="ok" else "WARNING",result.text); continue
                if store is not None and key is None:
                    try:
                        key=store.create(command[:80]); revision=0
                    except (OSError,ValueError,__import__("sqlite3").Error):
                        h.add("ERROR","Cannot create saved conversation."); continue
                h.requests.append(command)
                h.add("YOU",command)
                prompt=natural_prompt(command)
                if prompt is None:
                    # Do not turn reserved commands into inference or allow actions.
                    if command.lower() in ("capabilities",):
                        h.add("SYSTEM","Local Neural Core; session-only context; no tools or cloud fallback.")
                    else:
                        h.add("WARNING","Command requires its authorized runtime. Use help search COMMAND for details.")
                    continue
                persist()
                busy=True; started=monotonic(); answer_item=None
                active=Thread(target=inference_worker,args=(prompt,h.context,args,core,events,stop),daemon=True)
                active.start()
                continue
            if ch.isprintable() and len(current)<2000:
                current+=ch; recalled=None
    except KeyboardInterrupt:
        return 130
    finally:
        stop.set()
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()
        kernel.SetConsoleMode(handle,original.value)
