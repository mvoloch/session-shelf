"""One-shot, reviewed native actions. Never accept file paths from the UI."""
from collections import Counter
import sources
import os
from pathlib import Path
import re
import secrets
import time

import claude_sidebar
import codex_sidebar
import cleanup
import connectors
import discovery
import setup_flow
import sidebar
import t3library


def adapter(source):
    if source['status']=='detected':
        if source['tool']=='Claude Desktop' and source['profile'] in ('Enterprise','Desktop'):
            return claude_sidebar
        if source['tool']=='Codex' and source['profile']=='Default':
            return codex_sidebar
    raise ValueError('Unsupported profile')


def context(ids):
    profiles=connectors.trusted(ids)
    for source in profiles:
        adapter(source)
    days=setup_flow.load()['preferences']['retentionDays']
    if type(days) is not int or days<7:
        raise ValueError('Review retention')
    return profiles,days


def protected():
    folder=discovery.safe(Path.home()/'.t3'/'userdata')
    try:
        folder.stat()
    except FileNotFoundError:
        return set()
    with t3library._open(folder) as db:
        return sidebar.active_ids(db)


def claude_allowed(days):
    cards=Counter()
    files=Counter()
    old=set()
    cutoff=time.time()-days*86400
    for src in sources.discover()[0]:
        if src['tool'] not in ('Claude Desktop','Claude Code'):
            continue
        if src['status']!='detected':
            raise PermissionError()
        root=Path(src['path'])
        if src['tool']=='Claude Desktop':
            folder=discovery.safe(root/'claude-code-sessions')
            try:
                folder.stat()
            except FileNotFoundError:
                continue
            for _,data,*_ in claude_sidebar._inventory(folder):
                cards[str(data.get('cliSessionId')).lower()]+=1
        else:
            paths,missed=connectors.candidates(root,False)
            if missed:
                raise PermissionError()
            for path in paths:
                ident=path.stem.lower()
                files[ident]+=1
                info=path.lstat()
                if info.st_nlink==1 and info.st_size and 0<info.st_mtime<cutoff:
                    old.add(ident)
    return {key for key in old if cards[key]==files[key]==1}


class LiveGuard(set):
    def __init__(self,source,days):
        super().__init__()
        self.claude=source['tool']=='Claude Desktop'
        self.days=days

    def __contains__(self, ident):
        return ((self.claude and ident.lower() not in claude_allowed(self.days))
                or ident.lower() in protected())


def names(source):
    return dict(tool=source['tool'],profile=source['profile'])


class Review:
    def __init__(self,base):
        self.base=base/'original-sidebars'
        self.ticket=None

    def latest(self):
        path=discovery.safe(self.base/'latest.json')
        if not path.exists():
            return None
        key=discovery.load(path)
        if not isinstance(key,str) or not re.fullmatch('[0-9a-f]{32}',key):
            raise ValueError()
        return self.base/key

    def options(self):
        sources,allowed=connectors.scope()
        profiles=[]
        if allowed and os.name=='nt':
            for source in sources.values():
                try:
                    adapter(source)
                except ValueError:
                    continue
                profiles.append(dict(names(source),id=source['id'],path=source['path']))
        return dict(profiles=profiles,allowed=allowed,receipt=bool(self.latest()))

    def preview(self,ids,undo=False):
        self.ticket=None
        issues=[]
        items=[]
        batch=None
        if undo:
            batch=self.latest()
            if not batch:
                raise ValueError()
            items=discovery.load(batch/'actions.json')
            if not isinstance(items,list) or len(items)>20:
                raise ValueError()
            if any(x['state'] in ('attempt','uncertain') for x in items):
                issues.append('An earlier action could not be verified. Check the original client before retrying.')
            items=[x for x in items if x['state']=='done']
            ids=list(dict.fromkeys(item['source']['id'] for item in items))
            if not ids:
                return dict(items=[],issues=issues or ['No confirmed changes left to undo.'],undo=True)
        profiles,days=context(ids)
        if not undo:
            blocked=protected()
            for source in profiles:
                try:
                    rows=adapter(source).scan(Path(source['path']),days,blocked)
                    if source['tool']=='Claude Desktop':
                        allowed=claude_allowed(days)
                        rows=[r for r in rows if r['id'].lower() in allowed]
                    for row in rows:
                        if row['id'].lower() not in blocked:
                            items.append(dict(source=source,row=row))
                except Exception:
                    issues.append(source['tool']+' · '+source['profile']+' could not be checked. Verify the app version, profile and installation.')
            counts=Counter(x['row']['id'].lower() for x in items)
            items=[x for x in items if counts[x['row']['id'].lower()]==1]
            items.sort(key=lambda x:x['row']['activity'])
            if len(items)>200:
                issues.append('Showing the 200 oldest eligible cards. Review again for more.')
                items=items[:200]
        if any(item['source'] not in profiles for item in items):
            raise PermissionError()
        token=secrets.token_hex(24)
        self.ticket=(token,time.monotonic()+180,ids,profiles,days,items,batch)
        return dict(token=token,days=days,issues=issues,undo=undo,items=[
            dict(names(x['source']),title=str(x['row']['title'])[:220],activity=x['row']['activity'],
                 ident=x['row']['id']) for x in items])

    def apply(self,token,indices,undo):
        ticket,self.ticket=self.ticket,None
        if not ticket or ticket[0]!=token or ticket[1]<time.monotonic():
            raise PermissionError()
        _,expires,ids,profiles,days,items,batch=ticket
        if (type(undo) is not bool or undo!=(batch is not None) or type(indices) is not list
            or not 1<=len(indices)<=20 or any(type(i) is not int or not 0<=i<len(items) for i in indices)
            or len(set(indices))!=len(indices)):
            raise ValueError()
        selected=[items[i] for i in indices]
        with cleanup.lock(self.base):
            if context(ids)!=(profiles,days):
                raise PermissionError()
            if undo:
                if self.latest()!=batch:
                    raise ValueError()
                log=discovery.load(batch/'actions.json')
                if any(x not in log for x in selected):
                    raise ValueError()
                selected=[log[log.index(x)] for x in selected]
            else:
                batch=self.base/secrets.token_hex(16)
                batch.mkdir(mode=0o700)
                log=[dict(x,state='waiting',slot=i) for i,x in enumerate(selected)]
                selected=log
            done=0
            reason=''
            for x in selected:
                if time.monotonic()>expires:
                    reason='Review expired. Start again.'
                    break
                source=x['source']
                index=x['slot']
                if type(index) is not int or index!=log.index(x):
                    raise ValueError()
                backup=discovery.safe(batch/('backup-'+str(index)+'.json'))
                x['state']='attempt'
                discovery.write(batch/'actions.json',log)
                try:
                    guard=LiveGuard(source,days)
                    if x['row']['id'].lower() in guard:
                        raise PermissionError()
                    adapter(source).change(Path(source['path']),x['row'],not undo,days,guard,backup)
                except Exception:
                    x['state']='done' if undo else 'uncertain'
                    reason='Stopped at an unconfirmed action. Close the original app, check its sidebar and review again.'
                    discovery.write(batch/'actions.json',log)
                    break
                x['state']='restored' if undo else 'done'
                done+=1
                discovery.write(batch/'actions.json',log)
                if not undo and done==1:
                    discovery.write(self.base/'latest.json',batch.name)
            return dict(done=done,requested=len(selected),reason=reason,undo=undo)
