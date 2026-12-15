"""Conservative, read-only local Git metadata inspection."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile


_TIMEOUT = 5
_GIT = shutil.which("git")
_GIT = str(Path(_GIT).resolve()) if _GIT else None
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_CLOUD_RECALL = 0x00400000 | 0x00040000
_GIT_OPTIONS = [
    "-c", "core.fsmonitor=false",
    "-c", "core.hooksPath=NUL",
    "-c", "diff.external=",
    "-c", "credential.helper=",
    "-c", "core.untrackedCache=false",
    "-c", "core.preloadIndex=false",
]


def _env():
    env = {
        "PATH": os.environ.get("PATH", ""),
        "SystemRoot": os.environ.get("SystemRoot", ""),
        "WINDIR": os.environ.get("WINDIR", ""),
        "HOME": tempfile.gettempdir(),
        "XDG_CONFIG_HOME": tempfile.gettempdir(),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": "none",
        "GIT_PAGER": "cat",
        "GIT_EXTERNAL_DIFF": "",
        "GIT_TRACE": "0",
        "GIT_TRACE_SETUP": "0",
        "GIT_TRACE_PERFORMANCE": "0",
        "GIT_TRACE2": "",
        "GIT_TRACE2_EVENT": "",
        "GIT_TRACE2_PERF": "",
    }
    return env


def _git(path, *args):
    if not _GIT or not Path(_GIT).is_absolute():
        return None
    try:
        proc = subprocess.run(
            [_GIT, *_GIT_OPTIONS, *args], cwd=str(path), env=_env(),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=_TIMEOUT, check=False,
            text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode != 0:
            return None
        return proc.stdout.rstrip("\r\n")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _sanitize_origin(value):
    """Strip credentials and query/fragment before hashing origin identity."""
    value = value.strip()
    if not value or "\n" in value or "\r" in value:
        return None
    # SCP-like URLs have no userinfo syntax; preserve the host/path only.
    if re.match(r"^[^/\\:]+@[^/:]+:.+", value):
        value = value.split("@", 1)[1]
        return value.casefold()
    if "://" not in value:
        # Local filesystem origins can disclose user paths; do not use them.
        return None
    scheme, rest = value.split("://", 1)
    authority, sep, tail = rest.partition("/")
    authority = authority.rsplit("@", 1)[-1]
    tail = tail.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if not authority:
        return None
    return f"{scheme.casefold()}://{authority.casefold()}/{tail}" if tail else f"{scheme.casefold()}://{authority.casefold()}"


def _identity(path):
    origin = _git(path, "config", "--local", "--get", "remote.origin.url")
    clean = _sanitize_origin(origin) if origin is not None else None
    if clean:
        return hashlib.sha256(("origin:" + clean).encode("utf-8")).hexdigest()
    common = _git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common:
        # Hash only the resolved directory string; never return it.
        try:
            common = str(Path(common).resolve())
        except OSError:
            pass
        return hashlib.sha256(("common:" + common.casefold()).encode("utf-8")).hexdigest()
    return hashlib.sha256(("path:" + str(path.resolve()).casefold()).encode("utf-8")).hexdigest()


def _is_repo(path):
    return _git(path, "rev-parse", "--is-inside-work-tree") == "true"


def _safe_chain(path):
    """Reject symlink, reparse point, and cloud-recall path components."""
    try:
        absolute = Path(os.path.abspath(path))
        for part in reversed((absolute, *absolute.parents)):
            info = part.lstat()
            attrs = getattr(info, "st_file_attributes", 0)
            if stat.S_ISLNK(info.st_mode) or attrs & (_REPARSE | _CLOUD_RECALL):
                return False
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def _has_real_git(path):
    """Require a regular .git directory or a valid worktree gitdir file."""
    entry = path / ".git"
    try:
        info = entry.lstat()
        attrs = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attrs & (_REPARSE | _CLOUD_RECALL):
            return False
        if stat.S_ISDIR(info.st_mode):
            return _safe_chain(entry)
        if not stat.S_ISREG(info.st_mode):
            return False
        raw = entry.read_text(encoding="utf-8", errors="strict")
        if len(raw) > 4096 or not raw.startswith("gitdir:") or "\n" not in raw:
            return False
        target_text = raw.splitlines()[0][len("gitdir:"):].strip()
        if not target_text:
            return False
        target = Path(target_text)
        if not target.is_absolute():
            target = path / target
        target = Path(os.path.abspath(target))
        return target.is_dir() and _safe_chain(target)
    except (OSError, UnicodeError, RuntimeError, ValueError):
        return False


def _inspect_one(path, ignored=None, trusted=False):
    result = {"path": str(path), "identity": _identity(path), "dirty": None,
              "ignored": ignored, "ahead": None, "worktrees": None,
              "reason": "Metadata only; status not run because repository is untrusted"}
    if not trusted:
        upstream = _git(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
        if upstream:
            count = _git(path, "rev-list", "--count", "@{upstream}..HEAD")
            try:
                result["ahead"] = int(count) if count is not None else None
            except ValueError:
                pass
        listing = _git(path, "worktree", "list", "--porcelain")
        if listing is not None:
            result["worktrees"] = sum(line.startswith("worktree ") for line in listing.splitlines())
        return result
    # `status` is read-only with optional index writes disabled. Disable rename
    # detection to reduce parser/workload exposure. It may read changed file
    # content and invoke configured clean filters, hence trusted=True is explicit.
    status = _git(path, "status", "--porcelain=v1", "--untracked-files=normal",
                  "--ignore-submodules=all", "--no-renames")
    if status is None:
        return result
    result["dirty"] = bool(status)
    result["reason"] = ("Trusted status detected local changes; preserve for review"
                         if result["dirty"] else "Trusted status reports no local changes")
    # Upstream comparison reads only local refs; it does not contact a remote.
    upstream = _git(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if upstream:
        count = _git(path, "rev-list", "--count", "@{upstream}..HEAD")
        try:
            result["ahead"] = int(count) if count is not None else None
        except ValueError:
            pass
    listing = _git(path, "worktree", "list", "--porcelain")
    if listing is not None:
        result["worktrees"] = sum(line.startswith("worktree ") for line in listing.splitlines())
    return result


def inspect(root: Path, trusted: bool = False) -> list[dict]:
    """Inspect selected directory and immediate children.

    Default mode reads Git metadata only. `trusted=True` allows Git status,
    which can read changed content and execute repository-configured clean
    filters; use only for repositories the caller explicitly trusts.
    """
    root = Path(root)
    try:
        if not root.is_absolute() or not root.is_dir() or not _safe_chain(root):
            return []
        candidates = [root] if _has_real_git(root) else []
        try:
            candidates.extend(sorted((p for p in root.iterdir() if p.is_dir() and _safe_chain(p)
                                      and _has_real_git(p)),
                                    key=lambda p: p.name.casefold()))
        except OSError:
            return []
        rows = []
        for path in candidates:
            if not _is_repo(path):
                continue
            ignored = None
            if path != root and _is_repo(root):
                rel = os.path.relpath(path, root)
                try:
                    proc = subprocess.run([_GIT, *_GIT_OPTIONS, "check-ignore", "-q", "--no-index", "--", rel],
                                          cwd=str(root), env=_env(), stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          timeout=_TIMEOUT, check=False,
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    ignored = proc.returncode == 0 if proc.returncode in (0, 1) else None
                except (OSError, subprocess.TimeoutExpired):
                    ignored = None
            rows.append(_inspect_one(path, ignored, trusted))
        return rows
    except (OSError, RuntimeError, ValueError):
        return []
