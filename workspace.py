"""Local desktop service. No arbitrary paths or shell commands from the renderer."""
import json
import setup_ui
import setup_flow
import batches
import operations
import daily
import os
import shutil
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
import cleanup
import connections
import connectors
import copy_groups
import sidebar
import originals
import handoff
import organization
import discovery
import sqlite3
import hashlib
import growth
import native
import projects
import timeline
import review
from vault import Vault

HERE=Path(__file__).resolve().parent
CATEGORIES=('Work','Personal','Infrastructure','Lab','Archive')


def fold_title(value):
    import re
    return re.sub(r'[\W_]+',' ',value.casefold()).strip()


def catalog(path):
    rows=[]
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            if not line.strip():continue
            x=json.loads(line)
            if not isinstance(x,dict) or not all(isinstance(x.get(k),str) for k in ('date','source','id','title','project')):
                raise ValueError('Invalid catalog')
            r={k:x[k] for k in ('date','source','id','title','project')}
            for k in ('parent','last'):
                if isinstance(x.get(k),str):r[k]=x[k]
            if isinstance(x.get('last_activity'),str):r['last_activity']=x['last_activity']
            if x.get('running') is True:r['pending']=True
            for k in ('pinned','pending','dependent','star'):
                if x.get(k) is True:r[k]=True
            r['archived']=x.get('archived') is True
            rows.append(r)
    if not rows:raise ValueError('Empty catalog')
    return rows


def examples():
    rows=[]
    for i,(project,source,title,last,days) in enumerate([
        ('Atlas','Claude','Plan the release checklist','Check the rollout plan and owner for each item.',0),
        ('Studio','Codex','Improve the search results layout','Test the compact layout with a keyboard.',0),
        ('Atlas','T3','Review the release checklist','Which items are still open for release?',1),
        ('Field notes','Gemini','Compare interview themes','Group the findings by audience.',1),
        ('Studio','Claude','Audit keyboard navigation','Check focus order in the new search results.',2),
        ('Garden','Codex','Plan drip irrigation','Estimate the cost of a timer.',3),
        ('Field notes','T3','Prepare the interview guide','Keep the questions open-ended.',4),
        ('Atlas','Claude','Prepare the release notes','Summarize the release checklist.',5),
        ('Garden','Gemini','Spring planting calendar','Choose the planting dates.',6),
        ('Studio','Codex','Search results layout research','List recurring navigation patterns.',9)]):
        rows.append(dict(project=project,source=source,title=title,last=last,id=f'example-{i}',
                         date=(datetime.now().astimezone()-timedelta(days=days,minutes=12+i*17)).isoformat()))
    rows[0]['parent']='example-7'
    return rows


def disk_info(folder):
    usage=shutil.disk_usage(Path.home())
    info=dict(free=usage.free,total=usage.total,changes=[],errors=0,measures=0)
    snapshots=[]
    for p in sorted(folder.glob('sample-??.json.gz'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:s=growth.load(p)
        except (ValueError,OSError,KeyError,EOFError):
            info['errors']+=1
            continue
        if snapshots and snapshots[0]['scope']!=s['scope']:continue
        snapshots.append(s)
        if len(snapshots)==2:break
    info['measures']=len(snapshots)
    if snapshots:
        info['end']=snapshots[0]['end']
        info['errors']+=sum(s['stats'].get(k,0) for s in snapshots for k in ('errors','unavailable'))
    if len(snapshots)==2:
        new,old=snapshots
        info.update(start=old['end'],delta=new['last']-old['last'])
        for key in ('groups','files'):
            info[key]=[list(x[:4]) for x in growth.compare(old,new,key)]
    return info


class Workspace:
    def __init__(self,private=None):
        self.tour=False
        self.private=private
        self.base=private.base if private else Path.home()/'.session-shelf'
        self.care=self.base/'disk-care'
        self.growth=self.care/'growth' if private else self.base/'growth'
        self.root=None
        self.checked_root=False
        self.records=examples() if not private else []
        self.demo=not private
        self.version=''
        self.lock=threading.Lock()
        self.vault=None
        self.library=None
        self.limit=50
        self.review_originals=originals.Review(self.base)
        self.sources={}
        self.notice=''
        self.review=None

    def labels(self, rows, paths, edit=None):
        path=self.base/'labels.sqlite'
        cleanup.check(path)
        if not edit and not path.exists():return
        self.base.mkdir(parents=True,exist_ok=True)
        def identity(i):
            return hashlib.sha256(json.dumps([str(paths[i]),rows[i]['source'],rows[i]['id']]).encode()).hexdigest()
        db=sqlite3.connect(path)
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS labels(id TEXT,field TEXT,value TEXT,PRIMARY KEY(id,field))")
                if edit:
                    i,key,val=edit
                    db.execute("INSERT OR REPLACE INTO labels VALUES(?,?,?)",(identity(i),key,json.dumps(val)))
                else:
                    for i,row in enumerate(rows):
                        for key,val in db.execute("SELECT field,value FROM labels WHERE id=?",(identity(i),)):
                            if key in ('project','title','star','hidden'):row[key]=json.loads(val)
                            if key=='project':row['manualProject']=True
        finally:db.close()

    def choose(self,folder=False,multiple=False,filters=()):
        import webview
        result=webview.windows[0].create_file_dialog(
            webview.FileDialog.FOLDER if folder else webview.FileDialog.OPEN,
            allow_multiple=multiple,file_types=filters)
        if not result:return []
        paths=[Path(p) for p in result]
        for p in paths:cleanup.check(p)
        return paths

    def _state(self):
        self.review_originals.ticket=None
        if not self.private and not self.tour and not self.checked_root:
            self.checked_root=True
            saved=setup_ui.preferences().get('projectRoot')
            if saved and not self.root:
                try:
                    root=setup_flow._directory(saved)
                    if root!=Path(root.anchor) and root!=Path.home() and all(
                            projects.plain(root/name) for name in projects.CATEGORIES):
                        self.root=root
                except (ValueError,OSError):
                    pass
        if self.private:
            rows=self.private.records()
            dirs=self.private.projects()
        else:
            rows=[dict(r) for r in self.records]
            dirs=projects.inspect(self.root,[])['projects'] if self.root else []
        self.version=uuid.uuid4().hex
        connections.classify(rows)
        for i,r in enumerate(rows):
            r['uid']=i
            if r.get('providerStar'):r['pinned']=True
        copy_groups.annotate(rows,self.library.bindings if self.library else {})
        # File readers use the final cwd component as a fallback label. A
        # nested directory is not necessarily the name of its repository.
        for r in rows:
            if r.get('workspacePath') and not r.get('manualProject'):
                r['derivedFolder']=True
        inferred=[dict(r,project='Unassigned') for r in rows if r.get('workspacePath')
                  and not r.get('manualProject') and r['project']!='Unassigned']
        for offer in organization.suggest(inferred,dirs,time.time()):
            row=rows[offer['uid']]
            if offer['confidence']=='high' and offer['project']!=row['project']:
                row['folderLabel']=row['project']
                row['project']='Unassigned'
        if not self.demo or not hasattr(self,'ledger') or not self.ledger.demo:
            self.ledger=batches.Ledger(self.base,self.demo)
        profiles=['local']*len(rows) if self.private or self.demo else getattr(self,'input_paths',['import']*len(rows))
        self.ledger.overlay(rows,profiles)
        settings={} if self.tour else setup_ui.preferences()
        batch=self.ledger.propose(rows,dirs,settings.get('retentionDays',7))
        key=sidebar.scope(self.library.profiles) if self.library else None
        policy=sidebar.project(rows,self.ledger.archive,settings.get('retentionDays',7),
                               sidebar.enabled(self.base,key))
        policy['available']=bool(key and any(s['tool'] in ('Claude Desktop','T3') for s in self.library.profiles))
        if self.private:
            policy['managed']=sidebar.summary(self.care/'sidebar.jsonl')
        self.rows=rows
        self.dirs=dirs
        self.topics=timeline.Timeline(rows)
        result=[]
        for i,r in enumerate(rows):
            t=self.topics.times[i]
            r.pop("workspacePath",None)
            result.append(dict(r,uid=i,time=t or 0,last=str(r.get('last') or '')[:360]))
        expiry=not self.tour and cleanup.read_json(self.care/'retention.json',{}).get('expire_after_days')==7
        response=dict(sidebar=policy,connected=bool(self.library),destinations=settings.get('backupDestinations',[]),needsSetup=not self.tour and not self.private and not (discovery.STATE/'plan.json').exists(),tour=self.tour,batch=batch,expiry=expiry,rules=list(cleanup.RULES),cleanable={k:v[2] for k,v in cleanup.RULES.items() if not v[1].endswith("_once")},rows=result,version=self.version,folders=dirs,projectReady=bool(self.private or self.root),private=bool(self.private),
                      demo=self.demo,notice=self.private.notice if self.private else self.notice,
                      disk=None if self.tour else disk_info(self.growth),topics=self.topics.suggestions())
        if self.private:response['archives']=self.private.archives()
        if not self.tour:
            response.update(daily=daily.status(self), dailyDays=max(7, settings.get('retentionDays',7)))
            response['dailyCount'] = len(daily.candidates(self,response['dailyDays']))
        return response

    def _refresh_profiles(self, enable=None):
        ids=[s['id'] for s in self.library.profiles]
        lib=connectors.Library()
        lib.temporary=self.library.temporary
        lib.load(ids,self.limit)
        if not lib.rows:
            raise ValueError('No current data')
        paths=[entry.path for entry in lib.entries]
        for row in lib.rows:row['providerStar']=bool(row.get('star'))
        self.labels(lib.rows,paths)
        if enable is not None:
            sidebar.save(self.base,sidebar.scope(lib.profiles),enable)
        self.library,self.input_paths,self.records=lib,paths,lib.rows
        self.notice=' '.join(lib.issues)
        return self._state()

    def _dispatch(self,action,a):
        if action=='devices':
            return discovery.inventory()
        if action=='discover':
            discovery.save_report(discovery.inspect())
            return discovery.inventory()
        if action=='scope':
            return discovery.configure(a['choices'])
        if action=='load':
            if self.private:self.private.reload()
            if self.library and self.library.profiles:
                return self._refresh_profiles()
            return self._state()
        if a.get('version')!=self.version:raise RuntimeError('stale')
        if action=='space-sample' and not self.tour:
            import space_review
            return space_review.sample()
        if action=='space-scan' and not self.tour:
            import space_review
            chosen=self.choose(True)
            if not chosen:return None
            deep = a.get('deep') is True
            if deep and a.get('compare'):raise ValueError()
            result=space_review.scan(chosen[0], a.get('compare') is True,
                                     max_files=2000000 if deep else 200000)
            result['ticket']=uuid.uuid4().hex
            self.space_result=result
            return result
        if action=='space-show' and not self.tour:
            import assessment
            result=getattr(self,'space_result',None)
            if not result or a['ticket']!=result['ticket']:
                raise ValueError()
            row,index=a['row'],a['index']
            if any(type(n)!=int or n<0 for n in (row,index)):raise ValueError()
            path=Path(result['items'][row]['paths'][index])
            folder=path.parent
            if not path.is_relative_to(Path(result['root'])):raise ValueError()
            if path==Path(result['root']):folder=path
            info,reason=assessment._root_info(folder,assessment._mounts())
            if reason or not info:raise ValueError()
            os.startfile(str(folder),'explore')
            return True
        if action=='daily-status' and not self.tour:
            import scheduler
            info=scheduler.manage('status',care=True)
            return info['state'] == 'installed' and info.get('enabled',False)
        if action=='daily' and not self.tour:
            return daily.process(self, self._state(), a)
        if action.startswith('setup-'):
            result=setup_ui.dispatch(self,action[6:],a)
            if not self.private and action in ('setup-save','setup-reset'):
                self.review_originals.ticket=None
                self.root=None
                self.checked_root=False
            return result
        if action.startswith('ops-'):return operations.dispatch(self,action[4:],a)
        i=a.get('uid')
        if i is not None and (type(i)!=int or not 0<=i<len(self.rows)):raise ValueError()
        if not self.private and not self.tour:
            if action in ('original-practice','original-codex-test'):
                import lab19
                self.review_originals.ticket=None
                if action=='original-codex-test':
                    return lab19.practice_codex()
                return lab19.practice()
            if action=='original-options':
                return self.review_originals.options()
            if action=='original-preview':
                return self.review_originals.preview(a['ids'],a.get('undo') is True)
            if action=='original-apply':
                return self.review_originals.apply(a['token'],a['indices'],a['undo'])
            if action=='full' and self.library:
                return self.library.search(a['query'])
            if action=='sidebar-set' and self.library and self.library.profiles:
                if type(a['enabled']) is not bool:raise ValueError()
                return self._refresh_profiles(a['enabled'])
            if action=='quick-options' and self.demo:
                import quick22
                result=quick22.options()
                self.quick_list=result['profiles']
                return result
            temporary=None
            if action=='quick-once' and self.demo:
                import quick22
                offered={p['id']:p for p in getattr(self,'quick_list',[])}
                self.quick_list=[]
                ids=a['ids']
                if type(ids)!=list or not ids or any(type(i)!=str for i in ids) or len(set(ids))!=len(ids):
                    raise ValueError()
                fresh,_=quick22._profiles()
                for key in ids:
                    if key not in offered or key not in fresh or any(
                            fresh[key].get(k)!=v for k,v in offered[key].items()):
                        raise PermissionError()
                temporary=[fresh[key] for key in ids]
                a=dict(ids=ids,limit=250)
                action='connector-open'
            if action=='quick-open' and self.demo:
                import quick22
                offered=getattr(self,'quick_list',[])
                self.quick_list=[]
                if not offered or any(p not in offered for p in quick22.options()['profiles'] if p['id'] in a['ids']):
                    raise PermissionError()
                if not set(a['ids']).issubset({p['id'] for p in offered}):
                    raise PermissionError()
                quick22.save(a['ids'])
                a=dict(ids=a['ids'],limit=250)
                action='connector-open'
            if action=='connector-list':
                return connectors.available()
            if action in ('connector-open','connector-export'):
                lib=connectors.Library()
                if action=='connector-open':
                    lib.temporary=temporary
                    lib.load(a['ids'],a['limit'])
                else:
                    paths=self.choose(filters=('ChatGPT export (*.json)',))
                    if not paths:return None
                    lib.export(paths[0])
                if not lib.rows:
                    return dict(empty=True,notice=' '.join(lib.issues))
                paths=[entry.path for entry in lib.entries]
                for row in lib.rows:row['providerStar']=bool(row.get('star'))
                self.labels(lib.rows,paths)
                self.limit=a.get("limit",50)
                self.records,self.input_paths,self.library=lib.rows,paths,lib
                self.sources={};self.demo=False
                self.notice=' '.join(lib.issues)
                return self._state()
            if action=='connector-close':
                self.records=[]
                self.sources={};self.library=None;self.demo=True
                self.input_paths=[];self.notice=''
                return self._state()
            if action in ('connector-preview','launch'):
                if not self.library or i is None:raise PermissionError()
                if action=='connector-preview':return self.library.prepare(i)
                return self.library.launch(i,a['token'])
        if action=='handoff' and not self.tour and i is not None:
            summary,step=a['summary'],a['step']
            if not all(type(x)==str and x.strip() and len(x)<=n for x,n in
                       [(summary,handoff.MAX_SUMMARY),(step,handoff.MAX_NEXT_STEP)]):
                raise ValueError()
            return handoff.draft(self.rows[i] if a.get('labels') is True else {},summary,step)
        if action=='related':
            return [[j,why.replace('Selecionada','Selected').replace('Vínculo registrado','Linked session').replace('Sugestão','Similar')]
                    for j,why in self.topics.find(seed=i,archived=True)]
        if action=='read':
            if self.private:return self.private.read(i)
            if self.library:return self.library.read(i)
            if i not in self.sources:return self.rows[i].get('last','')
            path=self.sources[i]
            cleanup.check(path)
            if native.preview(path)['id']!=self.rows[i]['id']:raise ValueError()
            return path.open(encoding='utf-8-sig').read(120000)
        if action=='edit':
            key=a['field']
            if key not in ('star','hidden','project','title'):raise ValueError()
            val=a['value']
            if key in ('star','hidden'):
                if type(val)!=bool:raise ValueError()
            elif not isinstance(val,str) or not val.strip() or len(val)>180:raise ValueError()
            if self.private:self.private.edit(i,key,val)
            else:
                if not self.demo:self.labels(self.records,self.input_paths,(i,key,val))
                self.records[i][key]=val
                if key=='project':self.records[i]['manualProject']=True
            return self._state()
        if action=='folder':
            d=self.dirs[a['index']]
            path=Path(d['path'])
            if not path.is_dir():raise ValueError()
            os.startfile(str(path))
            return True
        if action=='project':
            if not self.private and not self.root:raise ValueError()
            category=CATEGORIES.index(a['category'])
            if category>=4:raise ValueError()
            if self.private:self.private.create(category,a['name'])
            else:projects.create(self.root,[],CATEGORIES[category],a['name'])
            return self._state()
        if action=='storage':return disk_info(self.growth)
        if action=='checkup' and not self.tour:
            import checkup
            return checkup.inspect(Path.home(), self.care)
        if action=='inspect-quarantine' and not self.tour:
            import maintenance
            box=self.care/'quarantine'
            cleanup.check(box)
            rows={}
            errors=maintenance._held(box,rows)
            return dict(rows=rows,errors=errors)
        if action=='care':
            data=cleanup.read_json(self.care/'history.json',[])
            return data[-1] if data else {}
        if action=='cleanup':
            op=a['op']
            if op not in ('scan','restore','protect','clean'):raise ValueError()
            name=a.get('group')
            if op!='scan' and name not in cleanup.RULES:raise ValueError()
            if op=='clean' and cleanup.RULES[name][1].endswith('_once'):raise ValueError()
            self.care.mkdir(parents=True,exist_ok=True)
            if op=='clean':return operations.quarantine(self,a)
            with cleanup.lock(self.care):
                return cleanup.run(Path.home(),self.care,op,name)
        if action=='review':
            if self.private:
                self.review=json.loads((self.care/'orfaos.json').read_bytes())
            else:
                chosen=self.choose(True,False) if not a.get('report') else self.choose(filters=('Reports (*.json)',))
                if not chosen:return None
                self.review=json.loads(chosen[0].read_bytes()) if a.get('report') else review.scan(chosen[0])
            return self.review
        if self.private:return self.private.action(action,a)
        if action=='import':
            if a.get('folder'):
                if 'source' in a:
                    roots=[Path(x['path']) for x in connectors.trusted([a['source']])
                           if connectors.kind(x)=='cli']
                    if len(roots)!=1:raise ValueError()
                else:roots=self.choose(True)
                if not roots:return None
                root=roots[0]
                if not a['native'] or root==Path.home() or root==Path(root.anchor):raise ValueError()
                cleanup.check(root)
                paths=[]
                def fail_walk(error):
                    raise error
                for parent,dirs,files in os.walk(root,followlinks=False,onerror=fail_walk):
                    dirs[:]=[d for d in dirs if d not in ('.git','node_modules','subagents') and not cleanup.linked((Path(parent)/d).lstat())]
                    for filename in files:
                        if filename.lower().endswith('.jsonl'):
                            path=Path(parent)/filename
                            cleanup.check(path)
                            paths.append(path)
                            if len(paths)>5000:raise ValueError('Choose a smaller folder')
                if not paths:raise FileNotFoundError()
            else:paths=self.choose(multiple=a['native'],filters=('Session files (*.jsonl)',))
            if not paths:return None
            rows=[];mapping={};skipped=0
            if a['native']:
                for p in paths:
                    try:r=native.preview(p)
                    except (OSError,ValueError,KeyError,TypeError,AttributeError):
                        skipped+=1
                        continue
                    mapping[len(rows)]=p
                    rows.append(r)
            else:rows=catalog(paths[0])
            if not rows:raise ValueError()
            self.input_paths=mapping if a['native'] else [paths[0]]*len(rows)
            self.labels(rows,self.input_paths)
            self.library=None;self.records=rows;self.sources=mapping;self.demo=False
            self.notice=f'{skipped} files skipped. Check session IDs and file format.' if skipped else ''
            return self._state()
        if action in ('root','measure'):
            chosen=self.choose(True)
            if not chosen:return None
            path=chosen[0]
            if action=='measure':
                if self.growth.is_relative_to(path):raise ValueError()
                growth.capture(self.growth,[growth.local(path)])
                return disk_info(self.growth)
            for c in CATEGORIES:cleanup.check(path/c)
            for c in CATEGORIES:(path/c).mkdir(exist_ok=True)
            self.root=path
            return self._state()
        if action=='vault':
            exe=self.choose(filters=('Restic executable (*.exe)',))
            if not exe:return None
            if exe[0].suffix.lower()!='.exe':raise ValueError()
            repo=self.choose(True)
            if not repo:return None
            if not a.get('password'):raise ValueError()
            self.vault=Vault(exe[0],repo[0],a['password'])
            if a['save']:
                files=self.choose(filters=('Session files (*.jsonl)',))
                if not files:return None
                self.vault.save(files[0])
            return self.vault.entries()
        if action=='recover' and self.vault:
            paths=self.choose(True)
            if not paths:return None
            return str(self.vault.restore(a['snapshot'],paths[0]))
        raise ValueError()

    def call(self,action,args):
        with self.lock:
            try:
                value=self._dispatch(action,args)
                if not self.tour and action in ('load','connector-open','quick-open','quick-once') and isinstance(value,dict) and 'daily' in value:
                    try:
                        value=daily.process(self,value)
                    except Exception:
                        value=self._state()
                        value['daily']={'error':True}
                return dict(ok=True,value=value)
            except Exception as exc:
                return dict(ok=False,error=type(exc).__name__)
