"""Local job journal and daily report-only coordinator. No automatic cleanup."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import time
import uuid

import discovery
import survey

ROOT = discovery.STATE.parent / 'operations'


class Jobs:
    def __init__(self, root=ROOT):
        self.root = root

    @contextmanager
    def db(self):
        file = discovery.safe(self.root/'jobs.sqlite')
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        db=sqlite3.connect(discovery.safe(file),timeout=5)
        try:
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT,started REAL,ended REAL,state TEXT,detail TEXT)')
                db.execute('CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY,value TEXT)')
                yield db
        finally:
            db.close()

    def settings(self):
        with self.db() as db:
            return {**dict(enabled=False,hour=9,paused=False,peers={}),
                    **{k:json.loads(v) for k,v in db.execute('SELECT name,value FROM settings')}}

    def set(self, **values):
        if set(values)-{'enabled','hour','paused','peers'}:raise ValueError()
        if 'hour' in values and (type(values['hour'])!=int or not 0<=values['hour']<=23):
            raise ValueError('Invalid hour')
        if any(type(values[k])!=bool for k in ('enabled','paused') if k in values):raise ValueError()
        with self.db() as db:
            for k,v in values.items():
                db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,json.dumps(v)))

    def register(self,alias):
        state=self.settings()
        report=discovery.remote(alias)
        ident=report['device']['id']
        if ident==discovery.device()['id']:raise ValueError('This is the local host')
        discovery.save_report(report)
        peers={key:value for key,value in state['peers'].items() if value!=alias}
        peers[ident]=alias
        self.set(peers=peers)
        return ident

    def history(self):
        with self.db() as db:
            rows=db.execute('SELECT kind,started,ended,state,detail FROM jobs ORDER BY started DESC LIMIT 100').fetchall()
        return [dict(kind=k,started=t,ended=e,status=s,detail=json.loads(data)) for k,t,e,s,data in rows]

    @contextmanager
    def record(self,kind):
        ticket=uuid.uuid4().hex
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            now=time.time()
            db.execute("UPDATE jobs SET state='interrupted',ended=? WHERE state='running' AND started<?",(now,now-86400))
            if db.execute("SELECT 1 FROM jobs WHERE state='running' AND kind=?",(kind,)).fetchone():
                raise RuntimeError('Another job is in progress')
            db.execute('INSERT INTO jobs VALUES(?,?,?,NULL,?,?)',(ticket,kind,now,'running','{}'))
        detail={}
        try:
            yield detail
            status='skipped' if detail.get('skipped') is True else 'partial' if detail.get('partial') else 'success'
        except BaseException as exc:
            detail['error']=type(exc).__name__
            status='failed'
            raise
        finally:
            with self.db() as db:
                db.execute('UPDATE jobs SET state=?,ended=?,detail=? WHERE id=?',
                           (status,time.time(),json.dumps(detail),ticket))

    def dashboard(self):
        settings=self.settings()
        peers=settings.pop('peers')
        return dict(settings=settings,peers=list(peers),events=self.history())

    def run(self,manual=False):
        cfg=self.settings()
        now=datetime.now().astimezone()
        if cfg['paused']:return 'paused'
        if not manual and (not cfg['enabled'] or now.hour<cfg['hour']):return 'not due'
        with self.record('Daily assessment' if not manual else 'Manual assessment') as log:
            if not manual:
                with self.db() as db:
                    last=db.execute("SELECT max(started) FROM jobs WHERE kind='Daily assessment' AND (state='success' OR (state='partial' AND json_extract(detail,'$.retry')=0))").fetchone()[0]
                if last and datetime.fromtimestamp(last).date()==now.date():
                    log['skipped']=True
                    return 'already complete'
            state=discovery.inventory()
            plan=state['plan']['devices']
            if not plan:raise ValueError('Save a Discovery plan first')
            log.update(devices=[],retry=False)
            for ident in plan:
                if self.settings()['paused']:
                    log.update(partial=True,retry=True)
                    break
                try:
                    result=survey.run_selected(ident,cfg['peers'].get(ident))
                    log['devices'].append(dict(id=ident,files=result['files'],errors=result['errors'],
                                               skipped=result['skipped'],complete=result['complete']))
                    if result['errors']:log['retry']=True
                    if not result['complete'] or result['errors'] or result.get('limit_reached') or result['unknown']:
                        log['partial']=True
                except Exception as exc:
                    log['partial']=True
                    log['retry']=True
                    log['devices'].append(dict(id=ident,error=type(exc).__name__))
            return 'partial' if log.get('partial') else 'success'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['pair','forget','run','tick','pause','resume','enable','disable','status'])
    parser.add_argument('--peer')
    parser.add_argument('--hour',type=int,default=9)
    args=parser.parse_args()
    jobs=Jobs()
    if args.command in ('pair','forget'):
        if not args.peer:parser.error('Supply a trusted SSH alias')
        if args.command=='pair':jobs.register(args.peer)
        else:jobs.set(peers={k:v for k,v in jobs.settings()['peers'].items() if v!=args.peer})
    elif args.command in ('run','tick'):
        status=jobs.run(manual=args.command=='run')
        print(status)
        if status=='partial':raise SystemExit(2)
    elif args.command in ('pause','resume'):jobs.set(paused=args.command=='pause')
    elif args.command in ('enable','disable'):jobs.set(enabled=args.command=='enable',hour=args.hour)
    else:
        result=jobs.dashboard()
        print(json.dumps(dict(settings=result['settings'],paired=len(result['peers']),
                              events=[(r['kind'],r['started'],r['status']) for r in result['events']])))


if __name__=='__main__':main()
