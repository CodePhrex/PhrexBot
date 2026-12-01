"""Reconstruct snapshots from controller-owned Git objects, not a worktree.

Only trusted, separately provisioned bare repositories may be supplied.
This backend is not an isolation boundary or production activation.
"""
import hashlib
import io
import os
from pathlib import Path
import re
import time
import tarfile
import tempfile

from ci_sentinel_git_budget import collect, remaining
from ci_sentinel import REPOSITORIES
from ci_sentinel_artifact import MAX_BYTES, MAX_FILES, MAX_FILE_BYTES
from ci_sentinel_canonical_artifact import canonicalize

class GitReconstruction:
    def __init__(self, git, repositories):
        self.git=str(Path(git))
        if not Path(git).is_absolute():
            raise ValueError("absolute Git executable required")
        self.repositories=dict(repositories)

    def _run(self, repo, *args, index=None, data=None, deadline):
        if repo not in REPOSITORIES or repo not in self.repositories:
            raise ValueError("unauthorized repository")
        path=Path(self.repositories[repo])
        if not path.is_absolute() or path.is_symlink() or not path.is_dir():
            raise ValueError("invalid controller repository")
        env={k:v for k,v in os.environ.items() if k.upper() in
             {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","TMPDIR","LANG","LC_ALL"}}
        env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0",GIT_NO_REPLACE_OBJECTS="1",
                   GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
        if index is not None:
            env["GIT_INDEX_FILE"]=str(index)
        return collect([self.git,"--git-dir="+str(path),
                        "-c","core.hooksPath="+os.devnull,
                        "-c","protocol.allow=never",*args],
                       cwd=str(path),env=env,data=data if data is not None else b"",
                       limit=MAX_BYTES,timeout=remaining(deadline))

    def _head(self, repo, sha, deadline):
        if not isinstance(sha,str) or not re.fullmatch("[a-f0-9]{40}",sha):
            raise ValueError("invalid commit")
        if self._run(repo,"rev-parse","--is-bare-repository",deadline=deadline).strip()!=b"true":
            raise ValueError("bare repository required")
        if self._run(repo,"rev-parse","--verify",sha+"^{commit}",deadline=deadline).strip()!=sha.encode():
            raise ValueError("commit mismatch")
        return sha

    def _snapshot(self, repo, tree, deadline):
        entries=self._run(repo,"ls-tree","-r","-z",tree,deadline=deadline).split(b"\0")
        entries=[e for e in entries if e]
        if not 0<len(entries)<=MAX_FILES:
            raise ValueError("invalid tree size")
        out=io.BytesIO()
        with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as archive:
            for entry in entries:
                meta,name=entry.split(b"\t",1)
                mode,kind,oid=meta.split()
                if mode not in (b"100644",b"100755") or kind!=b"blob" or not re.fullmatch(b"[a-f0-9]{40}",oid):
                    raise ValueError("nonregular source entry")
                obj=oid.decode("ascii")
                size=int(self._run(repo,"cat-file","-s",obj,deadline=deadline))
                if not 0<=size<=MAX_FILE_BYTES:
                    raise ValueError("blob too large")
                data=self._run(repo,"cat-file","blob",obj,deadline=deadline)
                if len(data)!=size or out.tell()+size+1024>MAX_BYTES:
                    raise ValueError("snapshot size mismatch")
                info=tarfile.TarInfo(name.decode("utf-8"))
                info.size=size
                info.mode=0o755 if mode==b"100755" else 0o644
                archive.addfile(info,io.BytesIO(data))
        result=canonicalize(out.getvalue())
        if result is None:
            raise ValueError("unsafe source snapshot")
        return result

    def read_baseline(self, repo, sha):
        deadline=time.monotonic()+120
        self._head(repo,sha,deadline)
        return sha,self._snapshot(repo,sha,deadline)

    def apply_patch(self, repo, sha, patch):
        deadline=time.monotonic()+120
        self._head(repo,sha,deadline)
        if type(patch) is not bytes or not 0<len(patch)<=1024*1024:
            raise ValueError("invalid patch")
        with tempfile.TemporaryDirectory(prefix="sentinel-index-") as temp:
            index=Path(temp)/"index"
            self._run(repo,"read-tree",sha,index=index,deadline=deadline)
            self._run(repo,"apply","--cached","--whitespace=nowarn","-",index=index,data=patch,deadline=deadline)
            tree=self._run(repo,"write-tree",index=index,deadline=deadline).strip().decode("ascii")
            if not re.fullmatch("[a-f0-9]{40}",tree):
                raise ValueError("invalid tree")
            result=self._snapshot(repo,tree,deadline)
        return sha,hashlib.sha256(patch).hexdigest(),result
