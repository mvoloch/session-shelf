"""Opt-in connection to local profiles discovered without reading transcripts."""
import json
import os
from pathlib import Path
import tempfile
import time

import connectors
import discovery
import setup_flow
import sources


def _profiles():
    try:
        rows, issues = sources.discover()
    except (OSError, ValueError):
        return {}, 1
    return {
        row['id']: row for row in rows
        if connectors.kind(row) in ('cli', 'desktop', 't3')
    }, len(issues)


def options():
    profiles, issues = _profiles()
    return dict(profiles=[
        {key: row[key] for key in ('id', 'tool', 'profile', 'path')}
        for row in profiles.values()
    ], issues=issues)


def _create(path, value):
    """Publish complete JSON with an atomic create that cannot replace a file."""
    discovery.safe(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    discovery.safe(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w',
                                     encoding='utf-8') as stream:
        pending = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=True)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.link(pending, path)
        finally:
            stream.close()
            pending.unlink()


def save(ids):
    """Authorize the selected local profiles once, leaving existing plans intact."""
    if (type(ids) is not list or not ids or any(type(ident) is not str for ident in ids)
            or len(ids) != len(set(ids))):
        raise ValueError('Select one or more distinct local profiles.')
    root = discovery.STATE
    plan_path = discovery.safe(root / 'plan.json')
    if plan_path.exists():
        raise PermissionError('Manage existing connections in Setup.')
    profiles, _ = _profiles()
    if not set(ids) <= profiles.keys():
        raise PermissionError('Local profiles changed. Refresh and select again.')

    device = discovery.device()
    report_path = root / (device['id'] + '.json')
    report = discovery.validate(dict(
        schema=discovery.SCHEMA, device=device, captured=int(time.time()),
        issues=[], volumes=[], sources=[profiles[key] for key in ids],
    ))
    try:
        _create(report_path, report)
    except FileExistsError:
        report = discovery.validate(discovery.load(report_path))
        saved = {row['id']: row for row in report['sources']}
        if report['device']['id'] != device['id'] or any(
            saved.get(ident) != profiles[ident] for ident in ids
        ):
            raise PermissionError('Refresh the saved local discovery report in Setup.') from None

    preferences = dict(
        projectRoot='', backupDestinations=[], coordinator='local', interval='manual',
        hour=9, retentionDays=7, automation=[], indexText=True,
    )
    plan = dict(
        schema=discovery.SCHEMA, mode='report-only',
        devices={device['id']: dict(captured=report['captured'], volumes=[], sources=sorted(ids))},
        setup=dict(schema=setup_flow.SCHEMA, preferences=preferences),
    )
    try:
        _create(plan_path, plan)
    except FileExistsError:
        raise PermissionError('Manage existing connections in Setup.') from None
