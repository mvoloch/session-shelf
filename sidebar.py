"""Reversible projection of recently active conversations. No provider writes."""
import hashlib
import json
import math
import time

import discovery
import organization


def scope(profiles):
    if not profiles:
        return None
    values=sorted((s['id'],s['tool'],s['profile'],s['path']) for s in profiles)
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def enabled(base, key):
    if not key:
        return False
    path=base/'sidebar-v1.json'
    try:
        return discovery.load(path)==dict(schema=1,scope=key,enabled=True)
    except (ValueError,OSError):
        return False


def save(base,key,value):
    if not key or type(value) is not bool:
        raise ValueError()
    discovery.write(base/'sidebar-v1.json',dict(schema=1,scope=key,enabled=value))


def project(rows, candidates, days, active, now=None):
    now=time.time() if now is None else now
    days=max(7,days)
    eligible=[]
    for r in rows:
        if r['uid'] not in candidates or r.get('connector') not in ('Claude Desktop','T3'):
            continue
        if 'primaryUid' in r or any(r.get(k) for k in ('hidden','shelved','copyUids','scheduled')):
            continue
        times=[organization._timestamp(r.get(k)) for k in ('last_activity','date')]
        if any(not t or not math.isfinite(t) or t<=0 or now-t<=days*86400 for t in times):
            continue
        if organization.archive_candidates([r],now):
            eligible.append(r['uid'])
            if active:
                r.update(shelved=True,quiet=True)
    return dict(days=days,enabled=active,eligible=eligible)


def active_ids(db):
    """Protect direct and provider IDs, including active runs under archived cards."""
    refs=set()
    for tid,native in db.execute("""
      SELECT t.thread_id,json_extract(p.payload_json,'$.nativeThreadRef.nativeId')
      FROM orchestration_v2_projection_threads t
      LEFT JOIN orchestration_v2_projection_provider_threads p USING(thread_id)
      WHERE (t.archived_at IS NULL AND t.deleted_at IS NULL)
      OR EXISTS (SELECT 1 FROM orchestration_v2_projection_runs r
                 WHERE r.thread_id=t.thread_id AND r.completed_at IS NULL)
    """):
        for value in (tid,native):
            if value:
                refs.update((value.lower(),value[-36:].lower()))
    return refs


def summary(path):
    """Show only aggregate outcomes from the managed adapter."""
    pending=set()
    state={}
    try:
        with discovery.safe(path).open(encoding='utf8') as stream:
            for line in stream:
                event=json.loads(line)
                pair=event.get('app'),event.get('id')
                if event.get('action')=='planned':
                    pending.add(pair)
                elif event.get('action')=='archived':
                    pending.discard(pair)
                elif event.get('action')=='summary':
                    stats=event['stats']
                    state=dict(at=float(event['time']),claude=int(stats.get('claude_done',0)),
                               codex=int(stats.get('codex_done',0)),waiting=bool(stats.get('claude_open')),
                               errors=bool(stats.get('metadata_errors')))
    except (OSError,ValueError,TypeError,AttributeError,KeyError):
        return dict(unavailable=True)
    return dict(state,unresolved=len(pending))
