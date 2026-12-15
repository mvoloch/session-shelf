"""Narrow desktop bridge for guided setup and explicit report scheduling."""
from pathlib import Path

import discovery
import projects
import jobs
import scheduler
import setup_flow
import setup_peer


def known_folders(pref):
    return {pref['projectRoot'], *pref['backupDestinations']} - {''} if pref else set()


def dispatch(workspace, action, args):
    if workspace.tour:
        raise ValueError()
    if action == 'load':
        state = setup_flow.load()
        workspace.setup_paths = known_folders(state['preferences'])
        return state
    if action == 'folder':
        chosen = workspace.choose(True)
        if chosen:
            path = str(setup_flow._directory(str(chosen[0])))
            workspace.setup_paths.add(path)
            return path
        return None
    if action == 'aliases':
        return setup_peer.aliases()
    if action == 'pair':
        return setup_peer.pair(args['alias'])
    if action == 'save':
        pref = args['preferences']
        if not known_folders(pref) <= workspace.setup_paths:
            raise ValueError('Use the folder picker')
        if not args['choices']:
            raise ValueError()
        return setup_flow.save(args['choices'], pref)
    if action == 'reset':
        workspace.setup_paths = set()
        return setup_flow.reset()
    if action == 'projects':
        if workspace.private:
            raise ValueError()
        pref = setup_flow.load()['preferences']
        if not pref or not pref['projectRoot']:
            raise ValueError()
        root = setup_flow._directory(pref['projectRoot'])
        if root == Path(root.anchor) or root == Path.home():
            raise ValueError()
        for name in projects.CATEGORIES:
            child = root / name
            if child.exists() and not projects.plain(child):
                raise ValueError()
        for name in projects.CATEGORIES:
            (root / name).mkdir(exist_ok=True)
        projects.inspect(root, [])
        workspace.root = root
        return workspace._state()
    if action == 'status':
        result = scheduler.manage('status')
        return dict(state=result['state'], enabled=result.get('enabled', False),
                    settings=jobs.Jobs().dashboard()['settings'])
    if action == 'enable':
        hour = args['hour']
        if type(hour) is not int or not 0 <= hour < 24:
            raise ValueError()
        state = setup_flow.load()
        scope = state['inventory']['plan']['devices']
        reports = {r['device']['id']:r for r in state['inventory']['reports']}
        if not scope:
            raise ValueError()
        for ident, selection in scope.items():
            report = reports[ident]
            if (ident != state['inventory']['local'] and ident not in state['paired']
                    or report['captured'] != selection['captured']
                    or not any(s['id'] in selection['sources'] and s['status']=='detected'
                               and s['tool']!='Cloud sync' for s in report['sources'])):
                raise ValueError()
        result = scheduler.manage('install', apply=True)
        if result['state'] != 'installed' or not result.get('enabled'):
            raise RuntimeError()
        jobs.Jobs().set(enabled=True, hour=hour)
        return True
    if action == 'disable':
        jobs.Jobs().set(enabled=False)
        scheduler.manage('remove', apply=True)
        return True
    raise ValueError('Unknown setup command')


def preferences():
    path = discovery.STATE / 'plan.json'
    if not discovery.safe(path).exists():
        return {}
    try:
        setup = discovery.load(path).get('setup')
        if setup and setup['schema'] == setup_flow.SCHEMA:
            return setup_flow._preferences(setup['preferences'])
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    return {}
