"""Preview explicitly selected Claude Code or Codex JSONL files. No network."""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from shelf import UNKNOWN, fold, select


def preview(path, *, check_origin=False):
    terminal=False
    incompatible=False
    source = ident = cwd = title = ""
    last = ""
    before = path.stat()
    identities = set()
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("type") == "session_meta":
                data = event["payload"]
                terminal=data.get('source')=='cli' and data.get('originator')=='codex-tui'
                source, ident, cwd = "Codex", data["id"], data.get("cwd")
                identities.add((source, ident))
                continue
            elif event.get("type") in ("user", "assistant") and not event.get("isMeta"):
                incompatible |= event.get("entrypoint") not in (None,"cli") or bool(event.get("isSidechain"))
                terminal |= event.get("entrypoint")=="cli" and event["type"]=="user"
                identities.add(("Claude", event["sessionId"]))
                if event["type"] != "user":
                    continue
                if not ident:
                    source, ident, cwd = "Claude", event["sessionId"], event.get("cwd")
                data = event["message"]
            elif event.get("type") == "response_item" and source == "Codex":
                data = event["payload"]
                if data.get("role") != "user":
                    continue
            else:
                continue
            content = data.get("content", "")
            if isinstance(content, list):
                content = " ".join(item.get("text", "") for item in content
                                   if item.get("type") in ("input_text", "text"))
            if content and not content.lstrip().startswith(("<", "# AGENTS.md")):
                last = " ".join(content.split())[:360]
                if not title:
                    title = last[:100]
    after = path.stat()
    if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError("Arquivo em alteração. Tente novamente.")
    if not isinstance(ident,str) or not ident.strip() or not title:
        raise ValueError("Nenhuma mensagem de usuário legível.")
    if len(identities)!=1:
        raise ValueError("Há identificadores de sessões diferentes no mesmo arquivo.")
    expected = re.search(r"(?:^|[-_])([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})$",path.stem,re.I)
    if expected and expected[1].lower()!=ident.lower():
        raise ValueError("O identificador no nome do arquivo diverge da conversa.")
    project = (cwd or "").replace("\\", "/").rstrip("/").split("/")[-1] or UNKNOWN
    date = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
    row=dict(source=source, id=ident, project=project, title=title or ident, date=date, last=last)
    if isinstance(cwd,str) and cwd:row["workspacePath"]=cwd
    if check_origin:row["terminal"]=terminal and not incompatible
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--query", default="")
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    rows = []
    failures = 0
    for path in args.files:
        try:
            if path.suffix != ".jsonl" or not path.is_file() or path.is_symlink():
                raise ValueError()
            row = preview(path)
            if fold(args.query) in fold(" ".join(row.values())):
                rows.append(row)
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            failures += 1
            print("Skipped input", type(exc).__name__, file=sys.stderr)
    rows.sort(key=lambda r: r["date"], reverse=True)
    for row in select(rows, args.latest):
        print(json.dumps(row, ensure_ascii=False))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
