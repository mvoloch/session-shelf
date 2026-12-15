"""Map provider records to their owning T3 desktop thread without title matching."""
import os
import re
import sqlite3
from contextlib import closing
from urllib.parse import quote
from collections import Counter, defaultdict

PROFILES = {'codex':'Codex','claudeAgent':'Claude · Ultra',
            'claudeAgent_claude_corp':'Claude · Empresa','antigravity':'Antigravity'}
UUID = re.compile(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}')

def link(env, ident):
    if not UUID.fullmatch(env) or not re.fullmatch(r'[a-zA-Z0-9:_%-]+',ident):
        raise ValueError('Invalid desktop target')
    return 't3code://threads/'+env+'/'+quote(ident,safe='')

def owners(folder):
    env = (folder/'environment-id').read_text().strip()
    refs = defaultdict(set)
    destinations = {}
    with closing(sqlite3.connect((folder/'statev2.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for tid, provider, native, strength, deleted in db.execute("""
            SELECT t.thread_id,p.provider_instance_id,
                   json_extract(p.payload_json,'$.nativeThreadRef.nativeId'),
                   json_extract(p.payload_json,'$.nativeThreadRef.strength'),t.deleted_at
            FROM orchestration_v2_projection_threads t
            LEFT JOIN orchestration_v2_projection_provider_threads p USING(thread_id)
        """):
            if deleted: continue
            try: destinations[tid]=link(env,tid)
            except ValueError: continue
            if provider in PROFILES and strength=='strong' and native:
                refs[PROFILES[provider],native].add(tid)
    return destinations,refs

def owner(refs,source,ident):
    tids=refs.get((source,ident),set())
    direct={t for t in tids if not t.startswith('import:')}
    choices=direct or tids
    return next(iter(choices)) if len(choices)==1 else None

def combine(rows, refs):
    counts=Counter((r['source'],r['id']) for r in rows if r.get('kind') not in ('turn','archive'))
    threads=Counter(r['id'] for r in rows if r.get('kind')=='t3')
    by_id={r['id']:(i,r) for i,r in enumerate(rows) if r.get('kind')=='t3'}
    for i,r in enumerate(rows):
        if r.get('kind') in ('turn','archive','t3') or counts[r['source'],r['id']]!=1:
            continue
        tid=owner(refs,r['source'],r['id'])
        if not tid or tid not in by_id or r.get('conflict'):continue
        j,t=by_id[tid]
        expected='T3 · '+r['source'].removeprefix('Claude · ')
        if t['source']!=expected or threads[tid]!=1 or t.get('mirror') or r.get('mirror'):
            continue
        if i==j or t.get('conflict') or r.get('hidden') or t.get('hidden'):continue
        if tid.startswith('import:') and not t.get('running'):
            t.update(mirror=True,primaryUid=i)
            r.setdefault('copyUids',[]).append(j)
            continue
        r.update(mirror=True,primaryUid=j)
        t.setdefault('copyUids',[]).append(i)
        r['native']=False
        if t['project'] in ('No project','A classificar','Unassigned','') and r['project'] not in ('No project','A classificar',''):
            t['project']=r['project']
        t['star']=t.get('star') or r.get('star')

def classify(rows):
    seen=set()
    for r in sorted(rows,key=lambda x:x.get('date',''),reverse=True):
        key=(r['source'],r['id'])
        if r.get('kind') not in ('turn','archive'):
            if key in seen:r['mirror']=True
            seen.add(key)
        if r.get('project','').casefold() in ('','no project','a classificar','unassigned'):
            r['project']='Unassigned'
        if re.match(r'^(you are the planner for a coding session|you are a code review agent|delegated task node:|predict the next message)',r['title'].strip(),re.I):
            r['auto']=True
        if r['source'].startswith('T3 · ') and r['id'].startswith('thread:delegated-task:'):
            r['auto']=True
