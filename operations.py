"""Commands for the local desktop. Only the native picker supplies paths."""
from pathlib import Path

import shutil
import tempfile
import discovery
import maintenance
import setup_ui
import recovery
import repo_inspect
import survey
from jobs import Jobs


def dispatch(w, action, a):
    jobs = Jobs()
    if action == 'dashboard':
        inventory = discovery.inventory()
        return dict(**jobs.dashboard(), reports=survey.history(),
                    selected=list(inventory['plan']['devices']), local=inventory['local'])
    if action == 'settings':
        jobs.set(paused=a['paused'], enabled=a['enabled'], hour=a['hour'])
        return jobs.dashboard()
    if action == 'forget':
        jobs.set(peers={k:v for k,v in jobs.settings()['peers'].items() if k != a['device']})
        return True
    if action == 'undo':
        w.ledger.revert(a['token'])
        return w._state()
    if jobs.settings()['paused']:
        raise RuntimeError('Paused')
    if action == 'batch':
        ids = a['ids']
        if w.private or (getattr(w,'library',None) and w.library.profiles):
            old = w.ledger
            stamps = [row.get('last_activity') for row in w.rows]
            if w.private:
                w.private.reload()
                w._state()
            else:
                w._refresh_profiles()
            if any(type(i) != int or not 0 <= i < min(len(old.keys), len(w.ledger.keys))
                   or stamps[i]!=w.rows[i].get('last_activity')
                   or old.keys[i] != w.ledger.keys[i] or old.offers.get(i) != w.ledger.offers.get(i)
                   or (i in old.archive) != (i in w.ledger.archive) for i in ids):
                raise ValueError('Refresh the workspace')
        if 'dailyScope' in a:
            import daily
            days = max(7, setup_ui.preferences().get('retentionDays', 7))
            if (days < a['days'] or daily.scope(w) != a['dailyScope'] or jobs.settings()['paused']
                    or not set(ids).issubset(daily.candidates(w, days))):
                raise ValueError('Daily selection changed')
        with jobs.record('Organize in Shelf') as event:
            w.ledger.apply(a['mode'], ids, w.rows)
            event.update(mode=a['mode'], count=len(ids))
        return w._state()
    if action == 'run':
        return jobs.run(manual=True)
    if action == 'local':
        with jobs.record('Selected local drives') as event:
            result = survey.run_selected(discovery.device()['id'], include_volumes=True)
            event.update(files=result['files'], partial=not result['complete'])
            return result
    if action == 'capacity':
        folders = w.choose(True)
        if not folders:
            return
        source = discovery.safe(folders[0])
        report = survey.folder_report(source)
        targets = w.choose(True)
        if not targets:
            return
        return capacity(source, discovery.safe(targets[0]), report)
    if action in ('folder', 'repos'):
        folders = w.choose(True)
        if not folders:
            return
        if action == 'repos':
            return repo_inspect.inspect(folders[0])
        with jobs.record('Inspect folder') as event:
            result = survey.folder_report(folders[0], a.get('compare') is True)
            event.update(files=result['files'], partial=not result['complete'])
            return result
    if action in ('save', 'list', 'restore'):
        exe = w.choose(filters=('Restic executable (*.exe)',))
        target = a.get('destination')
        if target:
            if target not in setup_ui.preferences().get('backupDestinations',[]):
                raise ValueError()
            repo = [setup_ui.setup_flow._directory(target)] if exe else []
        else:
            repo = w.choose(True) if exe else []
        if not repo:
            return
        engine = recovery.open_repository(exe[0], repo[0], a['password'])
        if action == 'list':
            return engine.entries()
        folder = w.choose(True)
        if not folder:
            return
        if action == 'save':
            return recovery.protect(engine, folder[0], jobs)
        return recovery.recover(engine, a['snapshot'], folder[0], jobs)
    raise ValueError('Unknown command')


def quarantine(w, a):
    jobs = Jobs()
    if jobs.settings()['paused']:
        raise RuntimeError('Paused')
    if 'token' not in a:
        return maintenance.preview(Path.home(), w.care, a['group'])
    with jobs.record('Quarantine') as event:
        report = maintenance.apply(Path.home(), w.care, a['group'], a['token'])
        event.update(group=a['group'], delta=report['delta'], **report['stats'])
        event['partial'] = bool(event['errors'] or event['skipped'])
        return report


def capacity(source, target, report):
    if source.is_relative_to(target) or target.is_relative_to(source):
        raise ValueError('Choose separate directories')
    free = shutil.disk_usage(target).free
    scratch = Path(tempfile.gettempdir())
    temporary = shutil.disk_usage(scratch).free
    same = source.stat().st_dev == target.stat().st_dev
    logical = report['logical']
    shared = scratch.stat().st_dev == target.stat().st_dev
    warnings = []
    if same:
        warnings.append('Same filesystem as source. Choose another device for disaster recovery.')
    if not report['complete']:
        warnings.append('Partial scan. The measured files do not establish the required capacity.')
    if free <= logical or temporary <= logical or (shared and free <= 2 * logical):
        warnings.append('Limited headroom for a staged copy, repository and verification. Choose more space.')
    return dict(source=str(source), destination=str(target), logical=logical,
                free=free, temporary=temporary, warnings=warnings)
