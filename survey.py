"""Assess metadata on selected, independently rediscovered devices."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

import assessment
import discovery

ROOT = discovery.STATE.parent / 'reports'
REPORT_LIMIT = 1_900_000


def roots_for(report, scope, include_volumes=False):
    roots, exclusions = [], []
    for bucket in discovery.BUCKETS:
        available = {row['id']:row for row in report[bucket]}
        for key in scope[bucket]:
            row = available.get(key)
            if not row or row['status']=='unavailable':
                raise ValueError('Device scope changed')
            if bucket=='volumes':
                path = row['mount']
                if (not include_volumes or row['kind']!='fixed' or row['status']!='measured'
                        or path.startswith('\\\\') or path in ('/boot','/boot/efi')):
                    exclusions.append(path)
                    continue
            else:
                path = row['path']
                if row['tool']=='Cloud sync':
                    exclusions.append(path)
                    continue
            roots.append(Path(path))
    if not roots:
        raise ValueError('No accessible source paths in scope')
    return roots, exclusions


def measure(ident, scope, include_volumes=False, max_files=200000):
    fresh = discovery.inspect()
    if fresh['device']['id'] != ident:
        raise ValueError('Unexpected host')
    roots, skipped = roots_for(fresh,scope,include_volumes)
    result = assessment.scan(roots,max_files=max_files)
    if fresh['issues'] or (include_volumes and skipped):result['complete']=False
    result.update(excluded=skipped,issues=fresh['issues'],captured=int(time.time()),
                  device=fresh['device'], mode='metadata',scope_size=len(roots))
    return result


def remote(alias, ident, scope, include_volumes=False, max_files=200000):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}',alias):
        raise ValueError('Invalid alias')
    code=['import json,sys,types']
    for name in ('sources','volumes','discovery','assessment','survey'):
        text=Path(__file__).with_name(name+'.py').read_text(encoding='utf8')
        code.extend([f"m=types.ModuleType('{name}')",f"sys.modules['{name}']=m",
                     f"exec({ascii(text)},m.__dict__)"])
    args=[ident,{k:scope[k] for k in discovery.BUCKETS},include_volumes,max_files]
    code.append(f'print(json.dumps(m.measure(*{ascii(args)}),ensure_ascii=True))')
    p=subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                      '-o','ForwardAgent=no','-o','ConnectTimeout=8',alias,'python3 -I -B -'],
                     input='\n'.join(code).encode(),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),capture_output=True,check=True,timeout=300)
    if len(p.stdout)>8_000_000:
        raise ValueError('Oversized remote report')
    return json.loads(p.stdout)


def remember(result, ident, root=ROOT):
    if not discovery.ID.fullmatch(ident) or result['device']['id']!=ident:
        raise ValueError('Device mismatch')
    for key in ['files','logical','allocated','unknown','errors','skipped','captured']:
        if type(result[key])!=int or result[key]<0:
            raise ValueError('Invalid report')
    for key in ['groups','findings','duplicates']:
        if not isinstance(result[key],list):raise ValueError()
        if len(result[key])>500:
            result[key]=result[key][:500]
            result['limited']=True
    if len(json.dumps(result))>REPORT_LIMIT:
        raise ValueError('Report too large')
    discovery.write(root/(ident+'.json'),result)
    return result


def history(root=ROOT):
    rows=[]
    for p in discovery.safe(root).glob('*.json'):
        if discovery.ID.fullmatch(p.stem):
            rec=discovery.load(p)
            if rec['device']['id']!=p.stem:raise ValueError('Device mismatch')
            rows.append(rec)
    return sorted(rows,key=lambda x:-x['captured'])


def run_selected(ident, alias=None, include_volumes=False, max_files=200000):
    state=discovery.inventory()
    scope=state['plan']['devices'].get(ident)
    report=next((r for r in state['reports'] if r['device']['id']==ident),None)
    if not scope or not report or report['captured']!=scope['captured']:
        raise ValueError('Review and save the Discovery plan first')
    if alias and ident!=state['local']:
        result=remote(alias,ident,scope,include_volumes,max_files)
    elif not alias and ident==state['local']:
        result=measure(ident,scope,include_volumes,max_files)
    else:
        raise ValueError('A trusted peer alias is required for remote reports')
    return remember(result,ident)


def folder_report(folder, compare=False):
    discovery.safe(folder)
    device=discovery.device()
    ident=hashlib.sha256((device['id']+str(folder)).encode()).hexdigest()[:32]
    data=assessment.scan([folder],hash_duplicates=compare)
    data.update(device=dict(device,id=ident),captured=int(time.time()),folder=str(folder),
                mode='duplicate comparison' if compare else 'folder metadata')
    return remember(data,ident)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--peer')
    group.add_argument('--folder',type=Path)
    parser.add_argument('--compare',action='store_true',help='Read candidate contents in an explicit folder')
    parser.add_argument('--include-volumes',action='store_true',help='Also walk selected fixed mounts')
    parser.add_argument('--max-files',type=int,default=200000)
    a=parser.parse_args()
    if a.compare and not a.folder:parser.error('Comparison needs a folder')
    if not 1<=a.max_files<=2000000:parser.error('Unsupported file limit')
    if a.folder:
        r=folder_report(a.folder.absolute(),a.compare)
    else:
        ident=(discovery.remote(a.peer)['device'] if a.peer else discovery.device())['id']
        r=run_selected(ident,a.peer,a.include_volumes,a.max_files)
    print(json.dumps({k:r[k] for k in ['files','logical','allocated','unknown','skipped','errors','complete']}))


if __name__=='__main__':
    main()
