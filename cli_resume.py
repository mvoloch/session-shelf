"""Validate and start an exact native Windows command-line session."""
import ctypes
import json
import ntpath
import os
import re
import stat
import subprocess
from pathlib import Path

_ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
_ROLLOUT = r"rollout-\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-"
_BINDINGS = {"Claude": ("projects", "CLAUDE_CONFIG_DIR"), "Codex": ("sessions", "CODEX_HOME")}


def _reparse(info):
    return (stat.S_ISLNK(info.st_mode) or
            info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _family(tool):
    if tool in ("Claude", "Claude Code"):
        return "Claude"
    if tool == "Codex":
        return tool
    raise ValueError("Esta origem não é uma linha de comando nativa compatível.")


def _local(path, directory):
    path = Path(path)
    if (not path.is_absolute() or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:]) or
            not re.fullmatch(r"[A-Za-z]:", path.drive) or
            ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3):
        raise ValueError("É necessário um caminho absoluto em um disco local.")
    for component in (*reversed(path.parents), path):
        info = component.lstat()
        if _reparse(info):
            raise ValueError("O caminho passa por um redirecionamento do Windows.")
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or (not directory and info.st_nlink != 1):
        raise ValueError("O caminho precisa apontar diretamente ao arquivo ou pasta original.")
    return path


def _profile(family, root):
    folder, variable = _BINDINGS[family]
    home = Path.home()
    configured = os.environ.get(variable)
    parent = root.parent
    default = home / (".claude" if family == "Claude" else ".codex")
    named_claude = (family == "Claude" and parent.parent == home and
                    parent.name.casefold().startswith(".claude-"))
    if (root.name.casefold() != folder or
            not (parent == default or named_claude or (configured and parent == Path(configured)))):
        raise ValueError("A pasta não corresponde a um perfil local da linha de comando.")
    return parent


def _native_cwd(family, path, ident):
    first_cwd = None
    metadata = 0
    before = path.stat()
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("O arquivo não contém um histórico nativo válido.")
            kind = record.get("type")
            if family == "Codex":
                if kind != "session_meta":
                    continue
                data = record.get("payload")
                metadata += 1
                if (metadata != 1 or not isinstance(data, dict) or data.get("id") != ident or
                        data.get("source") != "cli" or data.get("originator") != "codex-tui"):
                    raise ValueError("O histórico não identifica uma sessão do terminal Codex.")
                first_cwd = data.get("cwd")
            else:
                origin = record.get("entrypoint")
                if (origin not in (None, "cli") or record.get("isSidechain") or
                        kind == "session_meta" or record.get("sessionId", ident) != ident):
                    raise ValueError("O histórico não identifica uma sessão do terminal Claude Code.")
                if kind == "user" and origin == "cli" and not record.get("isMeta"):
                    cwd = record.get("cwd")
                    if first_cwd is None:
                        if not isinstance(cwd, str) or not cwd:
                            raise ValueError("A primeira mensagem está sem a pasta de trabalho.")
                        first_cwd = cwd
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("O histórico mudou durante a leitura. Tente novamente.")
    if not isinstance(first_cwd, str) or not first_cwd:
        raise ValueError("O histórico não identifica a pasta de trabalho original.")
    return _local(Path(first_cwd), directory=True)


def _check_unique(family, root, path, ident):
    # Both CLIs resolve a UUID under the profile. Refuse ambiguous matches.
    pending = [(root, 1 if family == "Claude" else 3)]
    if family == "Codex":
        archive = root.parent / "archived_sessions"
        try:
            _local(archive, directory=True)
        except FileNotFoundError:
            pass
        else:
            pending.append((archive, 0))
    suffix = ident + ".jsonl"
    while pending:
        folder, depth = pending.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                if depth:
                    if family == "Codex" and not re.fullmatch(r"\d{4}" if depth == 3 else r"\d{2}", entry.name):
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if _reparse(info):
                        raise ValueError("Há um redirecionamento na árvore pesquisada pela linha de comando.")
                    if stat.S_ISDIR(info.st_mode):
                        pending.append((Path(entry.path), depth - 1))
                elif entry.name.casefold().endswith(suffix) and Path(entry.path) != path:
                    raise ValueError("O identificador aparece em mais de um arquivo deste perfil.")


def _executable(family):
    home = Path.home()
    if family == "Claude":
        candidates = [home / ".local" / "bin" / "claude.exe"]
    else:
        vendor = home / "AppData" / "Roaming" / "npm" / "node_modules" / "@openai" / "codex" / "node_modules" / "@openai"
        candidates = [
            home / ".local" / "bin" / "codex.exe",
            vendor / "codex-win32-x64" / "vendor" / "x86_64-pc-windows-msvc" / "bin" / "codex.exe",
            vendor / "codex-win32-arm64" / "vendor" / "aarch64-pc-windows-msvc" / "bin" / "codex.exe",
        ]
    for path in candidates:
        try:
            return _local(path, directory=False)
        except FileNotFoundError:
            continue
    raise ValueError("O executável nativo não foi encontrado em um local de instalação conhecido.")


def _environment(family, profile):
    env = os.environ.copy()
    for key in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID",
                "CODEX_THREAD_ID", "CODEX_INTERNAL_ORIGINATOR_OVERRIDE", "CODEX_SQLITE_HOME"):
        env.pop(key, None)
    env[_BINDINGS[family][1]] = str(profile)
    return env


def _probe(family, exe, profile):
    flags = ["--help"] if family == "Claude" else ["resume", "--help"]
    try:
        result = subprocess.run(
            [str(exe), *flags], executable=str(exe), cwd=exe.parent,
            env=_environment(family, profile), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=8, shell=False,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("O executável não confirmou o comando de retomada a tempo.") from exc
    signature = "--resume" if family == "Claude" else "codex resume"
    marker = "session ID" if family == "Claude" else "UUID"
    if result.returncode or signature not in result.stdout or marker not in result.stdout:
        raise ValueError("O executável não confirmou suporte à retomada por identificador.")


class _Plan(dict):
    def __init__(self, data, source, executable):
        super().__init__(data)
        self.source = source
        self.executable = executable


def _plan(tool, root, path, ident, *, probe):
    if os.name != "nt":
        raise ValueError("A retomada em uma nova janela de terminal requer Windows.")
    family = _family(tool)
    if not re.fullmatch(_ID, ident):
        raise ValueError("É necessário o identificador nativo completo da conversa.")
    root = _local(root, directory=True)
    config = _profile(family, root)
    path = Path(path)
    relative = path.relative_to(root)
    depths = {"Claude": 2, "Codex": 4}
    prefix = "" if family == "Claude" else _ROLLOUT
    if len(relative.parts) != depths[family] or not re.fullmatch(prefix + ident + r"\.jsonl", path.name):
        raise ValueError("O nome ou a posição do arquivo diverge do histórico nativo.")
    path = _local(path, directory=False)
    cwd = _native_cwd(family, path, ident)
    if family == "Claude":
        cli_project = re.sub(r"[^A-Za-z0-9]", "-", ntpath.normpath(str(cwd)))
        if path.parent.name.casefold() != cli_project.casefold():
            raise ValueError("A pasta da conversa difere da pasta de trabalho registrada.")
    elif not all(re.fullmatch(pattern, part) for pattern, part in
                 zip((r"\d{4}", r"\d{2}", r"\d{2}"), relative.parts[:3])):
        raise ValueError("A estrutura de datas do histórico Codex é inválida.")
    _check_unique(family, root, path, ident)
    exe = _executable(family)
    info = exe.stat()
    if probe:
        _probe(family, exe, config)
    argv = [str(exe), "--resume" if family == "Claude" else "resume", ident]
    return _Plan(dict(exe=str(exe), argv=argv, cwd=str(cwd), config=str(config)),
                 (tool, root, path, ident), (info.st_ino, info.st_size, info.st_mtime_ns))


def plan(tool: str, root: Path, path: Path, ident: str) -> dict:
    """Build a plan only after verifying the source metadata and installed CLI."""
    return _plan(tool, root, path, ident, probe=True)


def launch(plan: dict) -> None:
    """Revalidate the original selection, then open a visible native console."""
    if not isinstance(plan, _Plan):
        raise ValueError("A retomada requer um plano local validado.")
    current = _plan(*plan.source, probe=False)
    if current != plan or current.executable != plan.executable:
        raise ValueError("O plano de retomada mudou. Verifique a seleção novamente.")
    subprocess.Popen(
        current["argv"], executable=current["exe"], cwd=current["cwd"],
        env=_environment(_family(current.source[0]), current["config"]),
        creationflags=subprocess.CREATE_NEW_CONSOLE, shell=False,
    )
