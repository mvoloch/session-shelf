"""Reversible annotations, never changes the source application."""
from collections import Counter
from contextlib import closing
import hashlib
import json
import sqlite3
import time
import uuid

import discovery
import organization


def key(row, profile):
    return hashlib.sha256(json.dumps([profile,row['source'],row['id']]).encode()).hexdigest()


class Ledger:
    def __init__(self, base, demo=False):
        self.path=base/'batches.sqlite'
        self.demo=demo
        self.transient={}

    def _db(self):
        discovery.safe(self.path)
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        db=sqlite3.connect(self.path)
        db.execute('CREATE TABLE IF NOT EXISTS changes (seq INTEGER PRIMARY KEY,batch TEXT,ident TEXT,project TEXT,stamp TEXT)')
        return db

    def overlay(self,rows,profiles):
        self.keys=[key(row,str(profiles[i])) for i,row in enumerate(rows)]
        counts=Counter(self.keys)
        self.visible={k:i for i,k in enumerate(self.keys) if counts[k]==1}
        self.before={}
        self.undo=None
        if self.demo:
            entries=list(self.transient.values())
        elif discovery.safe(self.path).exists():
            with closing(self._db()) as db:
                entries=list(db.execute('SELECT batch,ident,project,stamp FROM changes ORDER BY seq'))
        else:
            entries=[]
        batches={}
        for batch,ident,project,stamp in entries:
            batches.setdefault(batch,[]).append(ident)
            if ident not in self.visible:continue
            row=rows[self.visible[ident]]
            self.before[ident]=batch
            if project and row['project']=='Unassigned':row['project']=project
            if stamp and stamp==str(row.get('last_activity')) and not any(row.get(k) for k in
                ('live','ambiguous','dependency','hidden','running','star','conflict','pending','pinned','dependent','auto','archived','mirror')):
                row['shelved']=True
        for batch,keys in reversed(list(batches.items())):
            if all(k in self.visible and self.before.get(k)==batch for k in keys):
                self.undo=batch
                break

    def propose(self,rows,dirs,minimum_days=7):
        valid=[r for r in rows if self.keys[r['uid']] in self.visible and
               not any(r.get(k) for k in ('auto','mirror','hidden','shelved','archived','conflict'))
               and r.get('kind') not in ('turn','archive')]
        now=time.time()
        self.offers={r['uid']:r for r in organization.suggest(valid,dirs,now)}
        self.archive=set(organization.archive_candidates(
            [r for r in valid if r.get('last_activity')],now-min(365000, max(0,minimum_days-7))*86400))
        for item in valid:
            if item['uid'] in self.offers:item['suggestion']=self.offers[item['uid']]['project']
            if item['uid'] in self.archive:item['canShelve']=True
        return dict(suggestions=list(self.offers.values()),archive=sorted(self.archive),undo=self.undo)

    def apply(self,action,ids,rows):
        if type(ids)!=list or not 1<=len(ids)<=200 or any(type(i)!=int for i in ids) or len(set(ids))!=len(ids):
            raise ValueError('Choose up to 200 distinct conversations')
        batch=uuid.uuid4().hex
        changes=[]
        for i in ids:
            if action=='assign' and i in self.offers:
                project,stamp=self.offers[i]['project'],None
            elif action=='shelve' and i in self.archive:
                project,stamp=None,str(rows[i]['last_activity'])
            else:raise ValueError('Unavailable choice')
            changes.append((batch,self.keys[i],project,stamp))
        if self.demo:
            self.transient.update({(batch,c[1]):c for c in changes})
            return
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            for _,ident,_,_ in changes:
                prev=db.execute('SELECT batch FROM changes WHERE ident=? ORDER BY seq DESC LIMIT 1',(ident,)).fetchone()
                if (prev and prev[0])!=self.before.get(ident):raise ValueError('Refresh the workspace')
            db.executemany('INSERT INTO changes(batch,ident,project,stamp) VALUES(?,?,?,?)',changes)

    def revert(self,batch):
        if not self.undo or self.undo!=batch:raise ValueError('No matching batch')
        if self.demo:
            self.transient={k:v for k,v in self.transient.items() if k[0]!=batch}
            return
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            conflict=db.execute('''SELECT 1 FROM changes a JOIN changes b
                ON a.ident=b.ident AND b.seq>a.seq WHERE a.batch=? LIMIT 1''',(batch,)).fetchone()
            if conflict:raise ValueError('A later change exists')
            db.execute('DELETE FROM changes WHERE batch=?',(batch,))
