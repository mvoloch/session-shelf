"""Metadata-only discovery. The desktop and the CLI share the same inventory and plan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import tempfile
import time

import sources
import volumes

SCHEMA = 1
BUCKETS = ('volumes', 'sources')
STATE = Path.home() / '.session-shelf' / 'discovery'
ID = re.compile('[a-f0-9]{32}')


def device():
    system = platform.system()
    host = platform.node()
    try:
        if system == 'Windows':
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Cryptography') as key:
                machine = winreg.QueryValueEx(key, 'MachineGuid')[0]
        else:
            machine = Path('/etc/machine-id').read_text().strip()
    except OSError:
        machine = ''
    identity = [system, machine or host, str(Path.home())]
    digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:32]
    return dict(id=digest, name=host, system=system, fallback=not bool(machine))


def inspect():
    d = device()
    report = dict(schema=SCHEMA, device=d, captured=int(time.time()), issues=[])
    if d['fallback']:
        report['issues'].append('Device identity depends on the computer name.')
    for bucket, probe in [('volumes', volumes.discover), ('sources', sources.discover)]:
        try:
            report[bucket], issues = probe()
            report['issues'].extend(issues)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            report[bucket] = []
            report['issues'].append(bucket + ' unavailable (' + type(exc).__name__ + ')')
    return validate(report)


def validate(report):
    def check(condition):
        if not condition:
            raise ValueError('Invalid discovery report')

    def string(value):
        return type(value) is str and len(value) <= 4096 and '\0' not in value

    check(type(report) is dict and report.get('schema') == SCHEMA)
    d = report.get('device')
    check(type(d) is dict and string(d.get('id')) and ID.fullmatch(d['id']))
    check(string(d.get('name')) and string(d.get('system')))
    check(type(report.get('captured')) is int and 0 < report['captured'] <= time.time()+300)
    issues = report.get('issues')
    check(type(issues) is list and all(map(string, issues)))
    for bucket in BUCKETS:
        rows = report.get(bucket)
        check(type(rows) is list and len(rows) <= 2048)
        seen = set()
        for item in rows:
            check(type(item) is dict and string(item.get('id')) and item['id'])
            check(item['id'] not in seen)
            seen.add(item['id'])
            if bucket == 'sources':
                check(all(string(item.get(k)) for k in ('tool','profile','path')))
                check(item.get('capability') in ('transcripts','inventory'))
                check(item.get('status') in ('detected','unavailable'))
            else:
                check(string(item.get('mount')) and type(item.get('aliases')) is list)
                check(all(map(string, item['aliases'])))
                check(item.get('kind') in ('fixed','removable','network','virtual','unknown'))
                check(item.get('status') in ('listed','measured','unavailable'))
                for key in ('free','total'):
                    v = item[key]
                    check((v is None and item['status'] != 'measured') or
                          (type(v) is int and v >= 0))
    return report


def remote(alias):
    """Run only these bundled probes in memory on an explicitly trusted SSH peer."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', alias):
        raise ValueError('Expected a trusted SSH alias')
    payload = ['import sys, types, json']
    for name in ('sources','volumes','discovery'):
        source = Path(__file__).with_name(name+'.py').read_text(encoding='utf8')
        payload.extend([f"m=types.ModuleType('{name}')", f"sys.modules['{name}']=m",
                        f"exec({ascii(source)},m.__dict__)"])
    payload.append("print(json.dumps(m.inspect(),ensure_ascii=True))")
    result = subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                             '-o','ConnectTimeout=8','-o','ForwardAgent=no',alias,
                             'python3 -I -B -'],input='\n'.join(payload).encode(),
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),capture_output=True,timeout=45,check=True)
    if len(result.stdout) > 2_000_000:
        raise ValueError('Oversized report')
    return validate(json.loads(result.stdout))


def safe(path):
    for entry in [*reversed(path.parents), path]:
        try:
            mode = entry.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(mode.st_mode) or getattr(mode,'st_file_attributes',0) & 0x441400:
            raise ValueError('Redirected discovery store')
    return path


def write(path, value):
    safe(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    safe(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w',encoding='utf8') as stream:
        json.dump(value,stream,ensure_ascii=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name,path)


def load(path):
    if safe(path).stat().st_size > 2_000_000:
        raise ValueError('Oversized file')
    return json.loads(path.read_bytes())


def save_report(report, root=STATE):
    validate(report)
    path = root/(report['device']['id']+'.json')
    if safe(path).exists() and load(path)['captured'] > report['captured']:
        raise ValueError('Older report refused')
    write(path,report)


def inventory(root=STATE):
    reports, errors = [], []
    here = device()['id']
    for path in sorted(safe(root).glob('*.json')):
        if not ID.fullmatch(path.stem):
            continue
        try:
            report = validate(load(path))
            if path.stem != report['device']['id']:
                raise ValueError()
            reports.append(report)
        except (OSError, KeyError, TypeError, ValueError):
            errors.append('A saved device report could not be verified. Scan again.')
    reports.sort(key=lambda r:r['device']['id'] != here)
    plan = dict(schema=SCHEMA, mode='report-only', devices={})
    if safe(root/'plan.json').exists():
        plan = load(root/'plan.json')
        if plan.get('schema') != SCHEMA or plan.get('mode') != 'report-only':
            raise ValueError('Unsupported plan')
    return dict(local=here, reports=reports, plan=plan, errors=errors)


def configure(choices, root=STATE, *, setup=...):
    state = inventory(root)
    by_id = {r['device']['id']:r for r in state['reports']}
    plan = dict(schema=SCHEMA,mode='report-only',devices={})
    if setup is ...:
        setup = state['plan'].get('setup')
    if setup is not None:
        plan['setup'] = setup
    if not isinstance(choices,dict):
        raise ValueError('Invalid selection')
    for ident, chosen in choices.items():
        report = by_id.get(ident)
        if report is None or type(chosen) is not dict:
            raise ValueError('Invalid device selection')
        captured = chosen.get('captured')
        if type(captured) is not int or captured != report['captured']:
            raise ValueError('Refresh before saving')
        selected = dict(captured=report['captured'])
        for bucket in BUCKETS:
            available = {x['id'] for x in report[bucket] if x['status']!='unavailable'}
            ids = chosen.get(bucket)
            if type(ids) is not list or any(type(value) is not str for value in ids) or not set(ids) <= available:
                raise ValueError('Invalid selection')
            selected[bucket] = sorted(set(ids))
        plan['devices'][ident] = selected
    write(root/'plan.json',plan)
    return inventory(root)


def wizard():
    state = inventory()
    chosen = {}
    for r in state['reports']:
        d = r['device']
        if input(f"Include {d['name']!r} ({d['system']!r})? [y/N] ").lower() != 'y':
            continue
        selection = dict(captured=r['captured'])
        for bucket in BUCKETS:
            selection[bucket] = []
            for item in r[bucket]:
                if item['status']=='unavailable':
                    continue
                label = item.get('mount') or (item['tool']+' / '+item['profile'])
                if input(f"Include {label!r} in {bucket}? [y/N] ").lower() == 'y':
                    selection[bucket].append(item['id'])
        chosen[d['id']] = selection
    print('Report only. This does not authorize opening or changing any files.')
    if input('Replace saved scope? [y/N] ').lower() == 'y':
        configure(chosen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['scan','setup','status'])
    parser.add_argument('--peer',help='Trusted Linux SSH alias for scan only')
    args = parser.parse_args()
    if args.peer and args.command!='scan':
        parser.error('--peer applies to scan only')
    if args.command=='scan':
        report = remote(args.peer) if args.peer else inspect()
        if args.peer and report['device']['id']==device()['id']:
            raise ValueError('Peer matches this device')
        save_report(report)
    if args.command=='setup':
        if not inventory()['reports']:
            save_report(inspect())
        wizard()
        return
    state = inventory()
    print(json.dumps({'devices':[dict(system=r['device']['system'],
          volumes=len(r['volumes']),sources=len(r['sources']),issues=len(r['issues']),
          captured=r['captured']) for r in state['reports']], 'errors':state['errors']},indent=2))


if __name__=='__main__':
    main()
