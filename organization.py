"""Deterministic, metadata-only conversation organization suggestions."""
from datetime import datetime, timezone
import re


_UNASSIGNED = {"", "unassigned", "no project", "a classificar"}
_WORD = re.compile(r"[^\w]+", re.UNICODE)
_AGE = 168 * 60 * 60
_PROJECT_EXCLUSIONS = ("hidden", "mirror", "auto", "conflict", "ambiguous", "archived", "shelved",
                       "live", "running", "pending", "dependent", "dependency")


def _norm(value):
    return _WORD.sub(" ", str(value or "").casefold()).strip()


def _timestamp(value):
    """Return epoch only for unambiguous numeric or ISO timestamp values."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def _profile(row):
    return str(row.get("profile") or row.get("account") or "").strip().casefold()


def _path_key(value):
    """Compare absolute local paths using the syntax of the recorded path."""
    if not isinstance(value, str) or not value or any(ord(char) < 32 for char in value):
        return None
    windows = re.match(r"^[A-Za-z]:[/\\]", value)
    if windows:
        path = value[2:].replace("\\", "/")
    elif value.startswith("/") and not value.startswith("//"):
        path = value
    else:
        return None
    parts = tuple(part for part in path.split("/") if part)
    if not parts or any(part in (".", "..") for part in parts):
        return None
    if windows:
        if any(part.endswith((".", " ")) or re.search(r'[<>:"|?*]', part) for part in parts):
            return None
        return value[:2].lower(), tuple(part.lower() for part in parts)
    return "/", parts


def suggest(rows: list[dict], folders: list[dict], now: float) -> list[dict]:
    """Suggest a project only from unique, inspectable metadata evidence.

    Folder names are not identities: duplicate names are disambiguated only by
    a matching explicit project path/cwd and profile. Conversation text is
    never inspected or copied into a reason.
    """
    candidates = []
    for folder in folders:
        name = folder.get("name")
        if (not isinstance(name, str) or not name.strip()
                or any(folder.get(key) for key in _PROJECT_EXCLUSIONS)
                or _norm(folder.get("category")) == "archive"):
            continue
        path = _path_key(folder.get("path"))
        if folder.get("path") and path is None:
            continue
        candidates.append((path, _profile(folder), name.strip(), _norm(name)))

    results = []
    for index, row in enumerate(rows):
        if str(row.get("project", "")).strip().casefold() not in _UNASSIGNED:
            continue
        if row.get("kind") in ("turn", "archive") or any(row.get(key) for key in _PROJECT_EXCLUSIONS):
            continue
        profile = _profile(row)
        eligible = [c for c in candidates if not profile or not c[1] or c[1] == profile]
        explicit = [row[key] for key in ("workspacePath", "cwd", "project_path")
                    if row.get(key) not in (None, "")]
        if not explicit and row.get("path"):
            explicit.append(row["path"])
        if explicit:
            paths = {_path_key(path) for path in explicit}
            if None in paths or len(paths) != 1:
                continue
            path = paths.pop()
            matched = [c for c in eligible if c[0] == path]
            reason, confidence = "Project path matches folder metadata", "high"
            # Only native readers can assert this field. Never inspect a
            # filesystem path supplied by an imported conversation.
            if not matched and row.get('derivedFolder') and path[1][-1] in (
                    'src','tests','docs','scripts','app','reports'):
                parent=(path[0],path[1][:-1])
                if any(c[0]==path for c in candidates):
                    continue
                matched=[c for c in eligible if c[0]==parent]
                reason="Recorded work folder is a standard subfolder of this project"
        else:
            title = _norm(row.get("title"))
            matched = [c for c in eligible if len(c[3]) >= 5 and f" {c[3]} " in f" {title} "]
            reason, confidence = "Project name appears in conversation title", "low"
        unique = {(path, scope, name) for path, scope, name, _ in matched}
        if len(unique) != 1:
            continue
        _, scope, name = unique.pop()
        if scope and scope != profile:
            continue
        results.append({"uid": row.get("uid", index), "project": name,
                        "reason": reason, "confidence": confidence})
    return results


def archive_candidates(rows: list[dict], now: float) -> list[int]:
    """Return Shelf-only archive review candidates older than 168h.

    Requires a reliable explicit activity timestamp. This function performs
    no native/client operation and does not archive anything itself.
    """
    result = []
    for index, row in enumerate(rows):
        uid = row.get("uid", index)
        if type(uid) is not int:
            continue
        if any(row.get(key) for key in ("pinned", "star", "live", "running", "pending",
                                        "conflict", "ambiguous", "auto", "dependent",
                                        "dependency", "mirror")):
            continue
        if row.get("kind") in ("turn", "archive") or row.get("archived") is True:
            continue
        value = next((row.get(key) for key in ("last_activity", "last_active", "activity_time", "time")
                      if row.get(key) is not None), None)
        stamp = _timestamp(value)
        if stamp is None or not stamp>0:
            continue
        age = float(now) - stamp
        if age > _AGE:
            result.append(uid)
    return result
