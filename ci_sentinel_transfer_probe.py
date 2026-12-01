"""Fixed artifact transport acceptance; never executes candidate sources."""
import hashlib
import io
import subprocess
import tarfile
from ci_sentinel_isolation_probe import fixture_command
from ci_sentinel_canonical_artifact import canonicalize

# Fixed controller-authored data and fixed consumer; not a production runner.
FIXTURE=b"sentinel-transfer-fixture-v1\n"
CONSUMER="""import hashlib,sys
data=sys.stdin.buffer.read(65537)
if len(data)>65536: raise SystemExit(2)
print(hashlib.sha256(data).hexdigest())
"""

def fixture_archive():
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        entry=tarfile.TarInfo("fixture.txt")
        entry.size=len(FIXTURE)
        archive.addfile(entry,io.BytesIO(FIXTURE))
    return canonicalize(out.getvalue())

def probe_transfer(wsl, run=subprocess.run):
    payload=fixture_archive()
    if payload is None or len(payload)>65536:
        return False
    command=fixture_command(wsl)[:-1]+["-c",CONSUMER]
    try:
        result=run(command,input=payload,stdout=subprocess.PIPE,
                   stderr=subprocess.DEVNULL,timeout=45,check=False)
        return (result.returncode==0 and result.stdout==
                hashlib.sha256(payload).hexdigest().encode("ascii")+b"\n")
    except (OSError,subprocess.SubprocessError):
        return False
