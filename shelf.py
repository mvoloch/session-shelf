"""Read-only session organizer. Input must be in newest-first order for select()."""
import argparse
import json
import re
import unicodedata
from pathlib import Path

UNKNOWN = "A classificar"


def fold(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.casefold())
                   if not unicodedata.combining(c))


def identity(source, ident):
    """Only collapse a known T3 import when both provider and UUID agree."""
    match = re.fullmatch(r"import:(codex|claudeAgent(?:_[\w-]+)?):([a-fA-F0-9-]{36})", ident)
    if source == "T3" and match:
        source = "Codex" if match[1] == "codex" else "Claude"
        ident = match[2]
    return source + "/" + ident


def select(records, newest=False):
    seen = set()
    projects = set()
    for row in records:
        key = identity(row["source"], row["id"])
        project = fold(row.get("project") or UNKNOWN)
        if key in seen or (newest and project in projects):
            continue
        seen.add(key)
        projects.add(project)
        yield row


def main():
    parser = argparse.ArgumentParser(description="Search a local JSONL session catalog")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    with args.catalog.open(encoding="utf-8-sig") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    rows.sort(key=lambda row: row["date"], reverse=True)
    terms = fold(args.query).split()
    matches = (row for row in rows if all(term in fold(" ".join(
        row.get(k, "") for k in ("title", "source", "id", "date", "project")
    )) for term in terms))
    for row in select(matches, args.latest):
        print(json.dumps({k: row.get(k, "") for k in
                          ("project", "date", "title", "source", "id")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
