"""Runs a disposable archive and undo exercise with synthetic Code cards."""
import claude_sidebar
import check_codex19
import cli_resume
import discovery
from pathlib import Path
from tempfile import TemporaryDirectory

DAYS = 7


def practice_codex():
    try:
        exe=cli_resume._executable("Codex")
    except (ValueError,OSError):
        return dict(status="unavailable")
    try:
        with TemporaryDirectory(prefix="shelf-codex19-") as folder:
            check_codex19.check(exe,discovery.safe(Path(folder).absolute()))
    except Exception:
        return dict(status="failed")
    return dict(status="passed")


def practice() -> dict:
    result = dict(status='failed', eligible=0, protected=0, archived=0, restored=0)
    try:
        with claude_sidebar._practice_sandbox(DAYS) as sandbox:
            profile, backup, blocked, originals, change = sandbox
            eligible, *protected = originals
            rows = claude_sidebar.scan(profile, DAYS, blocked)
            result['eligible'] = len(rows)
            if len(rows) != 1 or rows[0]['proof']['path'] != eligible.name:
                return result
            result['protected'] = len(protected)
            row = rows[0]
            change(row, True)
            archived = originals[eligible].replace(b'"isArchived": false', b'"isArchived": true', 1)
            if (eligible.read_bytes() != archived or backup.read_bytes() != originals[eligible]
                    or any(card.read_bytes() != originals[card] for card in protected)
                    or claude_sidebar.scan(profile, DAYS, blocked)):
                return result
            result['archived'] = 1

            change(row, False)
            restored = claude_sidebar.scan(profile, DAYS, blocked)
            if (any(card.read_bytes() != raw for card, raw in originals.items())
                    or len(restored) != 1 or restored[0]['id'] != row['id']):
                return result
            result['restored'] = 1
        result['status'] = 'passed'
    except PermissionError:
        result['status'] = 'blocked'
    except (OSError, ValueError):
        pass
    return result
