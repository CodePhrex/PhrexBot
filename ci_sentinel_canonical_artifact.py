"""Canonical in-memory staging; no extraction, Git access or execution."""
import io
import tarfile
from ci_sentinel_artifact import inspect_archive, MAX_BYTES

def canonicalize(payload):
    """Rebuild accepted snapshots, discarding metadata and trailing data.

    Preserve only portable names, bytes and the executable bit. Consumers
    must use the returned bytes, never the original archive.
    """
    before=inspect_archive(payload)
    if before is None:
        return None
    try:
        with tarfile.open(fileobj=io.BytesIO(payload),mode="r:") as source:
            entries=sorted(source.getmembers(),key=lambda e:e.name)
            output=io.BytesIO()
            with tarfile.open(fileobj=output,mode="w",format=tarfile.USTAR_FORMAT) as dest:
                for entry in entries:
                    data=source.extractfile(entry).read()
                    clean=tarfile.TarInfo(entry.name)
                    clean.size=len(data)
                    clean.mode=0o755 if entry.mode & 0o111 else 0o644
                    clean.mtime=0
                    dest.addfile(clean,io.BytesIO(data))
                    if output.tell()>MAX_BYTES:
                        return None
            result=output.getvalue()
        after=inspect_archive(result)
        if after is None or after["files"]!=before["files"]:
            return None
        return result
    except (tarfile.TarError,OSError,ValueError,OverflowError,AttributeError):
        return None
