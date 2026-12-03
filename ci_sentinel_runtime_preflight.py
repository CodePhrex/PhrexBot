"""Fixed trusted diagnostic only; never authorizes candidate execution."""
import json
import subprocess
from ci_sentinel_isolation_probe import fixture_command

PROBE = r'''
import json, os, pathlib
p = pathlib.Path
status = dict(line.split(":", 1) for line in p("/proc/self/status").read_text().splitlines() if ":" in line)
paths = ("/run/WSL", "/mnt/wslg", "/mnt/c", "/init", "/dev/dxg",
         "/tmp/.X11-unix", "/proc/sys/fs/binfmt_misc/WSLInterop")
checks = {
    "uid": os.getuid() == 65534 and os.getgid() == 65534,
    "capabilities": int(status["CapEff"].strip(), 16) == 0,
    "no_new_privileges": status["NoNewPrivs"].strip() == "1",
    "seccomp": status["Seccomp"].strip() == "2",
    "host_paths_absent": all(not os.path.lexists(x) for x in paths),
    "memory": p("/sys/fs/cgroup/memory.max").read_text().strip() == "536870912",
    "cpu": p("/sys/fs/cgroup/cpu.max").read_text().split() == ["100000", "100000"],
    "pids": p("/sys/fs/cgroup/pids.max").read_text().strip() == "128",
    "network": len(p("/proc/net/route").read_text().splitlines()) == 1
               and set(os.listdir("/sys/class/net")) == {"lo"},
}
import errno
try:
    with open("/sentinel-preflight-write", "x"):
        pass
except OSError as exc:
    checks["readonly"] = exc.errno == errno.EROFS
else:
    checks["readonly"] = False
print(json.dumps(checks, sort_keys=True))
'''
CHECKS = frozenset(("uid", "capabilities", "no_new_privileges", "seccomp",
                    "host_paths_absent", "memory", "cpu", "pids", "network", "readonly"))

def preflight(wsl, run=subprocess.run):
    """Measure a fresh trusted container; no reusable isolation authorization."""
    failed = {"passed": False, "checks": {}, "production_enabled": False}
    try:
        result = run(fixture_command(wsl), input=PROBE.encode(),
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     timeout=45, check=False)
        if result.returncode != 0 or len(result.stdout) > 4096:
            return failed
        checks = json.loads(result.stdout)
        if not isinstance(checks, dict) or set(checks) != CHECKS:
            return failed
        if any(type(v) is not bool for v in checks.values()):
            return failed
        return {"passed": all(checks.values()), "checks": checks,
                "production_enabled": False}
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return failed
