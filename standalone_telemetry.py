"""Terminal-safe CHROMA progress and measured inference statistics."""
from threading import Event, Thread
from time import monotonic
from dataclasses import dataclass

@dataclass
class InferenceStats:
    generated_tokens: int | None = None
    generation_ns: int | None = None

    def capture(self,frame):
        count=frame.get("eval_count")
        duration=frame.get("eval_duration")
        self.generated_tokens=count if type(count) is int and 0<=count<=512 else None
        self.generation_ns=duration if type(duration) is int and 0<duration<=10**13 else None

    def summary(self):
        parts=[]
        if self.generated_tokens is not None:
            parts.append(f"{self.generated_tokens} generated tokens")
        if self.generated_tokens is not None and self.generation_ns is not None:
            parts.append(f"{self.generated_tokens*1e9/self.generation_ns:.1f} tokens/s (provider)")
        return " · ".join(parts)

class Heartbeat:
    """Only writes complete status lines before the first output fragment."""
    def __init__(self,write,*,interval=3):
        self.write=write
        self.interval=interval
        self._stop=Event()
        self._thread=None
        self.started=monotonic()

    def start(self):
        self._thread=Thread(target=self._run,daemon=True)
        self._thread.start()

    def _run(self):
        for i in range(1,101):
            if self._stop.wait(self.interval):
                return
            self.write(f"{'◐◓◑◒'[i%4]} Awaiting first response · {monotonic()-self.started:.1f}s")

    def close(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread=None

def banner(model,tokens,retention,*,color=False):
    # Block and box characters occupy one cell in the target Windows console.
    artwork=("█▀█ █ █ █▀█ █▀▀ ▀▄▀","█▀▀ █▀█ █▀▄ ██▄ █ █","N E U R A L   C O R E")
    width=max(42,max(len(line) for line in artwork)+4)
    rows=["╔"+"═"*width+"╗"]
    rows.extend("║"+line.center(width)+"║" for line in artwork)
    rows.append("╚"+"═"*width+"╝")
    if color:
        rows=["\x1b[96m"+line+"\x1b[0m" for line in rows]
    return "\n".join((*rows,
        "PHREX | STANDALONE — NEURAL CORE",
        f"Model: {model} · Readiness: untested",
        f"Output: {tokens} tokens max · Retention: {retention}",
        "Context: session only · Cloud fallback: disabled",
    ))
