"""Validate source snapshots in memory; never extract or execute an archive."""
import hashlib
import io
import re
import tarfile
from pathlib import PurePosixPath

MAX_BYTES=16*1024*1024
MAX_FILES=4096
MAX_FILE_BYTES=2*1024*1024
COMPONENT=re.compile(r"^[A-Za-z0-9_. -]+$")
RESERVED={"con","prn","aux","nul",*(f"com{i}" for i in range(1,10)),*(f"lpt{i}" for i in range(1,10))}

def inspect_archive(payload):
    """Accept only uncompressed regular-file tar snapshots with portable paths."""
    if type(payload) is not bytes or not 0<len(payload)<=MAX_BYTES:
        return None
    seen=set()
    files={}
    total=0
    try:
        with tarfile.open(fileobj=io.BytesIO(payload),mode="r:") as archive:
            for entry in archive:
                name=entry.name
                parts=name.split("/")
                if (not entry.isfile() or entry.issparse() or entry.pax_headers
                    or not parts or len(name)>240 or any(
                        not COMPONENT.fullmatch(p) or p in (".","..") or
                        p.endswith((" ",".")) or p.casefold().split(".")[0] in RESERVED
                        or p.casefold()==".git" for p in parts)):
                    return None
                folded=name.casefold()
                if folded in seen or len(seen)>=MAX_FILES:
                    return None
                seen.add(folded)
                if not 0<=entry.size<=MAX_FILE_BYTES:
                    return None
                total+=entry.size
                if total>MAX_BYTES:
                    return None
                stream=archive.extractfile(entry)
                if stream is None:
                    return None
                data=stream.read(entry.size+1)
                if len(data)!=entry.size:
                    return None
                files[folded]=hashlib.sha256(data).hexdigest()
        if not files or any(str(parent) in seen for name in seen for parent in PurePosixPath(name).parents if str(parent)!="."):
            return None
        return {"archive_sha256":hashlib.sha256(payload).hexdigest(),
                "file_count":len(files),"total_bytes":total,"files":files}
    except (tarfile.TarError,OSError,ValueError,OverflowError):
        return None
