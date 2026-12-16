"""Windows Daily care. Only an explicit user choice registers the task."""
from datetime import datetime
import os
from pathlib import Path
import subprocess

import cleanup
import connectors
import scheduler
import sidebar


def configure(w, old, plan, request):
    hour = request.get('hour') if request['mode'] == 'save' else None
    if hour is None and not old.get('owner'):
        return
    if old.get('owner') and old['owner'] != scheduler.care_id():
        raise ValueError('Turn off the schedule in its original installation.')
    if hour is None:
        scheduler.manage('remove', care=True, apply=True)
        return
    if type(hour) is not int or not 0 <= hour <= 23:
        raise ValueError('Choose a local hour.')
    ids = []
    if plan.get('scope') and not w.private:
        if not w.library or w.library.temporary is not None:
            raise ValueError('Save your profiles first.')
        ids = [s['id'] for s in w.library.profiles]
        if sidebar.scope(connectors.trusted(ids)) != plan['scope']:
            raise ValueError('Check saved profiles.')
    result = scheduler.manage('install', care=True, apply=True)
    if result['state'] != 'installed' or not result.get('enabled'):
        raise RuntimeError('Schedule unavailable')
    plan.update(owner=scheduler.care_id(), hour=hour, ids=ids, limit=w.limit)
    return result.get('changed', False)


def due(plan, now):
    if plan.get('owner') != scheduler.care_id() or now.hour < plan['hour']:
        return False
    today = now.date().isoformat()
    return bool((plan.get('scope') and plan.get('chatDay','') < today) or
                (plan.get('group') and plan.get('fileDay','') < today))


def _run(private=None):
    import daily
    import operations
    from workspace import Workspace
    w = Workspace(private)
    try:
        p = daily.read(w)
        now = datetime.now()
        if not due(p, now) or operations.Jobs().settings()['paused']:
            return 0
        if p.get('scope') and p.get('chatDay','') < now.date().isoformat():
            if private:
                if p['scope'] != 'managed':
                    raise PermissionError()
                private.reload()
                state = w._state()
            else:
                if sidebar.scope(connectors.trusted(p['ids'])) != p['scope']:
                    raise PermissionError()
                state = w._dispatch('connector-open', dict(
                    version=w.version, ids=p['ids'], limit=p['limit']))
            if daily.scope(w) != p['scope'] or not state.get('version'):
                raise PermissionError()
        else:
            state = w._state()
        result = daily.process(w, state, worker=p['revision'])
        last = result['daily'].get('last') or {}
        return 2 if any(isinstance(last.get(k), str) for k in ('files','chats')) else 0
    except Exception:
        # Keep failure details local and free of titles, paths and profile names.
        try:
            folder = w.base/'daily-care'
            with cleanup.lock(folder):
                plan = daily.read(w)
                if plan.get('owner') == scheduler.care_id() and plan['revision'] == p['revision']:
                    plan['alert'] = datetime.now().isoformat(timespec='minutes')
                    cleanup.write_json(folder/'plan.json', plan)
        except Exception:
            pass
        return 2


def notify():
    """Best effort. Windows may suppress banners. Never include profile data."""
    script = """
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$icon = New-Object System.Windows.Forms.NotifyIcon
try {
    $icon.Icon = [System.Drawing.SystemIcons]::Warning
    $icon.Visible = $true
    $icon.ShowBalloonTip(8000, 'Session Shelf', 'Daily care needs attention. Open Home and review Daily care.', [System.Windows.Forms.ToolTipIcon]::Warning)
    Start-Sleep -Seconds 9
} finally { $icon.Dispose() }
"""
    exe = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([str(exe), '-NoProfile','-NonInteractive','-Command',script],
                   creationflags=subprocess.CREATE_NO_WINDOW, timeout=15, capture_output=True)


def run(private=None):
    result = _run(private)
    if result:
        try:
            root = private.base if private else Path.home()/'.session-shelf'
            folder = root/'daily-care'
            with cleanup.lock(folder):
                path = folder/'notification.json'
                today = datetime.now().date().isoformat()
                if cleanup.read_json(path, {}) == {'day':today}:
                    return result
                cleanup.write_json(path, {'day':today})
            notify()
        except Exception:
            pass
    return result
