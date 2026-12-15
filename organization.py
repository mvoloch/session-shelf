"""Deterministic, metadata-only conversation organization suggestions."""
from datetime import datetime, timezone
import re


_UNASSIGNED = {"", "unassigned", "no project", "a classificar"}
_WORD = re.compile(r"[^\w]+", re.UNICODE)
_AGE = 168 * 60 * 60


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


def suggest(rows: list[dict], folders: list[dict], now: float) -> list[dict]:
    """Suggest a project only from unique, inspectable metadata evidence.

    Folder names are not identities: duplicate names are disambiguated only by
    a matching explicit project path/cwd and profile. Conversation text is
    never inspected or copied into a reason.
    """
    candidates = []
    for folder in folders:
        name = folder.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        candidates.append((folder, name.strip(), _norm(name)))

    results = []
    for index, row in enumerate(rows):
        if str(row.get("project", "")).strip().casefold() not in _UNASSIGNED:
            continue
        if row.get("hidden") or row.get("mirror") or row.get("kind") in ("turn","archive") or row.get("auto") or row.get("conflict") or row.get("ambiguous"):
            continue
        title = _norm(row.get("title"))
        # Exact repository/project path metadata is stronger than a title.
        row_path = row.get("cwd") or row.get("path") or row.get("project_path")
        matched = []
        if isinstance(row_path, str) and row_path.strip():
            normalized_path = row_path.replace("\\", "/").rstrip("/").casefold()
            for folder, name, _ in candidates:
                fpath = folder.get("path")
                if isinstance(fpath, str) and fpath.replace("\\", "/").rstrip("/").casefold() == normalized_path:
                    if _profile(row) and _profile(folder) and _profile(row) != _profile(folder):
                        continue
                    matched.append((folder, name, "Project path matches folder metadata", "high"))
        if not matched and title:
            for folder, name, norm_name in candidates:
                if len(norm_name) < 5 or not re.search(r"(?<!\w)" + re.escape(norm_name) + r"(?!\w)", title):
                    continue
                if _profile(row) and _profile(folder) and _profile(row) != _profile(folder):
                    continue
                matched.append((folder, name, "Project name appears in conversation title", "low"))
        # Resolve only a single distinct folder record; same display names in
        # different profiles or locations remain ambiguous.
        unique = {(f.get("path"), _profile(f), name): (f, name, reason, confidence)
                  for f, name, reason, confidence in matched}
        if len(unique) != 1:
            continue
        _, name, reason, confidence = next(iter(unique.values()))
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
