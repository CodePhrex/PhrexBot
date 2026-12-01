"""Resource budgets for trusted local Git subprocesses.

Direct child only: descendant containment requires a separate runtime boundary.
"""
import subprocess
import tempfile
import threading
import time

def remaining(deadline, clock=time.monotonic):
    budget=deadline-clock()
    if budget<=0:
        raise TimeoutError("reconstruction deadline exceeded")
    return min(20,budget)

def collect(args, *, cwd, env, data, limit, timeout):
    if type(data) is not bytes or len(data)>1024*1024:
        raise ValueError("invalid input")
    with tempfile.TemporaryFile() as stdin:
        stdin.write(data)
        stdin.seek(0)
        with subprocess.Popen(args,cwd=cwd,env=env,stdin=stdin,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            expired=threading.Event()
            def stop():
                expired.set()
                try:
                    proc.kill()
                except OSError:
                    pass
            timer=threading.Timer(timeout,stop)
            timer.daemon=True
            timer.start()
            try:
                result=proc.stdout.read(limit+1)
                if len(result)>limit:
                    raise ValueError("output limit exceeded")
                if proc.wait(timeout=2)!=0 or expired.is_set():
                    raise ValueError("command failed or timed out")
                return result
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()
