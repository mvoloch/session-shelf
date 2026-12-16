"""Opt-in daily care on open or via Task Scheduler. No resident service or native app edits."""
from datetime import date
from pathlib import Path
import uuid

import background
import scheduler
import cleanup
import maintenance
import operations
import sidebar


def scope(w):
    if w.private:
        return 'managed'
    if w.library and w.library.profiles:
        return sidebar.scope(w.library.profiles)


def groups(w):
    if w.private or (w.care/'retention.json').exists():
        return []
    protected = cleanup.read_json(w.care/'protected.json', [])
    if type(protected) is not list or any(type(k) is not str for k in protected):
        return []
    return [k for k, (root, kind, days) in cleanup.RULES.items()
            if kind in ('cache', 'log', 'codex', 'compile') and days >= 7 and k not in protected
            and (Path.home()/root).is_dir()]


def read(w):
    return cleanup.read_json(w.base/'daily-care'/'plan.json', {})


def candidates(w, days):
    if not scope(w) or (w.library and w.library.issues):
        return []
    rows = [r for r in w.rows if not r.get('parent') and not r.get('imported')]
    if w.private:
        rows = [dict(r, connector='Claude Desktop') for r in rows
                if r.get('native') and r.get('source','').startswith('Claude ')]
    return sidebar.project(rows, w.ledger.archive, days, False)['eligible'][:50]


def status(w):
    try:
        p = read(w)
        key = scope(w)
        cutoff = date.today().toordinal()-6
        week = [v for v in p.get('history', []) if cutoff <= v['day'] <= cutoff+6]
        totals = {k:sum(v.get(k,0) for v in week) for k in ('chats','files','raw','packed')}
        return dict(revision=p.get('revision'), chats=bool(p.get('scope')),
                    hour=p.get('hour'), other=bool(p.get('owner') and p['owner']!=scheduler.care_id()),
                    temporary=bool(w.library and w.library.temporary is not None),
                    alert=p.get('alert'), week=totals,
                    available=bool(key), matches=bool(key and key == p.get('scope')),
                    group=p.get('group'), last=p.get('last'), groups=groups(w),
                    days=p.get('days'), paused=bool(p and operations.Jobs().settings()['paused']))
    except Exception:
        return dict(error=True)


def process(w, state, request=None, *, worker=None):
    if w.tour:
        raise PermissionError()
    folder = w.base/'daily-care'
    path = folder/'plan.json'
    if request is None and not path.exists():
        return state
    with cleanup.lock(folder):
        p = read(w)
        if worker is not None:
            if (worker != p.get('revision') or not background.due(p, background.datetime.now())
                    or (p.get('scope') and p.get('chatDay','') < date.today().isoformat()
                        and scope(w) != p['scope'])):
                return state
        elif request is None and p.get('owner'):
            return state
        if request is not None:
            old = p
            if request['revision'] != p.get('revision'):
                raise ValueError('Refresh before changing daily care')
            if request['mode'] == 'off':
                p = dict(last=p.get('last'))
            elif request['mode'] == 'save':
                key = scope(w) if request['chats'] is True else None
                group = request['group']
                if (type(request['chats']) is not bool or (request['chats'] and not key)
                        or (group is not None and group not in groups(w)) or not (key or group)):
                    raise ValueError('Choose a supported routine')
                p = dict(scope=key, group=group, rule=list(cleanup.RULES[group]) if group else None,
                         days=state['dailyDays'], last=p.get('last'))
            else:
                raise ValueError()
            p['history'] = old.get('history', [])
            created = background.configure(w, old, p, request)
            p['revision'] = uuid.uuid4().hex
            if p.get('owner'):
                for part in ('chatDay','fileDay'):
                    if part in old:
                        p[part] = old[part]
            try:
                cleanup.write_json(path, p)
            except Exception:
                if created:
                    scheduler.manage('remove', care=True, apply=True)
                raise
            if p.get('owner'):
                state['daily'] = status(w)
                return state
        today = date.today().isoformat()
        chats = bool(p.get('scope') and p['scope'] == scope(w) and p.get('chatDay','') < today)
        files = bool(p.get('group') and p.get('fileDay','') < today)
        if not (chats or files) or operations.Jobs().settings()['paused']:
            state['daily'] = status(w)
            return state
        last = p.get('last') or {}
        if last.get('date') != today or request is not None:
            last = dict(date=today)
        p.pop('alert', None)
        entry = dict(day=date.today().toordinal())
        p['history'] = [v for v in p.get('history',[]) if v['day']>=entry['day']-6][-179:] + [entry]
        p.update(last=last, revision=uuid.uuid4().hex)
        # Claim before any change. Do not repeat interrupted runs.
        if chats:
            p['chatDay'] = today
            last['chats'] = 'Interrupted'
        if files:
            p['fileDay'] = today
            last['files'] = 'Interrupted'
        cleanup.write_json(path, p)
        if chats:
            try:
                ids = candidates(w, state['dailyDays'])
                if state['dailyDays'] < p['days'] or (w.library and w.library.issues):
                    last['chats'] = 'Review settings'
                elif ids:
                    state = operations.dispatch(w, 'batch', dict(mode='shelve', ids=ids, dailyScope=p['scope'], days=p['days']))
                    entry['chats'] = last['chats'] = len(ids)
                    last['batch'] = state['batch']['undo']
                else:
                    last['chats'] = 0
            except Exception:
                last['chats'] = 'Check conversations'
                state = w._state()
            cleanup.write_json(path, p)
        if files:
            try:
                last['files'] = quarantine(w, p, entry)
            except Exception:
                last['files'] = 'Check quarantine'
            cleanup.write_json(path, p)
        state['daily'] = status(w)
        return state


def quarantine(w, plan, entry):
    group = plan['group']
    if group not in groups(w) or plan['rule'] != list(cleanup.RULES[group]):
        return 'Protected or unavailable'
    home = Path.home()
    with operations.Jobs().record('Daily quarantine') as event:
        review = maintenance.preview(home, w.care, group, daily=True)
        if not review['files']:
            return 0
        if operations.Jobs().settings()['paused'] or group not in groups(w):
            event['skipped'] = True
            return 'Paused or protected'
        result = maintenance.apply(home, w.care, group, review['token'], daily=True)['stats']
        entry.update(files=result['count'], raw=result['removed'], packed=result['packed'])
        event.update(count=result['count'], partial=bool(result['skipped'] or result['errors']))
        if event['partial']:
            return str(result['count']) + ' moved, check quarantine'
        return result['count']
