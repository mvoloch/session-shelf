"""Read-only discovery of local directories that may contain session history."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
from functools import lru_cache


# Reparse points, offline files, and recall-on-open/data-access placeholders.
_UNSAFE_WINDOWS_ATTRIBUTES = 0x441400
_REMOTE_LINUX_TYPES = {
    "9p", "afs", "autofs", "ceph", "cifs", "davfs", "glusterfs", "lustre",
    "ncpfs", "nfs", "nfs4", "smb3", "smbfs",
}
_CLOUD_FOLDERS = {"Dropbox", "Google Drive", "iCloudDrive", "Nextcloud", "OneDrive"}


def _is_fixed_windows_drive(anchor):
    # GetDriveTypeW can examine a drive root. Never pass a UNC share.
    if not re.fullmatch(r"[A-Za-z]:\\", anchor):
        return False
    return _windows_kernel().GetDriveTypeW(ctypes.c_wchar_p(anchor)) == 3


@lru_cache(maxsize=1)
def _windows_kernel():
    return ctypes.WinDLL("kernel32", use_last_error=True)


def _windows_attributes(path):
    attributes = _windows_kernel().GetFileAttributesW(ctypes.c_wchar_p(str(path)))
    if attributes == -1:
        code = ctypes.get_last_error()
        if code in (2, 3):
            raise FileNotFoundError(str(path))
        raise ctypes.WinError(code)
    return attributes


def _linux_remote_mounts():
    """Read OS mount metadata so lstat never enters known remote mounts."""
    if not sys.platform.startswith("linux"):
        return set()
    mounts = set()
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as table:
        for line in table:
            before, after = line.split(" - ", 1)
            filesystem = after.split()[0]
            if filesystem in _REMOTE_LINUX_TYPES or filesystem.startswith("fuse"):
                mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), before.split()[4])
                mounts.add(Path(mount))
    return mounts


def _probe(path, remote_mounts):
    """Return (status, reason), with missing optional candidates represented by None."""
    if not path.is_absolute() or ".." in path.parts or "\0" in str(path):
        return "unavailable", "path is not a valid absolute location"
    if os.name == "nt" and not _is_fixed_windows_drive(path.anchor):
        return "unavailable", "path is outside a fixed local drive"
    if remote_mounts is None:
        return "unavailable", "local mount information is unavailable"
    for part in (*reversed(path.parents), path):
        if part in remote_mounts:
            return "unavailable", "path crosses a nonlocal or on-demand mount"
        try:
            if os.name == "nt":
                attributes = _windows_attributes(part)
                if attributes & _UNSAFE_WINDOWS_ATTRIBUTES:
                    return "unavailable", "path is redirected or may require hydration"
                is_directory = bool(attributes & stat.FILE_ATTRIBUTE_DIRECTORY)
            else:
                metadata = part.lstat()
                if stat.S_ISLNK(metadata.st_mode):
                    return "unavailable", "path is redirected or may require hydration"
                is_directory = stat.S_ISDIR(metadata.st_mode)
        except FileNotFoundError:
            return None, None
        except OSError:
            return "unavailable", "directory metadata could not be accessed"
        if not is_directory:
            return "unavailable", "path is not a directory"
    return "detected", None


def discover():
    """Return (source records, issue strings) without opening source files."""
    return _discover(Path.home(), os.environ)


def _discover(home, environ):
    rows = []
    issues = []
    ids = set()
    try:
        remote_mounts = _linux_remote_mounts()
    except (OSError, ValueError, IndexError):
        remote_mounts = None

    machine = socket.gethostname()

    def add(tool, profile, path, capability="inventory"):
        identity = json.dumps([sys.platform, machine, tool, profile, os.path.normcase(str(path))])
        ident = hashlib.sha256(identity.encode()).hexdigest()
        if ident in ids:
            return
        ids.add(ident)
        status, reason = _probe(path, remote_mounts)
        if status:
            rows.append(dict(id=ident, tool=tool, profile=profile, path=str(path),
                             capability=capability, status=status))
        if reason:
            issues.append(f"{tool} ({profile}): {path}: {reason}.")

    claude_profiles = {home / name for name in (".claude", ".claude-enterprise", ".claude-login")}
    cloud_paths = {home / name for name in _CLOUD_FOLDERS}
    home_status, home_issue = _probe(home, remote_mounts)
    if home_status == "detected":
        try:
            with os.scandir(home) as entries:
                for entry in entries:
                    if entry.name.startswith(".claude-") and not entry.is_file(follow_symlinks=False):
                        claude_profiles.add(home / entry.name)
                    if entry.name.startswith(("OneDrive - ", "Dropbox (")):
                        cloud_paths.add(home / entry.name)
        except OSError:
            issues.append("Home directory: could not enumerate additional profiles or cloud folders.")
    elif home_issue:
        issues.append(f"Home directory: {home}: {home_issue}.")

    claude_override = environ.get("CLAUDE_CONFIG_DIR")
    if claude_override:
        claude_profiles.add(Path(claude_override))
    for root in sorted(claude_profiles):
        profile = "Default" if root == home / ".claude" else root.name or "Configured"
        add("Claude Code", profile, root / "projects", "transcripts")
    # Claude Desktop can use an account-specific configuration directory.
    add("Claude Desktop", "Enterprise", home / ".claude-enterprise")

    codex_default = home / ".codex"
    add("Codex", "Default", codex_default / "sessions", "transcripts")
    codex_override = environ.get("CODEX_HOME")
    if codex_override and Path(codex_override) != codex_default:
        add("Codex", "Configured", Path(codex_override) / "sessions", "transcripts")

    roaming = Path(environ.get("APPDATA") or home / "AppData" / "Roaming")
    local = Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    config = Path(environ.get("XDG_CONFIG_HOME") or home / ".config")
    data = Path(environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    desktop_locations = (
        ("Claude Desktop", "Claude"),
        ("T3", "t3code-v2"),
        ("Antigravity", "Antigravity"),
        ("ChatGPT", "ChatGPT"),
        ("Cursor", "Cursor"),
        ("Windsurf", "Windsurf"),
    )
    desktop_base = roaming if os.name == "nt" else config
    for tool, dirname in desktop_locations:
        add(tool, "Desktop", desktop_base / dirname)
    if os.name != "nt":
        for tool, dirname in desktop_locations:
            if dirname.lower() != dirname:
                add(tool, "Desktop", config / dirname.lower())
    else:
        add("Codex", "Desktop", local / "Packages" / "OpenAI.Codex_2p2nqsd0c76g0")
        add("ChatGPT", "Desktop", local / "Packages" / "OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0")

    add("T3", "Default", home / ".t3" / "userdata")
    add("T3", "Desktop", desktop_base / "t3code")
    add("Antigravity", "Default", home / ".gemini" / "antigravity")
    add("Antigravity", "Browser profile", home / ".gemini" / "antigravity-browser-profile")
    add("Gemini CLI", "Default", home / ".gemini")
    add("Cursor", "Default", home / ".cursor")
    add("Windsurf", "Default", home / ".codeium" / "windsurf")
    add("OpenCode", "Default", data / "opencode")
    add("OpenCode", "Configuration", config / "opencode")

    for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if environ.get(key):
            cloud_paths.add(Path(environ[key]))
    if os.name == "nt":
        add("Cloud sync", "iCloud Photos", home / "Pictures" / "iCloud Photos")
    for root in sorted(cloud_paths):
        add("Cloud sync", root.name or "Configured", root)

    return rows, issues
