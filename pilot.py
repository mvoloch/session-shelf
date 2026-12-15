"""Run an isolated synthetic Session Shelf workflow pilot.

Usage: python -B pilot.py

All fixtures, labels, care folders and growth folders live under one temporary
directory. The pilot never chooses a real source, launches a native client,
uses the network, or reads existing disk-care data.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from workspace import Workspace, catalog


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_jsonl(path, events):
    path.write_text("".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events),
                    encoding="utf-8")


def run():
    steps = []

    def record(name, action):
        try:
            detail = action()
            steps.append({"step": name, "passed": True, "detail": detail})
        except Exception as exc:
            steps.append({"step": name, "passed": False,
                          "error": type(exc).__name__, "message": str(exc)[:240]})
            return None

    with tempfile.TemporaryDirectory(prefix="session-shelf-pilot-") as temp:
        root = Path(temp).resolve()
        fixtures = root / "fixtures"
        fixtures.mkdir()
        claude = fixtures / "claude.jsonl"
        codex = fixtures / "codex.jsonl"
        archive_catalog = fixtures / "catalog.jsonl"
        old_date = "2010-01-01T00:00:00+00:00"
        hostile = 'Synthetic-project shared topic <img src=x onerror="alert(1)">'
        _write_jsonl(claude, [
            {"type": "user", "sessionId": "11111111-1111-4111-8111-111111111111",
             "cwd": "", "message": {"content": hostile}},
            {"type": "assistant", "sessionId": "11111111-1111-4111-8111-111111111111",
             "message": {"content": "synthetic response"}},
        ])
        _write_jsonl(codex, [
            {"type": "session_meta", "payload": {"id": "22222222-2222-4222-8222-222222222222",
                                                   "cwd": ""}},
            {"type": "response_item", "payload": {"role": "user", "content": hostile}},
        ])
        archive_catalog.write_text(json.dumps({"date": old_date, "source": "Synthetic",
                                               "id": "older-1", "title": "Synthetic-project legacy topic",
                                               "project": "Unassigned", "last": "legacy metadata"}) + "\n",
                                   encoding="utf-8")
        paths = [claude, codex, archive_catalog]
        original_hashes = {str(path): _hash(path) for path in paths}
        extra = catalog(archive_catalog)

        for category in ("Work", "Personal", "Infrastructure", "Lab", "Archive"):
            (root / "projects" / category).mkdir(parents=True)
        project = root / "projects" / "Work" / "synthetic-project"
        project.mkdir()
        (project / "README.md").write_text("Synthetic fixture only\n", encoding="utf-8")

        def new_workspace():
            ws = Workspace()
            ws.base = root / "private-base"
            ws.care = ws.base / "disk-care"
            ws.growth = ws.care / "growth"
            ws.root = root / "projects"
            ws.choose = lambda **kwargs: [claude, codex]
            ws._dispatch("load", {})
            return ws

        service = new_workspace()

        def import_sources():
            state = service._dispatch("import", {"native": True, "folder": False,
                                                   "version": service.version})
            if len(state["rows"]) != 2:
                raise AssertionError("Expected two synthetic native sessions")
            service.input_paths[len(service.records)] = archive_catalog
            service.records.extend(extra)
            return {"sessions": len(state["rows"]), "sources": sorted(r["source"] for r in state["rows"])}

        record("synthetic_sources_imported", import_sources)

        def filter_and_suggest():
            state = service._state()
            hits = service.topics.find(text="shared topic")
            if len(hits) != 2 or {service.rows[i]["source"] for i, _ in hits} != {"Claude", "Codex"}:
                raise AssertionError("Same-title records did not remain distinct by source")
            suggested = [r for r in state["rows"] if r.get("source") in ("Claude", "Codex")
                         and r.get("suggestion") == "synthetic-project"]
            if len(suggested) != 2:
                raise AssertionError("Expected title-based project suggestions")
            return {"matches": len(hits), "suggestions": len(suggested)}

        record("filter_and_project_suggestions", filter_and_suggest)

        def open_read_and_history():
            state = service._state()
            content = service._dispatch("read", {"uid": 0, "version": service.version})
            old = [r for r in service.records if r["id"] == "older-1"]
            if not content or len(old) != 1 or old[0]["date"] != old_date:
                raise AssertionError("Read or older catalog history failed")
            return {"readable": True, "older_history": True}

        record("open_read_and_older_history", open_read_and_history)

        def save_label():
            service._dispatch("edit", {"uid": 0, "field": "star", "value": True,
                                        "version": service.version})
            return {"label": "star", "saved": True}

        record("label_persisted", save_label)

        reopened = new_workspace()

        def reopen_and_check_label():
            state = reopened._dispatch("import", {"native": True, "folder": False,
                                                    "version": reopened.version})
            if not state["rows"][0].get("star"):
                raise AssertionError("Persisted label missing after reopening workspace")
            reopened.input_paths[len(reopened.records)] = archive_catalog
            reopened.records.extend(extra)
            return {"star_after_reopen": True}

        record("reopen_persisted_label", reopen_and_check_label)

        def block_launch():
            result = reopened.call("launch", {"version": reopened.version, "uid": 0})
            if result.get("ok"):
                raise AssertionError("Launch unexpectedly succeeded for untrusted catalog entry")
            return {"launch_blocked": True}

        record("untrusted_launch_blocked", block_launch)

        def check_hashes():
            final = {str(path): _hash(path) for path in paths}
            if final != original_hashes:
                raise AssertionError("A synthetic source or catalog fixture changed")
            return {"fixtures_unchanged": True, "count": len(final)}

        record("fixture_hashes_unchanged", check_hashes)

    return {"ok": all(step["passed"] for step in steps), "steps": steps}


def main():
    try:
        report = run()
    except Exception as exc:
        report = {"ok": False, "steps": [], "error": type(exc).__name__}
    sys.stdout.write(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
