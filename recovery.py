"""Guided folder backup and independent recovery with local Restic repositories."""
from getpass import getpass
from pathlib import Path
import argparse
import json
import shutil
import tempfile

from jobs import Jobs
from protection import Protection
import discovery


def open_repository(exe, repo, password):
    discovery.safe(exe)
    discovery.safe(repo)
    if not exe.name.casefold().startswith('restic') or not exe.is_file():
        raise ValueError('Choose a trusted Restic binary')
    return Protection(exe,repo,password)


def protect(engine, source, jobs):
    with jobs.record('Verify folder backup') as event:
        result=engine.save(source)
        event.update(snapshot=result['snapshot'],source=result['source'],
                     repository=result['repository'],files=result['files'],
                     bytes=result['bytes'],excluded=len(result['skipped']),
                     partial=not result['complete'],verified=result['verified'])
        return result


def recover(engine, snapshot, parent, jobs):
    with jobs.record('Restore folder') as event:
        result=engine.restore(snapshot,parent)
        event.update(snapshot=snapshot,path=result['path'],files=result['files'],
                     bytes=result['bytes'],partial=not result['complete'],
                     verified=result['verified'])
        return result


def prompt_path(label):
    text=input(label+' (absolute path): ').strip().strip('"')
    path=Path(text)
    if not text or not path.is_absolute():raise ValueError('Absolute path required')
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['save','list','restore'])
    args=parser.parse_args()
    print('Use trusted local directories. Temporary verification consumes disk space.')
    print('Keep recovery keys separately. Do not remove original files based on this tool.')
    exe=prompt_path('Verified Restic executable')
    jobs=Jobs()
    if args.action=='save':
        source=prompt_path('Folder to protect')
        print('Choose a repository on another device and a second approved independent copy.')
        print('Temporary storage available (bytes)',shutil.disk_usage(tempfile.gettempdir()).free)
    repos=[]
    while True:
        repo=prompt_path('Restic repository folder')
        if any(repo.samefile(previous) for previous in repos):raise ValueError('Repeated destination')
        if args.action=='save':
            print('Repository free space (bytes)',shutil.disk_usage(repo).free)
            if source.stat().st_dev==repo.stat().st_dev:print('Warning: same filesystem as source.')
            if any(repo.stat().st_dev==p.stat().st_dev for p in repos):print('Warning: repositories share a filesystem.')
        password=getpass('Repository password: ')
        if args.action=='save' and password!=getpass('Repeat password: '):raise ValueError('Password mismatch')
        engine=open_repository(exe,repo,password)
        if args.action=='save':
            if input('Save and test the full recovery now? [y/N] ').lower()!='y':return
            result=protect(engine,source,jobs)
            print('Files verified',result['files'],'Excluded entries',len(result['skipped']))
            print('Snapshot',result['snapshot'])
            if not result['complete']:print('Partial copy. Keep the originals.')
            repos.append(repo)
            if input('Add another destination? [y/N] ').lower()=='y':continue
        else:
            entries=engine.entries()
            for i,row in enumerate(entries):print(i+1,row['time'],row['snapshot'])
            if args.action=='restore' and entries:
                index=int(input('Snapshot number: '))-1
                if not 0<=index<len(entries):raise ValueError('Unknown snapshot')
                parent=prompt_path('Parent for a new recovery folder')
                print(json.dumps(recover(engine,entries[index]['snapshot'],parent,jobs),ensure_ascii=True))
        return


if __name__=='__main__':
    main()
