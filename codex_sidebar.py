"""Read-only eligibility checks and verified native Codex sidebar changes."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time
from contextlib import closing

import cli_resume


_ROLLOUT = re.compile(cli_resume._ROLLOUT + "(" + cli_resume._ID + r")\.jsonl")
_TIMES = ("created_at", "updated_at", "recency_at", "updated_at_ms", "recency_at_ms")
_ERRORS = (ValueError, OSError, sqlite3.Error, TypeError, UnicodeError)


def _profile(root, days):
    if type(days) is not int or days < 7:
        raise ValueError("O período mínimo é de sete dias.")
    if os.name != "nt" or root != Path.home() / ".codex" / "sessions":
        raise ValueError("A operação requer o perfil padrão local do Codex no Windows.")
    cli_resume._local(root, directory=True)
    return root.parent


def _pins(profile):
    path = cli_resume._local(profile / ".codex-global-state.json", directory=False)
    data = json.loads(path.read_bytes())
    pins = data.get("pinned-thread-ids") if isinstance(data, dict) else None
    if not isinstance(pins, list) or any(not isinstance(i, str) for i in pins):
        raise ValueError("O estado das sessões fixadas não foi confirmado.")
    return {i.casefold() for i in pins}


def _metadata(profile, archived, ident=None):
    path = cli_resume._local(profile / "state_5.sqlite", directory=False)
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            cli_resume._local(path.with_name(path.name + suffix), directory=False)
        except FileNotFoundError:
            pass
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.row_factory = sqlite3.Row
        created_ms = any(c[1] == "created_at_ms" for c in db.execute("PRAGMA table_info(threads)"))
        columns = ", ".join((*_TIMES, "created_at_ms" if created_ms else "NULL AS created_at_ms"))
        return db.execute(f"""
            SELECT id, title, name, rollout_path, source, cwd, {columns}
            FROM threads
            WHERE archived = ? AND is_pinned = 0 AND thread_section_id IS NULL
              AND attached_thread_parent_id IS NULL AND source IN ('cli', 'vscode', 'exec')
              AND NOT EXISTS (
                SELECT 1 FROM thread_spawn_edges e
                WHERE e.parent_thread_id = threads.id OR e.child_thread_id = threads.id
              )
              AND (? IS NULL OR id = ?)
        """, (int(archived), ident, ident)).fetchall()


def _stat(path):
    info = path.stat()
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def _same_cwd(left, right):
    # Codex can add the Windows extended-length prefix only in its database.
    if not isinstance(left,str) or not isinstance(right,str) or not left:
        return False
    if left == right:
        return True
    short, long = sorted((left,right),key=len)
    if not re.fullmatch(r'[A-Za-z]:\\[^<>:"/|?*\x00-\x1f]+',short):
        return False
    parts=short[3:].split("\\")
    return (long == "\\\\?\\"+short and
            all(part and not part.endswith((" ", ".")) and
                not re.fullmatch(r'(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?',part)
                for part in parts))


def _proof(root, record, archived, cutoff):
    ident = record["id"]
    if not re.fullmatch(cli_resume._ID, ident):
        raise ValueError("Identificador nativo inválido.")
    if any(part.casefold() == "worktrees" for part in Path(record["cwd"]).parts):
        raise ValueError("A sessão está associada a uma cópia de trabalho.")
    path = Path(record["rollout_path"])
    folder = root.parent / "archived_sessions" if archived else root
    relative = path.relative_to(folder)
    match = _ROLLOUT.fullmatch(path.name)
    if (not match or match[1] != ident or len(relative.parts) != (1 if archived else 4) or
            (not archived and tuple(relative.parts[:3]) != tuple(path.name[8:18].split("-")))):
        raise ValueError("O arquivo difere da localização nativa esperada.")
    cli_resume._local(path, directory=False)
    cli_resume._check_unique("Codex", root, path, ident)
    before = _stat(path)
    times = [record[column] for column in (*_TIMES, "created_at_ms")]
    if (any(type(value) not in (int, float) or not math.isfinite(value) or value < 0
            for value in times if value is not None) or not all(times[:2])):
        raise ValueError("O catálogo não confirma as datas da sessão.")
    activity = max(before[-1] / 1e9, *(value or 0 for value in times[:3]),
                   *((value or 0) / 1000 for value in times[3:]))
    if cutoff is not None and activity >= cutoff:
        raise ValueError("A sessão teve atividade recente.")
    digest = hashlib.sha256()
    metadata_count = 0
    with path.open("rb") as stream:
        for line in stream:
            digest.update(line)
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError("Registro de sessão inválido.")
            if item.get("type") != "session_meta":
                continue
            metadata_count += 1
            payload = item.get("payload")
            if (metadata_count != 1 or not isinstance(payload, dict) or payload.get("id") != ident or
                    payload.get("source") != record["source"] or not _same_cwd(payload.get("cwd"),record["cwd"]) or
                    any(payload.get(key) for key in ("parent_thread_id", "parentThreadId", "forked_from_id"))):
                raise ValueError("A origem do histórico diverge do catálogo.")
    if metadata_count != 1 or before != _stat(path):
        raise ValueError("O histórico não pôde ser confirmado.")
    metadata = hashlib.sha256(json.dumps(dict(record), sort_keys=True).encode()).hexdigest()
    return dict(path=relative.as_posix(), stat=before, sha256=digest.hexdigest(), metadata=metadata,
                activity=activity)


def scan(root: Path, days: int, blocked: set[str]) -> list[dict]:
    profile = _profile(root, days)
    pinned = _pins(profile)
    cutoff = time.time() - days * 86400
    rows = []
    for record in _metadata(profile, False):
        if record["id"] in pinned or record["id"] in blocked:
            continue
        try:
            proof = _proof(root, record, False, cutoff)
        except _ERRORS:
            continue
        rows.append(dict(id=record["id"], title=record["name"] or record["title"] or record["id"],
                         activity=proof["activity"], proof=proof))
    return rows


def _selected(root, ident, archived, blocked, cutoff=None):
    if ident in _pins(root.parent) or ident in blocked:
        raise ValueError("A sessão está protegida.")
    records = _metadata(root.parent, archived, ident)
    if len(records) != 1:
        raise ValueError("A sessão mudou de estado ou tem dependências.")
    return _proof(root, records[0], archived, cutoff)


def _closed():
    system = Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"
    cli_resume._local(system.parent, directory=True)
    result = subprocess.run(
        [str(system), "/fo", "csv", "/nh"], capture_output=True, check=False,
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=10,
    )
    rows = list(csv.reader(io.StringIO(result.stdout.decode("mbcs", "replace")), strict=True))
    if (result.returncode or not rows or any(len(r) != 5 or not r[1].isdigit() for r in rows)):
        raise RuntimeError("Não foi possível confirmar que o Codex está fechado.")
    if any(re.match(r"^(codex|openai.?codex|t3)", r[0], re.IGNORECASE) for r in rows):
        raise RuntimeError("Feche o Codex e o T3 antes de alterar o estado.")


def _command(exe, profile, command, arg, timeout):
    env = cli_resume._environment("Codex", profile)
    env["CODEX_SQLITE_HOME"] = str(profile)
    return subprocess.run(
        [str(exe), "--no-daemon", command, arg], executable=str(exe), cwd=exe.parent, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        shell=False, check=False, timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _record(stream, data):
    stream.write(json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def change(root: Path, row: dict, archive: bool, days: int, blocked: set[str], backup: Path) -> None:
    profile = _profile(root, days)
    ident = row.get("id")
    if type(archive) is not bool or not isinstance(ident, str) or not re.fullmatch(cli_resume._ID, ident):
        raise ValueError("Seleção inválida.")
    cli_resume._local(backup.parent, directory=True)
    if backup.suffix != ".json" or backup.is_relative_to(profile):
        raise ValueError("O recibo requer um arquivo JSON dedicado fora do perfil Codex.")

    _closed()
    command = "archive" if archive else "unarchive"
    exe = cli_resume._executable("Codex")
    executable = _stat(exe)
    help_result = _command(exe, profile, command, "--help", 8)
    if (help_result.returncode or f"Usage: codex {command} " not in help_result.stdout or
            "<SESSION>" not in help_result.stdout or "UUID" not in help_result.stdout):
        raise ValueError("O executável não confirmou a operação por identificador.")
    cutoff = time.time() - days * 86400 if archive else None
    original = _selected(root, ident, not archive, blocked, cutoff)
    if archive:
        if original != row.get("proof"):
            raise ValueError("A seleção mudou. Atualize a lista.")
        planned = dict(schema=1, id=ident, before=original)
        with backup.open("x", encoding="utf-8") as stream:
            _record(stream, planned)
    else:
        cli_resume._local(backup, directory=False)
        with backup.open(encoding="utf-8") as stream:
            entries = [json.loads(line) for line in stream]
        if (len(entries) != 2 or not all(isinstance(entry, dict) for entry in entries) or
                entries[0] != dict(schema=1, id=ident, before=row.get("proof")) or
                entries[1] != dict(archived=original) or
                entries[0]["before"]["sha256"] != original["sha256"]):
            raise ValueError("O arquivo arquivado diverge do recibo confirmado.")
        planned = entries[0]

    _closed()
    if (_stat(cli_resume._executable("Codex")) != executable or
            _selected(root, ident, not archive, blocked, cutoff) != original):
        raise ValueError("A seleção mudou antes da operação.")
    _closed()
    if ident in blocked:
        raise ValueError("A sessão está protegida.")
    result = _command(exe, profile, command, ident, 45)
    if result.returncode:
        raise RuntimeError("O Codex não confirmou a operação.")
    current = _selected(root, ident, archive, blocked)
    expected = Path(original["path"]).name if archive else planned["before"]["path"]
    if current["sha256"] != original["sha256"] or current["path"] != expected:
        raise RuntimeError("O estado final do histórico não pôde ser confirmado.")
    cli_resume._local(backup, directory=False)
    with backup.open("a", encoding="utf-8") as stream:
        _record(stream, {"archived" if archive else "restored": current})
