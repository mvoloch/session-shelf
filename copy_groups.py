"""Annotate copies on workspace rows using exact profile and session identities."""

from collections import defaultdict

from connections import UUID


DEFAULT_PROVIDERS = {'Codex': 'codex', 'Claude Code': 'claudeAgent'}


def _link(primary, copy):
    copy['mirror'] = True
    copy['primaryUid'] = primary['uid']
    copy_uids = primary.setdefault('copyUids', [])
    if copy['uid'] not in copy_uids:
        copy_uids.append(copy['uid'])


def annotate(rows, bindings):
    """Add display relationships after the workspace assigns row UIDs."""
    t3_threads = defaultdict(list)
    native_sessions = defaultdict(list)
    same_source = defaultdict(list)
    for row in rows:
        ident = row['id']
        connector = row.get('connector')
        profile = row.get('profile')
        kind = row.get('kind')
        if kind not in ('turn', 'archive'):
            same_source[row['source'], ident, connector, profile].append(row)
        if profile != 'Default':
            continue
        if kind == 't3' and connector == 'T3':
            t3_threads[ident].append(row)
        if connector in DEFAULT_PROVIDERS and row['source'] == f'{connector} · Default':
            native_sessions[ident].append(row)

    for ident, natives in native_sessions.items():
        origins = bindings.get(ident, ())
        if len(natives) != 1 or len(origins) != 1 or not UUID.fullmatch(ident):
            continue
        native, = natives
        (provider, thread_id, strength), = origins
        if strength != 'strong' or provider != DEFAULT_PROVIDERS[native['connector']]:
            continue
        owners = t3_threads[thread_id]
        if len(owners) != 1:
            continue
        owner, = owners
        if owner.get('provider') != provider or any(
            row.get('conflict') or row.get('mirror') for row in (owner, native)
        ):
            continue
        if any(r.get(k) for r in (owner,native) for k in ('hidden','auto','ambiguous')):
            continue
        if (owner.get('archived') and not native.get('archived')) or (
                native.get('star') and not owner.get('star')):
            continue
        _link(owner, native)

    for group in same_source.values():
        if len(group) < 2 or any(row.get('conflict') for row in group):
            continue
        principals = [row for row in group if not row.get('mirror')]
        if len(principals) == 1:
            principal, = principals
            for row in group:
                if row.get('mirror') and 'primaryUid' not in row:
                    _link(principal, row)
