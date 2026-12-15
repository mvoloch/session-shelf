"""Local, opt-in connections. Renderer requests carry opaque IDs, never commands."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import re
import subprocess
import stat
import sqlite3
from shelf import fold
import time

import chat_export
import cli_resume
import connections
import discovery
import native
import setup_flow
import t3library


def kind(source):
    if source['status'] != 'detected':
        return 'offline'
    tool = source['tool']
    if tool == 'T3' and source['profile']=='Default':
        return 't3'
    if tool=='Claude Desktop':
        return 'desktop'
    if tool in ('Claude Code','Codex') and source['capability']=='transcripts':
        return 'cli'
    return 'inventory'


CAPABILITIES = {
    'cli': 'Search local transcripts · resume eligible terminal sessions',
    'desktop': 'Local Code session cards only · no native resume',
    't3': 'Read local threads · open verified T3 links',
    'offline': 'Unavailable · refresh Setup',
    'inventory': 'Inventory only · no conversation access',
}


def scope():
    state=setup_flow.load()
    inv=state['inventory']
    selection=inv['plan']['devices'].get(inv['local'])
    report=next((r for r in inv['reports'] if r['device']['id']==inv['local']),None)
    if not report or not selection or report['captured']!=selection['captured']:
        return {},False
    return ({s['id']:s for s in report['sources'] if s['id'] in selection['sources']},
            bool((state['preferences'] or {}).get('indexText')))


def available():
    selected,allowed=scope()
    return dict(allowed=allowed,profiles=[
        dict(id=s['id'],tool=s['tool'],profile=s['profile'],path=s['path'],
             capability=CAPABILITIES[kind(s)],enabled=allowed and kind(s) in ('t3','cli','desktop'))
        for s in selected.values()])


def trusted(ids):
    if type(ids)!=list or not ids or any(type(i)!=str for i in ids) or len(ids)!=len(set(ids)):
        raise ValueError()
    selected,allowed=scope()
    if not allowed:
        raise PermissionError()
    fresh={s['id']:s for s in discovery.inspect()['sources']}
    for key in ids:
        if key not in selected or fresh.get(key)!=selected[key] or kind(fresh[key]) not in ('t3','cli','desktop'):
            raise PermissionError()
    return [fresh[key] for key in ids]


def stamp(path):
    info=discovery.safe(path).lstat()
    if not stat.S_ISREG(info.st_mode) or not info.st_ino:
        raise ValueError()
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)


def candidates(folder, desktop):
    root=setup_flow._directory(str(folder))
    todo=[root]
    found=[]
    missed=0
    examined=0
    while todo:
        folder=todo.pop()
        discovery.safe(folder)
        with os.scandir(folder) as entries:
            for entry in entries:
                examined+=1
                if examined>60000:
                    raise ValueError('Source exceeds inventory limit')
                try:
                    path=Path(entry.path)
                    info=entry.stat(follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x441400:
                        missed+=1
                    elif stat.S_ISDIR(info.st_mode):
                        if entry.name not in ('.git','node_modules','subagents'):
                            todo.append(path)
                    elif stat.S_ISREG(info.st_mode) and (path.match('local_*.json') if desktop else path.suffix=='.jsonl'):
                        found.append((info.st_mtime_ns,path))
                except OSError:
                    missed+=1
    found.sort(reverse=True)
    return [p for _,p in found],missed


def desktop_card(path):
    signature = stamp(path)
    if signature[2] > 4_000_000:
        raise ValueError()

    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('Duplicate session card field')
            obj[key] = value
        return obj

    def timestamp(value):
        if type(value) in (int, float) and value > 0:
            try:
                return datetime.fromtimestamp(value / 1000, timezone.utc)
            except (ValueError, OSError, OverflowError):
                return None
        if isinstance(value, str):
            return t3library._activity_date(value)
        return None

    data = json.loads(path.read_bytes(), object_pairs_hook=unique_object)
    if stamp(path) != signature or not isinstance(data, dict):
        raise ValueError()
    ident = data.get('sessionId')
    if ident != path.stem or not connections.UUID.fullmatch(ident.removeprefix('local_')):
        raise ValueError()
    title = data.get('title')
    if not isinstance(title, str) or not title.strip():
        title = 'Untitled Code session'
    date = timestamp(data.get('lastActivityAt'))
    if date is None:
        raise ValueError('Invalid lastActivityAt')

    dates = [date, timestamp((signature[3] + 999_999) // 1_000_000)]
    dates.extend(timestamp(data[key]) for key in ('createdAt', 'updatedAt', 'lastMessageAt', 'lastFocusedAt', 'lastTurnEdgeAt', 'latestUserFrameAt')
                 if data.get(key) is not None)
    evidence = {'ambiguous': True} if None in dates else {'last_activity': max(dates).isoformat()}
    status = data.get('status')
    if status is not None and (not isinstance(status, str) or status.casefold() not in (
            'idle', 'completed', 'done', 'stopped', 'closed', 'ended', 'failed', 'cancelled')):
        evidence['ambiguous'] = True
    return dict(workspacePath=data.get('cwd'), source='Claude Desktop', id=ident, title=title[:300],
                date=date.isoformat(), project=Path(data.get('cwd') or '').name or 'Unassigned',
                archived=bool(data.get('isArchived')), auto=bool(data.get('scheduledTaskId')),
                pinned=bool(data.get('isPinned') or data.get('pinCopyId')), star=bool(data.get('isStarred')),
                running=bool(data.get('isRunning')), live=bool(data.get('isActive')),
                pending=any(data.get(key) for key in ('pendingFirstStart', 'interruptedAwaitingPerson',
                                                      'pendingApprovalCount', 'pendingUserInputCount', 'isStreaming', 'hasPendingApproval')),
                dependent=data.get('prState') not in (None,'CLOSED','MERGED') or 'worktrees' in Path(data.get('cwd') or '').parts or any(data.get(key) for key in ('worktreePath', 'worktreeName', 'parentSessionId',
                                                        'dependencyIds', 'scheduledRunContinued')),
                last='Only the local session card is available.', **evidence)


def protocol():
    if os.name!='nt':
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r't3code\shell\open\command') as key:
            cmd=winreg.QueryValueEx(key,'')[0]
        match=re.fullmatch(r'"([^"]+)" "%1"',cmd)
        if not match:
            return False
        exe=Path(match[1])
        if exe.name.casefold() not in ('t3 code.exe','t3 code (beta).exe','t3code.exe'):
            return False
        if not exe.is_absolute() or exe.drive.startswith('\\') or '..' in exe.parts:
            return False
        return str(exe) if discovery.safe(exe).is_file() else False
    except (OSError,ValueError):
        return False


@dataclass(frozen=True)
class Entry:
    source:dict
    path:Path
    identity:tuple
    ident:str
    route:object=None


class Library:
    def __init__(self):
        self.rows=[]
        self.entries=[]
        self.bindings={}
        self.profiles=[]
        self.issues=[]
        self.ticket=None

    def add(self,row,entry,reason):
        row.update(connector=entry.source['tool'],profile=entry.source['profile'],
                   reason=reason,launch=False)
        self.rows.append(row)
        self.entries.append(entry)

    def export(self,path):
        signature=stamp(path)
        source=dict(tool='ChatGPT export',profile='Local file',status='detected')
        for row in chat_export.records(path):
            self.add(row,Entry(source,path,signature,row['id']),'Exports are read-only. No live account is connected.')
        if stamp(path)!=signature:
            raise ValueError()
        return self

    temporary = None

    def _check_profiles(self, ids):
        if self.temporary is None:
            return trusted(ids)
        import quick22
        fresh, _ = quick22._profiles()
        if not ids or ids != [s['id'] for s in self.temporary] or any(
                fresh.get(s['id']) != s for s in self.temporary):
            raise PermissionError()
        return self.temporary

    def load(self,ids,limit):
        if type(limit)!=int or limit not in (50,250,1000,5000):
            raise ValueError()
        self.profiles=self._check_profiles(ids)
        t3=next((s for s in self.profiles if kind(s)=='t3'),None)
        linked={}
        can_open=protocol()
        if t3:
            folder=setup_flow._directory(t3['path'])
            env=stamp(folder/'environment-id')
            linked=self.bindings=t3library.bindings(folder)
            for row in t3library.records(folder):
                self.add(row,Entry(t3,folder,env,row['id'],row.get('provider')),
                         'T3 is not registered on this computer.' if not can_open else 'This thread cannot be resumed.')
                if can_open and not row.get('auto') and not row['id'].startswith('thread:delegated-task:'):
                    row.update(launch=True,destination='T3 Code',reason='')
        for s in self.profiles:
            if kind(s)=='t3':
                continue
            desktop=kind(s)=='desktop'
            label=s['tool']+' · '+s['profile']
            root=Path(s['path'])
            if desktop:
                root=root/'claude-code-sessions'
                if not discovery.safe(root).is_dir():
                    self.issues.append(label+' has no local Code cards.')
                    continue
            files,skipped=candidates(root,desktop)
            if len(files)>limit:
                self.issues.append(f'{label} · newest {limit} of {len(files)} files by modification time.')
            for path in files[:limit]:
                try:
                    sig=stamp(path)
                    if sig[2]>128*1024*1024:
                        raise ValueError()
                    row=desktop_card(path) if desktop else native.preview(path,check_origin=True)
                    if not desktop and row['source']!=('Claude' if s['tool']=='Claude Code' else 'Codex'):
                        raise ValueError()
                    if stamp(path)!=sig:
                        raise ValueError()
                except (ValueError,TypeError,AttributeError,KeyError,OSError,OverflowError,IndexError):
                    skipped+=1
                    continue
                row['source']=label
                reason='Desktop cards do not provide a verified account-specific link.'
                if not desktop:
                    reason='Verify the original terminal, profile and folder before resuming.'
                    if not row.get("terminal"):
                        reason="No verified terminal origin. Read the transcript here."
                    if row['id'] in linked:
                        reason='This ID also occurs in T3. Open its T3 record to avoid choosing the wrong app.'
                self.add(row,Entry(s,path,sig,row['id']),reason)
                if row.get('terminal') and row['id'] not in linked and connections.UUID.fullmatch(row['id']):
                    row.update(launch=True,destination=s['tool']+' CLI')
            if skipped:
                self.issues.append(f'{label} · {skipped} inaccessible, redirected or unsupported entries.')
        counts=Counter((e.source.get('id'),e.ident) for e in self.entries)
        for row,e in zip(self.rows,self.entries):
            if counts[e.source.get('id'),e.ident]!=1:
                row.update(launch=False,conflict=True,reason='Duplicate ID within one profile. Resume blocked.')
        return self

    def validate(self,i,check_scope=True):
        entry=self.entries[i]
        if check_scope and self.profiles and self._check_profiles([s['id'] for s in self.profiles])!=self.profiles:
            raise PermissionError()
        path=entry.path/'environment-id' if kind(entry.source)=='t3' else entry.path
        if stamp(path)!=entry.identity:
            raise ValueError('Source changed')
        return entry

    def read(self,i):
        return self._read(self.validate(i))

    def search(self,query):
        if not isinstance(query,str) or not 3<=len(query.strip())<=256:
            raise ValueError()
        terms=fold(query).split()
        matches=[]
        errors=0
        first=self.validate(0)
        if first.source['tool']=='ChatGPT export':
            for i,conv in enumerate(chat_export._load(first.path)):
                row,texts=chat_export._conversation(conv)
                if row['id']!=self.entries[i].ident:
                    raise ValueError()
                text=fold('\n\n'.join(texts)[:chat_export.MAX_TEXT])
                if all(term in text for term in terms):
                    matches.append(i)
            self.validate(0)
        else:
            deadline=time.monotonic()+20
            for i,entry in enumerate(self.entries):
                if time.monotonic()>deadline:
                    errors+=len(self.entries)-i
                    break
                if kind(entry.source)=='desktop':
                    errors+=1
                    continue
                try:
                    text=fold(self._read(self.validate(i,check_scope=False)))
                    if not text:
                        errors+=1
                    elif all(term in text for term in terms):
                        matches.append(i)
                except (OSError,ValueError,LookupError,sqlite3.Error,TypeError,AttributeError):
                    errors+=1
        return dict(matches=matches,errors=errors)

    def _read(self,e):
        if e.source['tool']=='ChatGPT export':
            return chat_export.read(e.path,e.ident)
        if kind(e.source)=='t3':
            return t3library.read(e.path,e.ident)
        if kind(e.source)=='desktop':
            return desktop_card(e.path)['last']
        if native.preview(e.path)['id']!=e.ident:
            raise ValueError()
        parts=[]
        remaining=120000
        with e.path.open(encoding='utf-8-sig') as f:
            for line in f:
                if not line.strip():
                    continue
                event=json.loads(line)
                typ=event.get('type')
                if typ=='response_item':
                    msg=event.get('payload') or {}
                    role=msg.get('role')
                elif typ in ('user','assistant') and not event.get('isMeta'):
                    msg=event.get('message') or {}
                    role=typ
                else:
                    continue
                if role not in ('user','assistant'):
                    continue
                content=msg.get('content')
                if isinstance(content,list):
                    content=' '.join(b['text'] for b in content if isinstance(b,dict)
                                     and b.get('type') in ('text','input_text','output_text')
                                     and isinstance(b.get('text'),str))
                if isinstance(content,str) and content.strip():
                    part=(role.title()+'\n'+content+'\n\n')[:remaining]
                    parts.append(part)
                    remaining-=len(part)
                    if remaining<=0:
                        break
        if stamp(e.path)!=e.identity:
            raise ValueError()
        return ''.join(parts)

    def resolve(self,i):
        e=self.validate(i)
        if not self.rows[i].get('launch'):
            raise PermissionError()
        if kind(e.source)=='t3':
            exe=protocol()
            if not exe:
                raise PermissionError()
            current=next(r for r in t3library.records(e.path) if r['id']==e.ident)
            if current.get('provider')!=e.route:
                raise ValueError()
            return exe,t3library.target(e.path,e.ident),stamp(Path(exe))
        for s in self.profiles:
            if kind(s)=='t3' and e.ident in t3library.bindings(Path(s['path'])):
                raise PermissionError()
        return cli_resume.plan(e.source['tool'],Path(e.source['path']),e.path,e.ident)

    def prepare(self,i):
        self.ticket=None
        plan=self.resolve(i)
        token=secrets.token_hex(24)
        self.ticket=(i,token,time.monotonic()+90,plan)
        row=self.rows[i]
        return dict(token=token,client=row['destination'],profile=row.get('provider') or row['profile'],ident=row['id'],
                    folder=plan['cwd'] if isinstance(plan,dict) else str(self.entries[i].path),
                    executable=plan['exe'] if isinstance(plan,dict) else plan[0])

    def launch(self,i,token):
        ticket,self.ticket=self.ticket,None
        if not ticket or ticket[0]!=i or ticket[1]!=token or time.monotonic()>ticket[2]:
            raise PermissionError()
        plan=self.resolve(i)
        if plan!=ticket[3]:
            raise PermissionError()
        if isinstance(plan,tuple):
            subprocess.Popen(list(plan[:2]),shell=False)
        else:
            cli_resume.launch(plan)
        return True
