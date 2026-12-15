"""Opt in to a real Codex archive round trip with a synthetic local profile.

Run on Windows with: python -I -B check_codex19.py <absolute path to codex.exe>
"""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4


def run(exe, workspace, env, *args):
    result = subprocess.run(
        [str(exe), *args], cwd=workspace, env=env, stdin=subprocess.DEVNULL,
        capture_output=True, encoding="utf-8", errors="replace", timeout=25,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if sys.stdout is not None:
        print(f"{' '.join(args)}: exit {result.returncode}", flush=True)
        if result.stdout:
            print(result.stdout.strip(), flush=True)
        if result.stderr:
            print(result.stderr.strip(), flush=True)
    return result


def local_environment(home, profile):
    # Inherit only Windows runtime locations. In particular, no auth tokens.
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        location = home / key.lower()
        location.mkdir()
        env[key] = str(location)
    env.update(HOME=str(home), USERPROFILE=str(home), HOMEDRIVE=home.drive,
               HOMEPATH=str(home)[len(home.drive):], CODEX_HOME=str(profile),
               CODEX_SQLITE_HOME=str(profile), HTTP_PROXY="http://127.0.0.1:1",
               HTTPS_PROXY="http://127.0.0.1:1", ALL_PROXY="http://127.0.0.1:1")
    return env


def check_state(profile, ident, expected, other, archived, digest):
    if other.exists() or not expected.is_file():
        raise RuntimeError("The rollout did not move to the expected location.")
    if hashlib.sha256(expected.read_bytes()).hexdigest() != digest:
        raise RuntimeError("The rollout contents changed.")
    uri = (profile / "state_5.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        row = db.execute("SELECT archived, rollout_path FROM threads WHERE id = ?", (ident,)).fetchone()
    if row is None or row[0] != int(archived) or Path(row[1]) != expected:
        raise RuntimeError("The Codex state database did not track the move.")
    if sys.stdout is not None:
        print(f"Verified archived={archived}, rollout location and SHA-256.", flush=True)


def check(exe, home):
    workspace = home / "workspace"
    profile = home / ".codex"
    workspace.mkdir()
    profile.mkdir()
    env = local_environment(home, profile)
    (profile / "config.toml").write_text(
        'cli_auth_credentials_store = "file"\n'
        'mcp_oauth_credentials_store = "file"\n'
        'check_for_update_on_startup = false\n'
        'web_search = "disabled"\n'
        'openai_base_url = "http://127.0.0.1:1/v1"\n'
        'chatgpt_base_url = "http://127.0.0.1:1/backend-api"\n'
        '[analytics]\nenabled = false\n'
        '[otel]\nexporter = "none"\ntrace_exporter = "none"\nmetrics_exporter = "none"\n',
        encoding="utf-8",
    )
    version = run(exe, workspace, env, "--version")
    version.check_returncode()

    ident = str(uuid4())
    timestamp = "2025-02-18T13:10:10.000Z"
    active = profile / "sessions" / "2025" / "02" / "18" / f"rollout-2025-02-18T13-10-10-{ident}.jsonl"
    active.parent.mkdir(parents=True)
    archive = profile / "archived_sessions" / active.name
    # Codex records the canonical Windows path in state_5.sqlite.
    native_cwd = "\\\\?\\" + str(workspace)
    events = [
        {"type": "session_meta", "payload": {
            "id": ident, "timestamp": timestamp, "cwd": native_cwd, "source": "cli",
            "originator": "codex-tui", "cli_version": version.stdout.strip().split()[-1], "model_provider": "openai",
        }},
        {"type": "event_msg", "payload": {
            "type": "user_message", "message": "Synthetic archive compatibility check",
            "images": [], "local_images": [], "text_elements": [],
        }},
    ]
    raw = "".join(json.dumps(dict(event, timestamp=timestamp)) + "\n" for event in events).encode()
    active.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()

    for verb, target, prior, archived in (
        ("archive", archive, active, True), ("unarchive", active, archive, False),
    ):
        run(exe, workspace, env, "--no-daemon", verb, "--strict-config", ident).check_returncode()
        check_state(profile, ident, target, prior, archived, digest)
    if (profile / "auth.json").exists():
        raise RuntimeError("The synthetic Codex profile unexpectedly contains authentication.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, help="Absolute path to the installed native codex.exe")
    args = parser.parse_args()
    if (os.name != "nt" or not args.exe.is_absolute() or not args.exe.is_file()
            or args.exe.name.lower() != "codex.exe"):
        parser.error("Specify an existing native Windows codex.exe by absolute path.")
    with TemporaryDirectory(prefix="shelf-codex19-") as directory:
        check(args.exe, Path(directory))


if __name__ == "__main__":
    main()
